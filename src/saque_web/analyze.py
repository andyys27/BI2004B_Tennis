"""Análisis de un video de una sola cámara, sin marcadores (pipeline web).

`analizar(video, estatura_m, masa_kg, mano)` corre MediaPipe y llama a `procesar_pose`, que hace
todo lo demás a partir de la pose (y se puede probar con datos sintéticos, sin video).
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

from saque.analysis.events import detect_events, peak_times, phase_table, sequence_metrics
from saque.analysis.serves import detect_impacts, serve_windows
from saque.processing.filtering import butter_lp_gaps, longest_run, winter_cutoff
from saque.processing.kinematics import anatomical_kinematics, compute_kinematics
from saque.processing.markers import (NOSE_HEIGHT_FRACTION, Calibration, FOOT, mask_speed,
                                      standing_foot_y_px, to_metric)
from saque.processing.qc import QCLog, fill_short_gaps, markers_in, mask_outliers

from . import settings as S

VERSION = 2
ORDEN = ["rodilla", "cadera", "codo", "muneca"]


class VideoNoValido(ValueError):
    """El video no permite el análisis (mensaje pensado para mostrarse al usuario)."""


# ------------------------------------------------------------------ modelo del cuerpo
def modelo(lado: str) -> dict:
    """Segmentos, articulaciones y ángulos anatómicos del lado de golpeo (vista de perfil)."""
    s = lado
    segments = {"tronco": [f"cadera_{s}", f"hombro_{s}"], "brazo": [f"hombro_{s}", f"codo_{s}"],
                "antebrazo": [f"codo_{s}", f"muneca_{s}"], "muslo": [f"cadera_{s}", f"rodilla_{s}"],
                "pierna": [f"rodilla_{s}", f"tobillo_{s}"], "pie": [f"tobillo_{s}", f"punta_{s}"]}
    joints = {"hombro": [f"cadera_{s}", f"hombro_{s}", f"codo_{s}"],
              "codo": [f"hombro_{s}", f"codo_{s}", f"muneca_{s}"],
              "cadera": [f"hombro_{s}", f"cadera_{s}", f"rodilla_{s}"],
              "rodilla": [f"cadera_{s}", f"rodilla_{s}", f"tobillo_{s}"]}
    anat = {"forward": [f"tobillo_{s}", f"punta_{s}"],
            "angles": {"rodilla": {"type": "flexion", "sign": -1}, "cadera": {"type": "flexion", "sign": 1},
                       "codo": {"type": "flexion_abs"}, "hombro": {"type": "elevation"},
                       "tronco": {"type": "inclination", "segment": "tronco"}}}
    linear = [f"hombro_{s}", f"codo_{s}", f"muneca_{s}", f"cadera_{s}", f"rodilla_{s}"]
    seq = {"rodilla": "omega_interior_rodilla", "cadera": f"speed_cadera_{s}",
           "codo": f"speed_codo_{s}", "muneca": f"speed_muneca_{s}"}
    return dict(segments=segments, joints=joints, anatomical=anat, linear=linear, sequence=seq)


# ------------------------------------------------------------------ pasos
def _landmarks_px(pose: pd.DataFrame, min_vis: float) -> pd.DataFrame:
    """Coordenadas en px por landmark; visibilidad baja -> hueco. Sin estampas."""
    out = pd.DataFrame({"frame": pose["frame"].to_numpy(), "time_s": pose["time_s"].to_numpy()})
    for c in [c for c in pose if c.startswith("x_")]:
        m = c[2:]
        x, y = pose[f"x_{m}"].to_numpy(float, copy=True), pose[f"y_{m}"].to_numpy(float, copy=True)
        if f"vis_{m}" in pose:
            bad = pose[f"vis_{m}"].to_numpy(float) < min_vis
            x[bad] = y[bad] = np.nan
        out[f"x_{m}"], out[f"y_{m}"] = x, y
    return out


def calibracion_por_estatura(px: pd.DataFrame, estatura_m: float) -> Calibration:
    """Escala con la estatura: nariz → pie en la postura más erguida = 0.92 · estatura."""
    cols = [f"y_{m}" for m in FOOT if f"y_{m}" in px]
    if "y_nariz" not in px or not cols:
        raise VideoNoValido("No se ve el cuerpo completo (cabeza y pies) en el video.")
    foot = np.nanmax(px[cols].to_numpy(float), axis=1)
    span = foot - px["y_nariz"].to_numpy(float)
    if not np.isfinite(span).any():
        raise VideoNoValido("No se ve el cuerpo completo (cabeza y pies) en el video.")
    span_px = float(np.nanpercentile(span, 95))
    if span_px < 100:
        raise VideoNoValido("La persona se ve demasiado pequeña en el video: acerca la cámara.")
    origin = standing_foot_y_px(px)
    return Calibration(origin, NOSE_HEIGHT_FRACTION * estatura_m / span_px)


def _filtrar(df: pd.DataFrame, fs: float) -> tuple[pd.DataFrame, list]:
    out, rows = df.copy(), []
    hi = min(S.FILTRO["cutoff_range_hz"][1], 0.4 * fs)
    rango = (min(S.FILTRO["cutoff_range_hz"][0], hi / 2), hi)
    for m in markers_in(df):
        x, y = df[f"x_{m}"].to_numpy(float), df[f"y_{m}"].to_numpy(float)
        fcs = [winter_cutoff(longest_run(s), fs, rango, fallback=S.FILTRO["fallback_cutoff_hz"])["fc"]
               for s in (x, y) if len(longest_run(s)) > 60]
        fc = float(np.median(fcs)) if fcs else min(S.FILTRO["fallback_cutoff_hz"], hi)
        out[f"x_{m}"] = butter_lp_gaps(x, fs, fc, S.FILTRO["order"])
        out[f"y_{m}"] = butter_lp_gaps(y, fs, fc, S.FILTRO["order"])
        rows.append(dict(marcador=m, fc_hz=round(fc, 2)))
    return out, rows


def _relacion_caderas(px: pd.DataFrame) -> float:
    """Ancho horizontal de caderas / longitud del tronco (mediana). De perfil ≈ 0–0.3."""
    need = ["x_cadera_izq", "x_cadera_der", "y_cadera_der", "y_hombro_der", "x_hombro_der"]
    if not all(c in px for c in need):
        return float("nan")
    w = np.abs(px["x_cadera_izq"] - px["x_cadera_der"])
    tr = np.hypot(px["x_hombro_der"] - px["x_cadera_der"], px["y_hombro_der"] - px["y_cadera_der"])
    r = (w / tr).replace([np.inf, -np.inf], np.nan)
    return float(np.nanmedian(r)) if r.notna().any() else float("nan")


def _valor_en(k: pd.DataFrame, col: str, t: float, half_s: float = 0.02) -> float:
    if col not in k:
        return float("nan")
    m = (k["time_s"] - t).abs() <= half_s
    v = k.loc[m, col]
    return float(np.degrees(np.nanmedian(v))) if v.notna().any() else float("nan")


def _num(v):
    if v is None:
        return None
    v = float(v)
    return None if not math.isfinite(v) else round(v, 4)


def _curvas(k: pd.DataFrame, ti: float, mod: dict, paso_s: float = 0.01) -> dict:
    """Curvas remuestreadas cada 10 ms alrededor del impacto, para graficar en la página.
    Ángulos anatómicos en grados; rapideces de la secuencia normalizadas a su máximo (0–1)."""
    a, b = S.CURVAS["desde_s"], S.CURVAS["hasta_s"]
    tq = np.round(np.arange(a, b + paso_s / 2, paso_s), 3)
    t = k["time_s"].to_numpy(float) - ti

    def rs(v: np.ndarray) -> np.ndarray:
        ok = np.isfinite(v)
        if ok.sum() < 2:
            return np.full(tq.size, np.nan)
        out = np.interp(tq, t[ok], v[ok], left=np.nan, right=np.nan)
        # no inventar datos sobre huecos largos
        gap = np.interp(tq, t, (~ok).astype(float), left=1, right=1) > 0.5
        out[gap] = np.nan
        return out

    def lista(v: np.ndarray, nd: int) -> list:
        return [None if not np.isfinite(x) else round(float(x), nd) for x in v]

    c: dict = {"t_ms": [int(round(1000 * x)) for x in tq]}
    for nombre, col in (("rodilla_deg", "theta_anat_rodilla"), ("codo_deg", "theta_anat_codo")):
        if col in k:
            c[nombre] = lista(np.degrees(rs(k[col].to_numpy(float))), 1)
    sec = {}
    for lab, col in mod["sequence"].items():
        if col in k:
            v = rs(k[col].to_numpy(float))
            pre = v[tq <= 0]                      # normalizar con el máximo antes del impacto
            mx = np.nanmax(pre) if np.isfinite(pre).any() else np.nan
            sec[lab] = lista(v / mx if np.isfinite(mx) and mx > 0 else v * np.nan, 3)
    c["secuencia_norm"] = sec
    return c


def _analizar_saque(k: pd.DataFrame, w: pd.Series, lado: str, mod: dict, avisos: list) -> dict:
    s = int(w["saque"])
    t = k["time_s"].to_numpy()
    ser = {"wrist_speed": (t, k[f"speed_muneca_{lado}"].to_numpy()),
           "knee_angle": (t, k["theta_interior_rodilla"].to_numpy()),
           "elbow_angle": (t, k["theta_interior_codo"].to_numpy()),
           "elbow_omega": (t, k["omega_interior_codo"].to_numpy())}
    ev = detect_events(ser, manual={"impacto": float(w["t_impacto"])})
    avisos += [f"Saque {s}: {m}" for m in ev.pop("_warnings")]
    ti = ev["impacto"]["t"]
    fases = {r["fase"]: _num(r["duracion_ms"]) for _, r in phase_table(ev).iterrows()}

    t_inicio = ev.get("inicio", {}).get("t", ti - 2.0)
    m = (k["time_s"] >= t_inicio) & (k["time_s"] <= ti)
    rod = k.loc[m, "theta_anat_rodilla"] if "theta_anat_rodilla" in k else pd.Series(dtype=float)
    flex_rod = float(np.degrees(np.nanmax(rod))) if rod.notna().any() else float("nan")
    metricas = dict(
        flexion_max_rodilla_deg=flex_rod,
        flexion_codo_impacto_deg=_valor_en(k, "theta_anat_codo", ti),
        inclinacion_tronco_impacto_deg=_valor_en(k, "theta_anat_tronco", ti),
        rapidez_pico_muneca_m_s=float(np.nanmax(k.loc[m, f"speed_muneca_{lado}"]))
        if k.loc[m, f"speed_muneca_{lado}"].notna().any() else float("nan"),
        omega_ext_rodilla_rad_s=float(np.nanmax(k.loc[m, "omega_interior_rodilla"]))
        if k.loc[m, "omega_interior_rodilla"].notna().any() else float("nan"),
        altura_contacto_m=float(np.interp(ti, t, k[f"y_muneca_{lado}"].interpolate(limit_direction="both"))),
    )

    series = {lab: (t, k[col].to_numpy()) for lab, col in mod["sequence"].items() if col in k}
    win = (max(t_inicio, ti - S.SECUENCIA["pre_impacto_s"]), ti)
    peaks = peak_times(series, win, use_abs=False, min_valid_frac=S.SECUENCIA["min_valid_frac"],
                       local=True, prominence_frac=S.SECUENCIA["prominence_frac"])
    valid = {a: b for a, b in peaks.items() if not b.get("censurado")}
    sm = sequence_metrics(valid, ORDEN, tie_ms=S.SECUENCIA["tie_ms"])
    piernas = [valid[x]["t"] for x in ("rodilla", "cadera") if x in valid]
    retraso = 1000 * (valid["codo"]["t"] - np.mean(piernas)) if "codo" in valid and len(piernas) == 2 else None
    metricas.update(desfase_rodilla_muneca_ms=sm.get("desfase_total_ms"), tau_proximo_distal=sm.get("tau"),
                    retraso_codo_piernas_ms=retraso)
    secuencia = dict(
        orden_observado=sm.get("observed", ""), n_invertidos=sm.get("n_invertidos"),
        n_eslabones=len(sm.get("labels", [])),
        picos_ms={a: (None if b.get("censurado") else _num(1000 * (b["t"] - ti))) for a, b in peaks.items()},
        no_medibles=[a for a, b in peaks.items() if b.get("censurado")])
    return dict(saque=s, t_impacto_s=_num(ti), fases_ms=fases,
                metricas={a: _num(b) for a, b in metricas.items()}, secuencia=secuencia,
                curvas=_curvas(k, ti, mod))


# ------------------------------------------------------------------ API
def procesar_pose(pose: pd.DataFrame, fs: float, estatura_m: float, masa_kg: float, mano: str = "der",
                  calidad: dict | None = None) -> tuple[dict, dict]:
    """Pose de MediaPipe en malla uniforme (frame, time_s, detected, x_/y_/vis_) -> (resultados, datos).

    `datos` trae las tablas intermedias (px, cinemática) para dibujar el video de control.
    """
    lado = "der" if mano.lower().startswith("d") else "izq"
    mod = modelo(lado)
    avisos: list[str] = []
    calidad = dict(calidad or {}, fps=round(fs, 2))
    calidad["frac_detectado"] = round(float(pose["detected"].mean()), 4)
    if calidad["frac_detectado"] < S.LIMITES["min_frac_detectado"]:
        raise VideoNoValido("La persona no se detecta en buena parte del video: revisa la luz y el encuadre.")
    if fs < S.LIMITES["fps_recomendado"]:
        avisos.append(f"El video es de {fs:.0f} fps: los tiempos de pico y las fases pierden precisión "
                      f"(se recomiendan ≥ {S.LIMITES['fps_recomendado']:.0f} fps).")

    px = _landmarks_px(pose, S.POSE["min_visibility"])
    rel = _relacion_caderas(px)
    calidad["relacion_caderas_tronco"] = _num(rel)
    if np.isfinite(rel) and rel > S.LIMITES["max_relacion_caderas"]:
        avisos.append("La cámara no parece estar de perfil: los ángulos de rodilla, cadera y codo se ven "
                      "acortados. Graba de lado, perpendicular a la línea de fondo.")
    calib = calibracion_por_estatura(px, estatura_m)
    calidad["px_por_m"] = _num(1 / calib.m_per_px)

    log = QCLog()
    m = to_metric(px, calib)
    m = mask_speed(m, fs, S.QC["max_marker_speed_m_s"], log, "web")
    m = mask_outliers(m, "web", log, S.QC["jump_z"], S.QC["jump_min_rel"])
    m = fill_short_gaps(m, "web", log, S.QC["max_gap_s"])
    filt, filtros = _filtrar(m, fs)
    kin = compute_kinematics(filt, fs, mod["segments"], mod["joints"], mod["linear"])
    kin = pd.concat([kin, anatomical_kinematics(filt, fs, mod["anatomical"], mod["joints"], mod["segments"])],
                    axis=1)
    for c in [c for c in kin if c.startswith("omega_")]:
        bad = np.abs(kin[c].to_numpy(float)) > S.QC["max_omega_rad_s"]
        kin.loc[bad, [c, c.replace("omega_", "alpha_", 1)]] = np.nan

    t = kin["time_s"].to_numpy()
    imp = detect_impacts(t, kin[f"y_muneca_{lado}"], kin[f"speed_muneca_{lado}"], None,
                         S.SAQUES["min_separacion_s"])
    imp = imp[imp["prominencia"] >= S.SAQUES["min_prominencia_estaturas"] * estatura_m].reset_index(drop=True)
    imp["saque"] = np.arange(1, len(imp) + 1)
    # Sin pelota: el contacto ocurre ~40 ms después de la altura máxima de la muñeca (en el protocolo,
    # 30–50 ms en los 5 saques). El pico de rapidez 2D de la muñeca no sirve: la mano va hacia la red,
    # en profundidad, y su rapidez proyectada cae justo en el impacto.
    imp["t_impacto"] = imp["t_altura"] + S.SAQUES["impacto_tras_altura_s"]
    if imp.empty:
        raise VideoNoValido("No se detectó ningún saque: la muñeca de golpeo no sube por encima de la cabeza.")
    wins = serve_windows(imp, S.SAQUES["pre_impacto_s"], S.SAQUES["post_impacto_s"], t[0], t[-1])

    saques = []
    for _, w in wins.iterrows():
        sel = (kin["time_s"] >= w["t_ini"]) & (kin["time_s"] <= w["t_fin"])
        try:
            saques.append(_analizar_saque(kin.loc[sel].reset_index(drop=True), w, lado, mod, avisos))
        except (ValueError, KeyError) as e:
            avisos.append(f"Saque {int(w['saque'])}: no se pudo analizar ({e}).")
    if not saques:
        raise VideoNoValido("Se detectaron saques, pero ninguno se pudo analizar completo.")

    resumen = {}
    for key in saques[0]["metricas"]:
        v = np.array([x["metricas"][key] for x in saques if x["metricas"][key] is not None], float)
        resumen[key] = dict(media=_num(v.mean()) if v.size else None,
                            de=_num(v.std(ddof=1)) if v.size > 1 else None, n=int(v.size))
    literatura = []
    for key in ("flexion_max_rodilla_deg", "flexion_codo_impacto_deg"):
        ref, sd = S.REFERENCIAS[key]
        mu = resumen[key]["media"]
        literatura.append(dict(metrica=key, usuario=mu, referencia=ref, de_referencia=sd,
                               diferencia_en_de=_num((mu - ref) / sd) if mu is not None else None))
    res = dict(
        version=VERSION, modo="web_una_camara_sin_marcadores",
        sujeto=dict(estatura_m=estatura_m, masa_kg=masa_kg, mano=lado),
        calidad=calidad, n_saques=len(saques), resumen=resumen, saques=saques,
        literatura=dict(fuente=S.REFERENCIAS["fuente"], comparaciones=literatura),
        avisos=avisos,
        limitaciones=[
            "Una sola cámara 2D: las rotaciones fuera del plano (hombro, tronco) no se miden.",
            "Sin marcadores: en el aire MediaPipe puede doblar la rodilla de forma irreal.",
            "La escala sale de la estatura indicada; las distancias y rapideces tienen ~5–10 % de error.",
            "Análisis técnico con fines educativos: no es un diagnóstico ni una evaluación de riesgo de lesión.",
        ],
        filtros=filtros,
    )
    return res, dict(px=px, kin=kin, impactos=imp)


def analizar(video, estatura_m: float, masa_kg: float, mano: str = "der", salida=None,
             modelo_dir="models", video_control: bool = False, max_frames: int | None = None) -> dict:
    """Video -> resultados (dict). Con `salida` escribe resultados.json (y el video de control con la
    cara pixelada si `video_control`)."""
    from saque.video.pose import ensure_model, extract_pose, to_uniform_grid
    from saque.video.reader import frame_times, probe

    if not (1.0 <= estatura_m <= 2.3) or not (25 <= masa_kg <= 200):
        raise VideoNoValido("Revisa la estatura (m) y la masa (kg).")
    info = probe(Path(video))
    dur = info.n_frames / info.fps
    if dur > S.LIMITES["max_duracion_s"]:
        raise VideoNoValido(f"El video dura {dur:.0f} s; el máximo es {S.LIMITES['max_duracion_s']:.0f} s.")
    if info.fps < S.LIMITES["min_fps"]:
        raise VideoNoValido(f"El video es de {info.fps:.0f} fps; el mínimo es {S.LIMITES['min_fps']:.0f}.")
    model = ensure_model(Path(modelo_dir), S.POSE["model"])
    pose = extract_pose(info, model, S.POSE, max_frames=max_frames, progress_every=0)
    pose["pts_s"] = frame_times(info)[: len(pose)]
    pose = to_uniform_grid(pose)
    fs = float(pose["fps"].iloc[0])
    res, datos = procesar_pose(pose, fs, estatura_m, masa_kg, mano,
                               calidad=dict(duracion_s=round(dur, 2), ancho=info.width, alto=info.height))
    if salida is not None:
        out = Path(salida)
        out.mkdir(parents=True, exist_ok=True)
        (out / "resultados.json").write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
        if video_control:
            from saque.video.overlay import render_overlay
            serves = pd.DataFrame(dict(saque=datos["impactos"]["saque"], t_impacto=datos["impactos"]["t_impacto"],
                                       t_ini=datos["impactos"]["t_impacto"] - 3, t_fin=datos["impactos"]["t_impacto"] + 0.8))
            render_overlay(Path(video), datos["px"], out / "video_control.mp4", serves=serves)
            res["video_control"] = "video_control.mp4"
    return res
