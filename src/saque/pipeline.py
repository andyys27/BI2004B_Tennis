"""Orquestación del pipeline: video -> pose -> marcadores -> cinemática -> saques -> fatiga -> reporte.

Etapas (cada una lee lo que dejó la anterior en disco, así que se pueden repetir por separado):
  pose      MediaPipe + estampitas sobre los videos completos (caché en data/interim/pose)
  kinematics marcadores calibrados, QC, filtrado y θ/ω/α del registro completo por vista
  serves    detección de los saques, ventanas y sincronización entre vistas
  analysis  eventos, secuencia, Jacobiano y dinámica inversa por saque; fatiga y variabilidad
  report    figuras, reporte Markdown y resultados.json (para el frontend)
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from .analysis.body import (body_weight_levers, com_kinetics, com_serve_metrics, derived_angles,
                            joint_power, peak_table, range_of_motion, stance, values_at_events)
from .analysis.events import detect_events, peak_times, phase_table, sequence_metrics, time_normalize
from .analysis.fatigue import fatigue_index, per_serve_values, phase_duration_values, trend_table
from .analysis.inverse_dynamics import run_serve_inverse_dynamics
from .analysis.jacobian import jacobian_from_kinematics
from .analysis.serves import (detect_impacts, estimate_lag, manual_impacts, serve_windows,
                              shift_impacts, view_offset)
from .analysis.stats import (intertrial_variability, joint_peaks, qc_summary,
                             spearman_matrix)
from .config import DEFAULT_CONFIG, Paths, load_config
from .processing.filtering import butter_lp_gaps, longest_run, winter_cutoff
from .processing.kinematics import anatomical_kinematics, compute_kinematics
from .processing.markers import (Calibration, fuse_markers, implied_height_m, mask_segment_length,
                                 mask_speed, to_metric)
from .processing.qc import QCLog, fill_short_gaps, markers_in, mask_outliers
from .video.pose import load_pose

STAGES = ("pose", "kinematics", "serves", "analysis", "report")


@dataclass
class Context:
    cfg: dict
    paths: Paths
    log: QCLog = field(default_factory=QCLog)
    warnings: list[str] = field(default_factory=list)

    @property
    def side(self) -> str:
        return self.cfg["subject"]["hitting_side"]

    @property
    def wrist(self) -> str:
        return f"muneca_{self.side}"

    def view_dir(self, view: str) -> Path:
        d = self.paths.processed / view
        d.mkdir(parents=True, exist_ok=True)
        return d

    def table(self, df: pd.DataFrame, name: str) -> Path:
        p = self.paths.table(name)
        p.parent.mkdir(parents=True, exist_ok=True)
        df.to_csv(p, index=False)
        return p


# ---------------------------------------------------------------- etapa: cinemática por vista
def _filter_markers(df: pd.DataFrame, fs: float, fcfg: dict, view: str,
                    residuals: list | None = None) -> tuple[pd.DataFrame, list]:
    """Butterworth por marcador; fc por análisis de residuos (una fc común a x e y).

    Si se pasa `residuals`, se le agregan las curvas R(fc) de cada coordenada (para graficarlas).
    """
    out, rows = df.copy(), []
    for m in markers_in(df):
        x, y = df[f"x_{m}"].to_numpy(float), df[f"y_{m}"].to_numpy(float)
        if fcfg.get("cutoff_hz"):
            fc, metodo = float(fcfg["cutoff_hz"]), "fijo"
        else:
            cands, coords = [], []
            for coord, s in (("x", x), ("y", y)):
                if len(longest_run(s)) > 60:
                    cands.append(winter_cutoff(longest_run(s), fs, tuple(fcfg["cutoff_range_hz"]),
                                               fallback=fcfg["fallback_cutoff_hz"]))
                    coords.append(coord)
            if residuals is not None:
                for coord, c in zip(coords, cands):
                    residuals += [dict(vista=view, marcador=m, coord=coord, fc_hz=f, residuo=r,
                                       R0=c["R0"], fc_elegida=c["fc"]) for f, r in zip(c["fcs"], c["R"])]
            fc = float(np.median([c["fc"] for c in cands])) if cands else fcfg["fallback_cutoff_hz"]
            metodo = cands[0]["metodo"] if cands else "fallback_sin_datos"
        out[f"x_{m}"] = butter_lp_gaps(x, fs, fc, fcfg["order"])
        out[f"y_{m}"] = butter_lp_gaps(y, fs, fc, fcfg["order"])
        rows.append(dict(vista=view, marcador=m, fc_hz=round(fc, 2), metodo=metodo))
    return out, rows


def _mask_implausible_omega(kin: pd.DataFrame, max_omega: float, log: QCLog, view: str) -> pd.DataFrame:
    """ω (y su α) por encima del límite de plausibilidad -> NaN (error de marcador o escorzo 2D)."""
    for c in [c for c in kin if c.startswith("omega_")]:
        bad = np.abs(kin[c].to_numpy(float)) > max_omega
        if bad.any():
            kin.loc[bad, [c, c.replace("omega_", "alpha_", 1)]] = np.nan
            log.add(view, "omega_implausible", f"{c}: {int(bad.sum())} muestras a NaN",
                    detalle=f"|ω|>{max_omega} rad/s")
    return kin


def _zero_anatomical(k: pd.DataFrame, ev: dict, spec: dict, half_s: float = 0.05) -> None:
    """Ángulos con `zero_at`: se restan su valor (mediana ±50 ms) en ese evento del saque."""
    t = k["time_s"].to_numpy()
    for name, a in (spec.get("angles") or {}).items():
        c, e = f"theta_anat_{name}", a.get("zero_at")
        if not e or c not in k or e not in ev:
            continue
        m = np.abs(t - ev[e]["t"]) <= half_s
        ref = np.nanmedian(k.loc[m, c]) if m.any() and k.loc[m, c].notna().any() else np.nan
        k[c] = k[c] - ref


def _posture_confidence(post: pd.DataFrame, k: pd.DataFrame, times: dict) -> pd.DataFrame:
    """Columna `confianza`: alta si todos los marcadores del ángulo tienen estampa en el evento;
    baja si alguno es el landmark de MediaPipe (+ desfase fijo), que en vuelo no es fiable."""
    if post.empty:
        return post
    est = values_at_events(k, times, [c for c in k if c.startswith("estampa_")], to_degrees=False)
    lut = {(r["evento"], r["variable"].removeprefix("estampa_")): r["valor"] for _, r in est.iterrows()}

    def conf(r):
        name = r["variable"]
        for p in ("theta_anat_", "theta_interior_"):
            if name.startswith(p):
                v = lut.get((r["evento"], name.removeprefix(p)))
                return "" if v is None or not np.isfinite(v) else ("alta" if v >= 1 else "baja")
        return ""
    return post.assign(confianza=post.apply(conf, axis=1))


def _knee_push(k: pd.DataFrame, ev: dict) -> dict:
    """Extensión de rodilla en el empuje: flexión en el trofeo − flexión en el último fotograma con
    estampa en cadera, rodilla y tobillo (tramo continuo desde el trofeo). Sustituye a la flexión
    en el impacto: en el aire las estampas se pierden y MediaPipe dobla la rodilla ±20°."""
    out = dict(extension_rodilla_empuje_deg=np.nan, flexion_rodilla_fin_estampa_deg=np.nan,
               t_fin_estampa_rodilla_ms=np.nan)
    if not {"theta_anat_rodilla", "estampa_rodilla"} <= set(k) or "max_flex_rodilla" not in ev:
        return out
    t = k["time_s"].to_numpy()
    t0, t1 = ev["max_flex_rodilla"]["t"], ev["impacto"]["t"]
    i0 = int(np.argmin(np.abs(t - t0)))
    ok = (k["estampa_rodilla"].to_numpy() == 1) & np.isfinite(k["theta_anat_rodilla"].to_numpy())
    if not ok[i0]:
        return out
    i = i0
    while i + 1 < len(t) and t[i + 1] <= t1 and ok[i + 1]:
        i += 1
    th = np.degrees(k["theta_anat_rodilla"].to_numpy())
    out.update(extension_rodilla_empuje_deg=float(th[i0] - th[i]), flexion_rodilla_fin_estampa_deg=float(th[i]),
               t_fin_estampa_rodilla_ms=float(1000 * (t[i] - t1)))
    return out


def _lag_columns(peaks: dict, spec: dict) -> dict:
    """`retraso_<eslabón>_ms` = t(eslabón) − media de t(referencias), en ms.

    Positivo = el eslabón espera a sus referencias (orden próximo-distal); negativo = se adelanta.
    """
    out = {}
    for lab, refs in spec.items():
        ok = lab in peaks and all(r in peaks for r in refs)
        out[f"retraso_{lab}_ms"] = (1000 * (peaks[lab]["t"] - np.mean([peaks[r]["t"] for r in refs]))
                                     if ok else np.nan)
    return out


def process_view(ctx: Context, view: str) -> dict:
    cfg, vcfg = ctx.cfg, ctx.cfg["views"][view]
    pose = load_pose(ctx.paths.pose / f"{view}.parquet", ctx.paths.video(view, cfg))
    fs = pose.attrs["fps"]
    px, src = fuse_markers(pose, cfg["pose"]["min_visibility"], cfg["stickers"]["max_offset_mad"],
                           sticker_markers=vcfg.get("stickers", []))
    src.insert(0, "vista", view)
    calib = Calibration.from_config(vcfg, px)
    m = to_metric(px.drop(columns=[c for c in px if c.startswith("src_")]), calib)
    m = mask_segment_length(m, vcfg.get("segments", {}), cfg["qc"]["segment_length_tol"],
                            cfg["qc"]["segment_jump_tol"], ctx.log, view)
    m = mask_speed(m, fs, cfg["qc"]["max_marker_speed_m_s"], ctx.log, view)
    m = mask_outliers(m, view, ctx.log, cfg["qc"]["jump_z"], cfg["qc"]["jump_min_rel"])
    m = fill_short_gaps(m, view, ctx.log, cfg["qc"]["max_gap_s"])
    resid: list = []
    filt, frows = _filter_markers(m, fs, cfg["filter"], view, resid)
    kin = compute_kinematics(filt, fs, vcfg.get("segments"), vcfg.get("joints"),
                             vcfg.get("linear"))
    if vcfg.get("anatomical"):
        anat = anatomical_kinematics(filt, fs, vcfg["anatomical"], vcfg.get("joints"),
                                     vcfg.get("segments"), sources=px)
        kin = pd.concat([kin, anat], axis=1)
    kin = _mask_implausible_omega(kin, cfg["qc"]["max_omega_rad_s"], ctx.log, view)
    kin = derived_angles(kin, filt)
    ck = com_kinetics(filt, fs, cfg["subject"]["body_mass_kg"], cfg["body"]["com_cutoff_hz"],
                      cfg["body"].get("segments"))
    kin = pd.concat([kin, ck.drop(columns="time_s")], axis=1)
    kin.insert(1, "frame", pose["frame"].to_numpy())
    d = ctx.view_dir(view)
    px.to_parquet(d / "markers_px.parquet", index=False)
    filt.to_parquet(d / "markers_filtered.parquet", index=False)
    kin.to_parquet(d / "kinematics.parquet", index=False)
    cal = dict(vista=view, metodo=vcfg["calibration"].get("method", "pole"),
               m_por_px=calib.m_per_px, px_por_m=1 / calib.m_per_px,
               origen_x_px=calib.origin_px[0], origen_y_px=calib.origin_px[1],
               estatura_aparente_m=implied_height_m(filt),
               estatura_real_m=cfg["subject"]["height_m"], fps=fs,
               n_fotogramas=int(pose["frame"].notna().sum()),
               fotogramas_perdidos=pose.attrs["fotogramas_perdidos"],
               frac_detectado=float(pose["detected"].mean()))
    return dict(sources=src, filters=frows, calibration=cal, residuals=resid)


def stage_kinematics(ctx: Context) -> None:
    srcs, filt_rows, cals, resid = [], [], [], []
    for view in ctx.cfg["views"]:
        r = process_view(ctx, view)
        srcs.append(r["sources"]), filt_rows.extend(r["filters"]), cals.append(r["calibration"])
        resid.extend(r["residuals"])
    if resid:
        ctx.table(pd.DataFrame(resid), "residuos_winter")
    ctx.table(pd.concat(srcs, ignore_index=True), "fuente_marcadores")
    ctx.table(pd.DataFrame(filt_rows), "filtros")
    cal = pd.DataFrame(cals)
    ctx.table(cal, "calibracion")
    for _, r in cal.iterrows():
        err = abs(r["estatura_aparente_m"] / r["estatura_real_m"] - 1)
        if np.isfinite(err) and err > 0.10:
            ctx.warnings.append(
                f"Calibración {r['vista']}: estatura aparente {r['estatura_aparente_m']:.2f} m vs "
                f"{r['estatura_real_m']:.2f} m ({err:.0%}); revisar vara/altura de cámara: "
                "magnitudes lineales (m, m/s, N) con error de escala; ángulos no afectados.")
    ctx.table(ctx.log.to_df(), "qc_log")
    ctx.table(qc_summary(ctx.log.to_df()), "qc_resumen")


# ---------------------------------------------------------------- etapa: saques
def load_kin(ctx: Context, view: str) -> pd.DataFrame:
    return pd.read_parquet(ctx.view_dir(view) / "kinematics.parquet")


def _mid_hip_height(kin: pd.DataFrame) -> np.ndarray:
    cols = [c for c in ("y_cadera_izq", "y_cadera_der") if c in kin]
    return kin[cols].mean(axis=1).to_numpy(float)


def _reference_impacts(ctx: Context, view: str, kin: pd.DataFrame) -> pd.DataFrame:
    """Impactos de la vista de referencia: candidatos por muñeca + fin de caída de la pelota."""
    from .video.ball import BallParams, ball_impact_time
    from .video.reader import frame_times, probe

    scfg = ctx.cfg["serves"]
    manual = (scfg.get("manual_impacts_s") or {}).get(view)
    if manual:
        return manual_impacts(manual).assign(metodo="manual")
    cand = detect_impacts(kin["time_s"], kin[f"y_{ctx.wrist}"], kin[f"speed_{ctx.wrist}"],
                          scfg["expected"], scfg["min_separation_s"])
    cand["metodo"] = "proxy_rapidez_muneca"
    if scfg.get("impact_method", "ball") != "ball":
        return cand
    info = probe(ctx.paths.video(view, ctx.cfg))
    times = frame_times(info)
    bp = BallParams.from_config(ctx.cfg["views"][view].get("ball", {}))
    for i, row in cand.iterrows():
        r = ball_impact_time(info, times, row["t_altura"], bp)
        if np.isfinite(r["t_impacto"]):
            cand.loc[i, ["t_impacto", "metodo"]] = [r["t_impacto"], r["metodo"]]
            cand.loc[i, "puntos_pelota"] = r["n_puntos"]
            cand.loc[i, ["x_contacto_px", "y_contacto_px"]] = [r["x_contacto_px"], r["y_contacto_px"]]
        else:
            ctx.warnings.append(f"{view} saque {row['saque']}: no se siguió la pelota; impacto = "
                                "proxy de rapidez de muñeca.")
    return cand


def stage_serves(ctx: Context) -> pd.DataFrame:
    scfg = ctx.cfg["serves"]
    ref = scfg["reference_view"]
    kins = {v: load_kin(ctx, v) for v in ctx.cfg["views"]}
    impacts = {ref: _reference_impacts(ctx, ref, kins[ref])}
    if len(impacts[ref]) != scfg["expected"]:
        ctx.warnings.append(f"{ref}: se detectaron {len(impacts[ref])} saques (esperados "
                            f"{scfg['expected']}); revisar `serves.manual_impacts_s`.")
    sync = []
    for view, kin in kins.items():
        if view == ref:
            continue
        lag = estimate_lag(kins[ref]["time_s"], _mid_hip_height(kins[ref]),
                           kin["time_s"], _mid_hip_height(kin), fs=120.0)
        impacts[view] = shift_impacts(impacts[ref], lag["lag_s"])
        # Control: impactos por muñeca detectados de forma independiente en esta vista.
        own = detect_impacts(kin["time_s"], kin[f"y_{ctx.wrist}"], kin[f"speed_{ctx.wrist}"],
                             scfg["expected"], scfg["min_separation_s"])
        check = view_offset(impacts[view], own)
        sync.append(dict(vista=view, referencia=ref, lag_s=lag["lag_s"],
                         correlacion_cadera=lag["correlacion"],
                         control_diferencia_muneca_mediana_s=check["offset_s"],
                         control_dispersion_s=check["dispersion_s"]))
        if lag["correlacion"] < 0.5:
            ctx.warnings.append(f"Sincronización {view}->{ref}: correlación baja "
                                f"({lag['correlacion']:.2f}); revisar.")
    rows = []
    for view, imp in impacts.items():
        kin = kins[view]
        win = serve_windows(imp, scfg["pre_impact_s"], scfg["post_impact_s"],
                            float(kin["time_s"].iloc[0]), float(kin["time_s"].iloc[-1]))
        rows.append(win.merge(imp, on=["saque", "t_impacto"]).assign(vista=view))
    table = pd.concat(rows, ignore_index=True)
    ctx.table(table, "saques")
    ctx.table(pd.DataFrame(sync), "sincronizacion")
    return table


# ---------------------------------------------------------------- etapa: análisis por saque
PER_SERVE = ("cinematica", "jacobiano", "dinamica_inversa", "potencia")


def load_per_serve(ctx: Context, view: str, kind: str, parte: str | None = None) -> dict[int, pd.DataFrame]:
    """Series por saque guardadas en data/processed/<vista>/saques_<kind>.parquet -> {saque: df}."""
    path = ctx.view_dir(view) / f"saques_{kind}.parquet"
    if not path.exists():
        return {}
    df = pd.read_parquet(path)
    if parte is not None:
        df = df[df["parte"] == parte].drop(columns="parte")
    return {int(s): g.drop(columns="saque").reset_index(drop=True) for s, g in df.groupby("saque")}


def _series(kin: pd.DataFrame, col: str):
    return (kin["time_s"].to_numpy(), kin[col].to_numpy()) if col in kin else None


def _shift_events(ref_ev: dict, lag_s: float, ref_view: str) -> dict:
    """Eventos de la vista de referencia llevados al reloj de otra vista (t + desfase)."""
    return {e: dict(t=v["t"] + lag_s, metodo=f"{ref_view}+desfase ({v['metodo']})")
            for e, v in ref_ev.items() if not e.startswith("_")}


def analyze_serve(ctx: Context, view: str, kin: pd.DataFrame, filt: pd.DataFrame,
                  w: pd.Series, ref_ev: dict | None = None, lag_s: float = 0.0) -> dict:
    """Análisis de un saque. Con `ref_ev`, los eventos se toman de la vista de referencia
    trasladados con `lag_s` en lugar de detectarse en esta vista."""
    m = (kin["time_s"] >= w["t_ini"]) & (kin["time_s"] <= w["t_fin"])
    k, f = kin.loc[m].reset_index(drop=True), filt.loc[m].reset_index(drop=True)
    s = int(w["saque"])
    ser = {"wrist_speed": _series(k, f"speed_{ctx.wrist}"),
           "knee_angle": _series(k, "theta_interior_rodilla"),
           "elbow_angle": _series(k, "theta_interior_codo"),
           "elbow_omega": _series(k, "omega_interior_codo")}
    ser = {a: b for a, b in ser.items() if b is not None}
    ecfg = ctx.cfg["events"]
    if ref_ev is not None:
        # Vista secundaria: sus propios eventos no son fiables (en la posterior la rapidez de la
        # muñeca nunca baja del 5 % del pico y el inicio caía en el borde de la ventana).
        ev = _shift_events(ref_ev, lag_s, ctx.cfg["serves"]["reference_view"])
    else:
        ev = detect_events(ser, manual={"impacto": float(w["t_impacto"])},
                           start_frac=ecfg["start_frac"], end_frac=ecfg["end_frac"])
        for msg in ev.pop("_warnings"):
            ctx.warnings.append(f"{view} saque {s}: {msg}")
    _zero_anatomical(k, ev, ctx.cfg["views"][view].get("anatomical") or {})
    events = pd.DataFrame([dict(vista=view, saque=s, evento=e, **v) for e, v in ev.items()])
    phases = phase_table(ev).assign(vista=view, saque=s)
    out = dict(events=events, phases=phases, kin=k, ev=ev)

    order = list((ecfg.get("sequence") or {}).keys())
    seq_series = {lab: _series(k, col) for lab, col in (ecfg.get("sequence") or {}).items()}
    seq_series = {a: b for a, b in seq_series.items() if b is not None}
    if order and len(seq_series) == len(order):          # solo con la cadena completa
        ti = ev["impacto"]["t"]
        win = (max(ev["inicio"]["t"], ti - ecfg.get("sequence_pre_impact_s", np.inf)),
               ti + ecfg.get("sequence_post_impact_s", ecfg["sequence_margin_s"]))
        peaks = peak_times(seq_series, win, use_abs=not ecfg.get("sequence_signed", False),
                           min_valid_frac=ecfg.get("sequence_min_valid_frac", 0.5),
                           local=ecfg.get("sequence_local_peaks", False),
                           prominence_frac=ecfg.get("sequence_prominence_frac", 0.15))
        # Un pico censurado (pegado a un hueco) no tiene tiempo medible: no entra en el orden, τ ni retrasos.
        valid = {a: b for a, b in peaks.items() if not b.get("censurado")}
        cens = {a: b for a, b in peaks.items() if b.get("censurado")}
        sm = sequence_metrics(valid, order, tie_ms=ecfg.get("sequence_tie_ms", 1e-6))
        if cens:
            sm["nota"] = "; ".join(
                [f"{a}: pico en un hueco ({1000 * (b['hueco'][0] - ti):.0f} a {1000 * (b['hueco'][1] - ti):.0f} ms), "
                 "no medible" for a, b in cens.items()]
                + [n for n in sm["nota"].split("; ") if n and not n.startswith("cadena incompleta")]
                + (["cadena incompleta: " + ", ".join(miss)]
                   if (miss := [l for l in order if l not in peaks]) else []))
        ti0 = ev["impacto"]["t"]
        out["peaks"] = pd.DataFrame([dict(vista=view, saque=s, serie=a,
                                          t_rel_impacto_ms=1000 * (b["t"] - ti0),
                                          amplitud=b["amp"], frac_valida=b["frac_valida"],
                                          metodo=b["metodo"], censurado=bool(b.get("censurado")),
                                          hueco_ini_ms=1000 * (b["hueco"][0] - ti0) if "hueco" in b else np.nan,
                                          hueco_fin_ms=1000 * (b["hueco"][1] - ti0) if "hueco" in b else np.nan)
                                     for a, b in peaks.items()])
        out["sequence"] = pd.DataFrame([dict(vista=view, saque=s,
                                             orden_esperado=" > ".join(order),
                                             orden_observado=sm["observed"],
                                             tau_kendall=sm["tau"], n_invertidos=sm["n_invertidos"],
                                             desfase_total_ms=sm["desfase_total_ms"],
                                             n_eslabones=len(sm["labels"]),
                                             **_lag_columns(valid, ecfg.get("sequence_lag_of") or {}),
                                             lags_ms=";".join(f"{x:.0f}" for x in sm["lags_ms"]),
                                             nota=sm["nota"])])

    vcfg = ctx.cfg["views"][view]
    jp = joint_peaks(k, list(vcfg.get("joints", {})), ev["inicio"]["t"],
                     ev["impacto"]["t"] + ecfg["sequence_margin_s"], ev["impacto"]["t"])
    if not jp.empty:
        out["picos_articulares"] = jp.assign(vista=view, saque=s)
    if vcfg.get("jacobian"):
        jt, met = jacobian_from_kinematics(
            k, f, **vcfg["jacobian"],
            window=(ev["impacto"]["t"] - ecfg.get("jacobian_pre_impact_s", 0.3),
                    ev["impacto"]["t"] + ecfg["sequence_margin_s"]),
            min_length_frac=ecfg.get("jacobian_min_length_frac"))
        out["jacobian"] = jt
        out["jacobian_metrics"] = pd.DataFrame([dict(vista=view, saque=s, **met)])
    idcfg = ctx.cfg["inverse_dynamics"]
    mass = ctx.cfg["subject"]["body_mass_kg"]
    if idcfg.get("enabled") and idcfg.get("view") == view:
        out["inverse_dynamics"] = run_serve_inverse_dynamics(k, f, vcfg, mass, idcfg["anthropometry"],
                                                              grf=idcfg.get("grf"))
        peaks_id, power = [], {}
        for part, res in out["inverse_dynamics"].items():
            pw = joint_power(res, k)
            power[part] = pw
            # Picos solo entre el inicio del saque y el impacto (+ margen): fuera de ahí están el
            # aterrizaje (un solo pie, no 50 %) y los bordes de la ventana.
            t0p, t1p = ev["inicio"]["t"], ev["impacto"]["t"] + ecfg["sequence_margin_s"]
            if part == "tren_inferior" and "vy_com" in k and "max_flex_rodilla" in ev:
                # Tren inferior: hasta el fin del impulso (máx. velocidad vertical del CoM = despegue).
                # Después la GRF estimada es ruido del CoM (brazo) y no hay apoyo.
                mm = (k["time_s"] >= ev["max_flex_rodilla"]["t"]) & (k["time_s"] <= ev["impacto"]["t"])
                if k.loc[mm, "vy_com"].notna().any():
                    t1p = float(k.loc[k.loc[mm, "vy_com"].idxmax(), "time_s"])
                # Desde el inicio de la flexión de rodilla: antes los pies están separados y el
                # reparto 50/50 vertical de la GRF no vale (cada pie tiene componente horizontal).
                t0p = ev.get("inicio_flexion_rodilla", ev["max_flex_rodilla"])["t"]
            for df, pref, unit in ((res, "T_", "N·m"), (pw, "P_", "W")):
                dw = df[(df["time_s"] >= t0p) & (df["time_s"] <= t1p)]
                pt = peak_table(dw, pref, unit)
                if not pt.empty:
                    peaks_id.append(pt.assign(parte=part, t_rel_impacto_s=pt["t"] - w["t_impacto"]))
        out["power"] = power
        if peaks_id:
            out["picos_dinamica"] = pd.concat(peaks_id, ignore_index=True).assign(vista=view, saque=s)

    # Cuerpo completo: CoM, fuerza del suelo estimada, base de apoyo, posturas, ROM, palancas.
    bcfg = ctx.cfg["body"]
    t_load = ev.get("max_flex_rodilla", {}).get("t", np.nan)
    # Referencia del CoM: los 0.3 s de quietud justo antes del inicio del gesto (no el borde de la
    # ventana, que depende de pre_impact_s).
    body = com_serve_metrics(k, max(float(w["t_ini"]), ev["inicio"]["t"] - 0.3), t_load,
                             float(w["t_impacto"]), mass)
    if {"x_tobillo_izq", "x_tobillo_der"} <= set(f):
        body["separacion_tobillos_inicio_m"] = stance(f, ev["inicio"]["t"])
        if np.isfinite(t_load):
            body["separacion_tobillos_carga_m"] = stance(f, t_load)
    times = {e: ev[e]["t"] for e in bcfg["posture_events"] if e in ev}
    body.update(_knee_push(k, ev))
    out["cuerpo"] = pd.DataFrame([dict(vista=view, saque=s, **body)])
    cols = [c for c in k if c.startswith(("theta_interior_", "theta_anat_", "theta_incl_", "theta_sep_"))]
    post = values_at_events(k, times, cols + ["y_com", "grf_z_bw"])
    out["posturas"] = _posture_confidence(post, k, times).assign(vista=view, saque=s)
    # ROM inicio→impacto: tras el impacto la rotación del cuerpo vuelve ambiguos los ángulos 2D.
    out["rom"] = range_of_motion(k, ev["inicio"]["t"], ev["impacto"]["t"], cols).assign(vista=view, saque=s)
    if view == bcfg.get("lever_view"):
        lev = [body_weight_levers(f, k, times[e], bcfg["lever_joints"], mass).assign(evento=e)
               for e in bcfg["lever_events"] if e in times]
        if lev:
            out["palancas"] = pd.concat(lev, ignore_index=True).assign(vista=view, saque=s)
    return out


def _normalized_curves(results: dict[int, dict], variables: dict) -> pd.DataFrame:
    """Curvas inicio->impacto normalizadas a 0-100 % para comparar saques."""
    rows = []
    for s, r in results.items():
        t0, t1 = r["ev"]["inicio"]["t"], r["ev"]["impacto"]["t"]
        k = r["kin"]
        for name, spec in variables.items():
            col = spec["column"]
            if col not in k or t1 <= t0:
                continue
            ok = np.isfinite(k[col].to_numpy(float))
            if ok.sum() < 4:
                continue
            y = time_normalize(k["time_s"][ok], k[col][ok], t0, t1)
            rows += [dict(variable=name, trial=f"saque_{s}", percent=p, value=v)
                     for p, v in zip(np.linspace(0, 100, len(y)), y)]
    return pd.DataFrame(rows)


def _add_contact_height(ctx: Context, body: pd.DataFrame, serves: pd.DataFrame) -> pd.DataFrame:
    """Altura del contacto (centro de la pelota al impacto) en m sobre el suelo, vista de referencia."""
    cal_path = ctx.paths.table("calibracion")
    if "y_contacto_px" not in serves or not cal_path.exists():
        return body
    cal = pd.read_csv(cal_path).set_index("vista")
    rows = serves.dropna(subset=["y_contacto_px"])
    rows = rows[rows["metodo"] == "fin_caida_pelota"]          # solo donde se siguió la pelota
    if rows.empty:
        return body
    h = {(r["vista"], int(r["saque"])): (cal.loc[r["vista"], "origen_y_px"] - r["y_contacto_px"])
         * cal.loc[r["vista"], "m_por_px"] for _, r in rows.iterrows() if r["vista"] in cal.index}
    body["altura_contacto_m"] = [h.get((v, int(s)), np.nan) for v, s in zip(body["vista"], body["saque"])]
    return body


def stage_analysis(ctx: Context) -> dict:
    serves = pd.read_csv(ctx.paths.table("saques"))
    acc: dict[str, list] = {k: [] for k in ("events", "phases", "peaks", "sequence",
                                           "jacobian_metrics", "cuerpo",
                                           "posturas", "rom", "palancas", "picos_dinamica",
                                           "picos_articulares")}
    fat_view = ctx.cfg["fatigue"]["view"]
    fat_results = {}
    ref_view = ctx.cfg["serves"]["reference_view"]
    sync_path = ctx.paths.table("sincronizacion")
    lags = pd.read_csv(sync_path).set_index("vista")["lag_s"].to_dict() if sync_path.exists() else {}
    ref_events: dict[int, dict] = {}
    views = [ref_view] + [v for v in ctx.cfg["views"] if v != ref_view]   # la referencia primero
    for view in views:
        per_serve: dict[str, list] = {k: [] for k in PER_SERVE}
        kin = load_kin(ctx, view)
        filt = pd.read_parquet(ctx.view_dir(view) / "markers_filtered.parquet")
        for _, w in serves[serves["vista"] == view].iterrows():
            s = int(w["saque"])
            use_ref = view != ref_view and s in ref_events and view in lags
            r = analyze_serve(ctx, view, kin, filt, w, ref_events.get(s) if use_ref else None,
                              float(lags.get(view, 0.0)))
            if view == ref_view:
                ref_events[s] = r["ev"]
            per_serve["cinematica"].append(r["kin"].assign(saque=s))
            if "jacobian" in r:
                per_serve["jacobiano"].append(r["jacobian"].assign(saque=s))
            for name, df in (r.get("inverse_dynamics") or {}).items():
                per_serve["dinamica_inversa"].append(df.assign(saque=s, parte=name))
            for name, df in (r.get("power") or {}).items():
                per_serve["potencia"].append(df.assign(saque=s, parte=name))
            for key in acc:
                if key in r:
                    acc[key].append(r[key])
            if view == fat_view:
                fat_results[s] = r
        for kind, frames in per_serve.items():
            if frames:
                pd.concat(frames, ignore_index=True).to_parquet(
                    ctx.view_dir(view) / f"saques_{kind}.parquet", index=False)
    if acc["cuerpo"]:
        acc["cuerpo"] = [_add_contact_height(ctx, pd.concat(acc["cuerpo"], ignore_index=True), serves)]
    for key, frames in acc.items():
        if frames:
            ctx.table(pd.concat(frames, ignore_index=True), key)

    # Fatiga y variabilidad entre saques (vista configurada).
    variables = ctx.cfg["fatigue"]["variables"]
    win = serves[serves["vista"] == fat_view].copy()
    win["t_fin_analisis"] = win["t_impacto"] + ctx.cfg["events"]["sequence_margin_s"]
    starts = {s: r["ev"]["inicio"]["t"] for s, r in fat_results.items()}
    win["t_ini"] = win["saque"].map(starts).fillna(win["t_ini"])
    values = per_serve_values({s: r["kin"] for s, r in fat_results.items()}, win, variables,
                              min_valid_frac=ctx.cfg["fatigue"].get("min_valid_frac", 0.8))
    phases = pd.concat([r["phases"] for r in fat_results.values()], ignore_index=True) \
        if fat_results else pd.DataFrame()
    values = pd.concat([values, phase_duration_values(phases)], ignore_index=True)
    trends = trend_table(values)
    perf = [v for v in variables if v.startswith(("rapidez", "omega"))]
    index = fatigue_index(values, perf)
    ctx.table(values, "fatiga_valores_por_saque")
    ctx.table(trends, "fatiga_tendencias")
    ctx.table(index, "fatiga_indice")
    curves = _normalized_curves(fat_results, variables)
    if not curves.empty:
        ctx.table(curves, "curvas_normalizadas")
    # θ/ω/α de cada articulación (más inclinación del tronco), normalizadas inicio -> impacto.
    # Con ángulos anatómicos configurados se usan esos (0 = neutro, + flexión); si no, el interior.
    anat = set((ctx.cfg["views"][fat_view].get("anatomical") or {}).get("angles", {}))
    jvars = {}
    for j in ctx.cfg["views"][fat_view].get("joints", {}):
        fam = "anat" if j in anat else "interior"
        for kind in ("theta", "omega", "alpha"):
            jvars[f"{kind}_{j}"] = {"column": f"{kind}_{fam}_{j}"}
    jvars["theta_incl_tronco"] = {"column": "theta_anat_tronco" if "tronco" in anat else "theta_incl_tronco"}
    for j in anat:     # 1 = todos los marcadores del ángulo con estampa (para marcar la confianza)
        jvars[f"estampa_{j}"] = {"column": f"estampa_{j}"}
    jcurves = _normalized_curves(fat_results, jvars)
    if not jcurves.empty:
        jcurves["convencion"] = "anatomica" if anat else "interior"
        th = jcurves["variable"].str.startswith("theta")
        kin_vars = jcurves["variable"].str.startswith(("theta", "omega", "alpha"))
        jcurves.loc[th, "value"] = np.degrees(jcurves.loc[th, "value"])
        ctx.table(jcurves, "curvas_articulares")
        jb, jr = [], []
        for var, g in jcurves[kin_vars].groupby("variable"):
            band, att = intertrial_variability(g[["trial", "percent", "value"]])
            jb.append(band.assign(variable=var)), jr.append(att.assign(variable=var))
        ctx.table(pd.concat(jb), "variabilidad_banda")
        ctx.table(pd.concat(jr), "variabilidad_rmsd")

    _kinovea_stage(ctx, serves)

    # Asociaciones entre indicadores por saque (Spearman; descriptivo con n = 5).
    wide = values.pivot_table(index="saque", columns="variable", values="valor")
    body_path = ctx.paths.table("cuerpo")
    if body_path.exists():
        b = pd.read_csv(body_path)
        b = b[b["vista"] == fat_view].set_index("saque")
        keep = [c for c in ("elevacion_max_com_m", "vy_max_com_m_s", "grf_pico_bw",
                            "altura_contacto_m") if c in b]
        wide = wide.join(b[keep], how="left")
    corr = spearman_matrix(wide)
    if not corr.empty:
        ctx.table(corr, "correlaciones")
    return dict(values=values, trends=trends, index=index)


def _kinovea_stage(ctx: Context, serves: pd.DataFrame) -> None:
    """Criterio de éxito frente a Kinovea: tablas `validacion_kinovea` (detalle) y
    `criterio_exito` (resumen por magnitud), y series alineadas en parquet."""
    from .analysis.validation import kinovea_validation
    kc = ctx.cfg.get("kinovea") or {}
    if not kc.get("enabled"):
        return
    if not (ctx.paths.root / kc["dir"]).exists():
        ctx.warnings.append(f"kinovea: no existe {kc['dir']}")
        return
    views, impacts = {}, {}
    for v in {c["view"] for c in kc.get("clips", [])}:
        if v not in ctx.cfg["views"]:
            continue
        jp = ctx.view_dir(v) / "saques_jacobiano.parquet"
        views[v] = dict(kin=load_kin(ctx, v), filt=pd.read_parquet(ctx.view_dir(v) / "markers_filtered.parquet"),
                        jac=pd.read_parquet(jp) if jp.exists() else None)
        w = serves[serves["vista"] == v]
        impacts[v] = dict(zip(w["saque"].astype(int), w["t_impacto"].astype(float)))
    det, res, series = kinovea_validation(
        kc, ctx.paths.root, views, impacts, (ctx.cfg.get("referencias") or {}).get("error_jacobiano_meta_pct"),
        ctx.cfg["events"].get("jacobian_min_length_frac") or 0.5)
    if det.empty:
        return
    ctx.table(det, "validacion_kinovea")
    ctx.table(res, "criterio_exito")
    for v, g in series.groupby("vista"):
        g.to_parquet(ctx.view_dir(v) / "validacion_kinovea_series.parquet", index=False)
    seqk = _kinovea_sequence(ctx, series)
    if not seqk.empty:
        ctx.table(seqk, "secuencia_kinovea")
    for _, r in det[(det["ventana"] == "criterio") & ~det["alineacion_ok"]].drop_duplicates("clip").iterrows():
        ctx.warnings.append(f"kinovea {r['clip']}: alineación débil (r = {r['r_alineacion']:.2f}); "
                            "no cuenta para el criterio")


def _kinovea_sequence(ctx: Context, series: pd.DataFrame) -> pd.DataFrame:
    """Secuencia próximo-distal medida en Kinovea (saque digitalizado), con las mismas reglas que la
    del pipeline: referencia externa para el orden y los retrasos."""
    ecfg = ctx.cfg["events"]
    spec = ecfg.get("sequence") or {}
    if not spec or series.empty or "columna_pipeline" not in series:
        return pd.DataFrame()
    order, rows = list(spec), []
    win = (-ecfg.get("sequence_pre_impact_s", 0.5), ecfg.get("sequence_post_impact_s", 0.0))
    for (v, sv), g in series.groupby(["vista", "saque"]):
        ser = {}
        for lab, col in spec.items():
            h = g[g["columna_pipeline"] == col].sort_values("t_rel_ms")
            if len(h):
                ser[lab] = (h["t_rel_ms"].to_numpy(float) / 1000, h["kinovea"].to_numpy(float))
        if len(ser) < 2:
            continue
        pk = peak_times(ser, win, use_abs=not ecfg.get("sequence_signed", False),
                        local=ecfg.get("sequence_local_peaks", False),
                        prominence_frac=ecfg.get("sequence_prominence_frac", 0.15))
        valid = {a: b for a, b in pk.items() if not b.get("censurado")}
        sm = sequence_metrics(valid, order, tie_ms=ecfg.get("sequence_tie_ms", 1e-6))
        rows.append(dict(vista=v, saque=int(sv), fuente="kinovea",
                         **{f"t_{lab}_ms": 1000 * valid[lab]["t"] if lab in valid else np.nan for lab in order},
                         orden_observado=sm["observed"], tau_kendall=sm["tau"], n_eslabones=len(sm["labels"]),
                         desfase_total_ms=sm["desfase_total_ms"],
                         **_lag_columns(valid, ecfg.get("sequence_lag_of") or {}), nota=sm["nota"]))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------- ejecución
def run(config=DEFAULT_CONFIG, stages=STAGES, force_pose: bool = False, root=None) -> Context:
    cfg = load_config(config)
    ctx = Context(cfg, Paths.from_config(cfg, root))
    if "pose" in stages:
        from .video.extract import extract_all
        extract_all(cfg, ctx.paths, force=force_pose)
    if "kinematics" in stages:
        stage_kinematics(ctx)
    if "serves" in stages:
        stage_serves(ctx)
    if "analysis" in stages:
        stage_analysis(ctx)
    # Advertencias persistentes: una corrida parcial conserva las de etapas que no se repitieron.
    warn_path = ctx.paths.table("advertencias")
    if "kinematics" not in stages and warn_path.exists():
        previous = pd.read_csv(warn_path)["advertencia"].dropna().tolist()
        ctx.warnings = list(dict.fromkeys(previous + ctx.warnings))
    if ctx.warnings or "kinematics" in stages:
        ctx.table(pd.DataFrame({"advertencia": list(dict.fromkeys(ctx.warnings))}), "advertencias")
    if "report" in stages:
        from .reporting.report import write_report
        from .reporting.viz import make_figures
        from .reporting.export import write_results_json
        figs = make_figures(ctx)
        write_report(ctx, figs)
        write_results_json(ctx, figs)
    return ctx
