"""Criterio de éxito: mediciones automáticas (MediaPipe + estampas) frente a Kinovea.

Kinovea es la digitalización manual del equipo sobre el mismo video. Las comparaciones se declaran en
`config/pipeline.yaml` (bloque `kinovea`), agrupadas en *clips*: exportaciones que comparten eje de
tiempo. Cada clip se alinea una vez con el video (desfase que maximiza la correlación de su señal
`align`), buscando en todos los saques de la vista; el saque validado sale de esa alineación.

Error del criterio (declarado de antemano, una sola definición):
    RMSE / pico de |Kinovea| en todo el clip.
    En las variables del brazo (`arm: true`) se excluyen los fotogramas con escorzo (brazo o antebrazo
    proyectado < `min_length_frac` de su mediana): ahí el brazo apunta a la cámara y ninguna medición
    2D, manual o automática, es válida.
Además se reporta la ventana del impacto (informativa, no cuenta para el criterio).

Desfase común por vista (`shared_offset`, por defecto sí): todas las exportaciones de una vista salen
del mismo video en Kinovea y comparten origen de tiempo. Cada clip se alinea por separado y se usa la
mediana de sus desfases: un clip alineado con una señal lenta (p. ej. la altura de la muñeca, dominada
por el lanzamiento) puede quedar desplazado varios fotogramas sin que su r lo delate.

Velocidades angulares de Kinovea: se derivan del ángulo de Kinovea con el mismo pasa-bajas que el
pipeline (sus columnas v_* traen saltos de ±360° al cruzar ±180°). Resultado en rad/s.

Kinovea no es un estándar de oro (mismo video, mismas estampas, mismo 2D): esto mide concordancia
entre la medición automática y la manual, no exactitud absoluta.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ..processing.filtering import butter_lp_gaps, derivative

UNITS = {"angulo": "°", "velocidad_angular": "rad/s", "velocidad_lineal": "m/s", "posicion": "m"}


def align_offset(t_pipe, y_pipe, t_k, y_k, windows, fs: float = 120.0) -> tuple[float, float]:
    """(r, desfase_s) tal que t_video = t_kinovea + desfase; busca dentro de cada ventana de `windows`."""
    t_pipe = np.asarray(t_pipe, float)
    y_pipe = pd.Series(np.asarray(y_pipe, float)).interpolate(limit_direction="both").to_numpy()
    t_k, y_k = np.asarray(t_k, float), np.asarray(y_k, float)
    ok = np.isfinite(t_k) & np.isfinite(y_k)
    t_k, y_k = t_k[ok], y_k[ok]
    kg = np.arange(t_k.min(), t_k.max(), 1 / fs)
    ky = np.interp(kg, t_k, y_k)
    if isinstance(windows[0], (int, float)):
        windows = [windows]
    best = (-np.inf, np.nan)
    for w in windows:
        grid = np.arange(w[0], w[1], 1 / fs)
        py = np.interp(grid, t_pipe, y_pipe)
        for i in range(len(grid) - len(kg)):
            seg = py[i:i + len(kg)]
            if np.std(seg) < 1e-12:
                continue
            r = np.corrcoef(seg, ky)[0, 1]
            if np.isfinite(r) and r > best[0]:
                best = (float(r), float(grid[i] - kg[0]))
    return best


def r_at_offset(t_pipe, y_pipe, t_k, y_k, offset: float) -> float:
    """Correlación entre Kinovea y el pipeline con un desfase dado (t_video = t_kinovea + desfase)."""
    t_pipe = np.asarray(t_pipe, float)
    y_pipe = pd.Series(np.asarray(y_pipe, float)).interpolate(limit_direction="both").to_numpy()
    t_k, y_k = np.asarray(t_k, float), np.asarray(y_k, float)
    ok = np.isfinite(t_k) & np.isfinite(y_k)
    yi = np.interp(t_k[ok] + offset, t_pipe, y_pipe, left=np.nan, right=np.nan)
    m = np.isfinite(yi)
    return float(np.corrcoef(yi[m], y_k[ok][m])[0, 1]) if m.sum() > 3 else np.nan


def _metrics(y_pipe, y_k, mask) -> dict:
    m = mask & np.isfinite(y_pipe) & np.isfinite(y_k)
    if m.sum() < 3:
        return dict(n=int(m.sum()), r=np.nan, rmse=np.nan, sesgo=np.nan, pico_kinovea=np.nan, pct_pico=np.nan)
    e = y_pipe[m] - y_k[m]
    rmse = float(np.sqrt(np.mean(e ** 2)))
    pk = float(np.nanmax(np.abs(y_k[m])))
    return dict(n=int(m.sum()), r=float(np.corrcoef(y_pipe[m], y_k[m])[0, 1]), rmse=rmse,
                sesgo=float(e.mean()), pico_kinovea=pk, pct_pico=100 * rmse / pk if pk else np.nan)


def _angle(u, v):
    c = (u * v).sum(1) / (np.linalg.norm(u, axis=1) * np.linalg.norm(v, axis=1))
    return np.degrees(np.arccos(np.clip(c, -1, 1)))


def kinovea_series(frames: dict, spec: dict, fc: float) -> tuple[np.ndarray, np.ndarray]:
    """(t, y) de Kinovea según `spec` (ver config). Ángulos en °, velocidades angulares en rad/s."""
    t, df = frames[spec["file"]]
    if "angle_from" in spec:
        (px, py), (jx, jy), (dx, dy) = spec["angle_from"]
        y = _angle(np.c_[df[px] - df[jx], df[py] - df[jy]].astype(float),
                   np.c_[df[dx] - df[jx], df[dy] - df[jy]].astype(float))
    else:
        y = df[spec["col"]].to_numpy(float)
        if spec.get("abs"):
            y = np.abs(y)
        y = y * spec.get("scale", 1.0)
    if spec.get("derive"):
        fs = 1 / np.median(np.diff(t))
        grid = np.arange(t[0], t[-1], 1 / fs)
        yg = butter_lp_gaps(np.interp(grid, t, y), fs, fc)
        return grid, np.radians(derivative(yg, fs))
    return t, y


def pipeline_series(kin: pd.DataFrame, jac: pd.DataFrame | None, col: str) -> tuple[np.ndarray, np.ndarray]:
    if col.startswith("jacobiano:"):
        if jac is None or jac.empty:
            return np.array([]), np.array([])
        jac = jac.sort_values("time_s")
        return jac["time_s"].to_numpy(float), jac[col.split(":", 1)[1]].to_numpy(float)
    y = kin[col].to_numpy(float)
    if col.startswith("theta_"):
        y = np.degrees(y) if np.nanmax(np.abs(y)) < 7 else y
    return kin["time_s"].to_numpy(float), y


def foreshortening(filt: pd.DataFrame, t_eval, window, segs, frac: float) -> np.ndarray:
    """True donde algún segmento proyectado mide < frac × su mediana en `window` (escorzo)."""
    w = ((filt["time_s"] >= window[0]) & (filt["time_s"] <= window[1])).to_numpy()
    short = np.zeros(len(filt), bool)
    for a, b in segs:
        if f"x_{a}" not in filt or f"x_{b}" not in filt:
            continue
        L = np.hypot(filt[f"x_{b}"] - filt[f"x_{a}"], filt[f"y_{b}"] - filt[f"y_{a}"]).to_numpy()
        short |= L < frac * np.nanmedian(L[w])
    return np.interp(np.asarray(t_eval, float), filt["time_s"].to_numpy(), short.astype(float)) > 0


def _load_frames(clip: dict, kcfg: dict, root: Path) -> dict:
    d = Path(root) / kcfg["dir"]
    frames = {}
    for key, f in clip["files"].items():
        df = pd.read_csv(d / f["path"])
        frames[key] = (df[f["time"]].to_numpy(float) * f.get("scale", 1.0), df)
    return frames


def clip_alignment(clip: dict, kcfg: dict, root: Path, kin: pd.DataFrame,
                   impacts: dict[int, float]) -> dict:
    """Alineación propia del clip: saque (declarado o sugerido), r y desfase."""
    frames = _load_frames(clip, kcfg, root)
    fc = kcfg.get("omega_cutoff_hz", 10.0)
    tk, yk = kinovea_series(frames, clip["align"]["kinovea"], fc)
    span = float(np.nanmax(tk) - np.nanmin(tk))       # la ventana debe caber el clip completo
    win = lambda ti: (ti - 3.0 - span / 2, ti + 1.0 + span / 2)
    tp, yp = pipeline_series(kin, None, clip["align"]["pipeline"])
    # Saque sugerido por la correlación (solo como verificación: los saques se parecen demasiado).
    r_by = {s: align_offset(tp, yp, tk, yk, [win(ti)]) for s, ti in impacts.items()}
    sugerido = max(r_by, key=lambda s: r_by[s][0])
    serve = clip.get("serve", kcfg.get("serve"))         # saque declarado por quien digitalizó
    if serve is None or int(serve) not in impacts:
        serve = sugerido
    serve = int(serve)
    return dict(serve=serve, r=r_by[serve][0], offset=r_by[serve][1], sugerido=sugerido,
                r_sugerido=r_by[sugerido][0])


def validate_clip(clip: dict, kcfg: dict, root: Path, kin: pd.DataFrame, filt: pd.DataFrame,
                  jac_all: pd.DataFrame | None, impacts: dict[int, float], min_length_frac: float = 0.5,
                  side: str = "der", offset: float | None = None,
                  alignment: dict | None = None) -> tuple[list[dict], dict]:
    """Filas de la tabla y series alineadas de un clip. `offset`: desfase impuesto (común a la
    vista); sin él se usa el propio del clip."""
    frames = _load_frames(clip, kcfg, root)
    fc = kcfg.get("omega_cutoff_hz", 10.0)
    al = alignment or clip_alignment(clip, kcfg, root, kin, impacts)
    serve, sugerido = al["serve"], al["sugerido"]
    off = al["offset"] if offset is None else float(offset)
    tk, yk = kinovea_series(frames, clip["align"]["kinovea"], fc)
    tp, yp = pipeline_series(kin, None, clip["align"]["pipeline"])
    r_al = al["r"] if offset is None else r_at_offset(tp, yp, tk, yk, off)
    t_imp = impacts[serve]
    jac = None if jac_all is None or serve is None else jac_all[jac_all["saque"] == serve]
    align_ok = bool(r_al >= kcfg.get("min_align_r", 0.9))
    iw = kcfg.get("impact_window_ms", [-300, 50])
    arm_segs = [(f"hombro_{side}", f"codo_{side}"), (f"codo_{side}", f"muneca_{side}")]
    rows, series = [], {}
    for comp in clip["compare"]:
        tk, yk = kinovea_series(frames, comp["kinovea"], fc)
        tv = tk + off
        tp, yp = pipeline_series(kin, jac, comp["pipeline"])
        ypi = np.interp(tv, tp, yp, left=np.nan, right=np.nan) if len(tp) else np.full(len(tv), np.nan)
        if comp.get("relative"):
            both = np.isfinite(ypi) & np.isfinite(yk)
            ypi, yk = ypi - np.nanmean(ypi[both]), yk - np.nanmean(yk[both])
        esc = (foreshortening(filt, tv, (t_imp - 3.0, t_imp + 1.0), arm_segs, min_length_frac)
               if comp.get("arm") and np.isfinite(t_imp) else np.zeros(len(tv), bool))
        crit = ~esc
        imp = crit & (tv >= t_imp + iw[0] / 1000) & (tv <= t_imp + iw[1] / 1000)
        key = f"{clip['view']} · {comp['name']} · {comp['magnitud']}"
        series[key] = pd.DataFrame(dict(t_rel_ms=1000 * (tv - t_imp), kinovea=yk, pipeline=ypi, escorzo=esc,
                                        columna_pipeline=comp["pipeline"], saque=serve))
        cuenta = bool(comp.get("criterio", True)) and align_ok
        for ventana, m in (("criterio", crit), (f"impacto {iw[0]}/+{iw[1]} ms (informativa)", imp)):
            met = _metrics(ypi, yk, m)
            rows.append(dict(vista=clip["view"], clip=clip["name"], saque=serve, variable=comp["name"],
                             magnitud=comp["magnitud"], unidad=UNITS.get(comp["magnitud"], ""),
                             ventana=ventana, **met, escorzo_excluido=bool(comp.get("arm")),
                             r_alineacion=r_al, desfase_s=off, alineacion_ok=align_ok,
                             r_alineacion_propia=al["r"], desfase_propio_s=al["offset"],
                             saque_sugerido_correlacion=sugerido,
                             r_alineacion_sugerido=al["r_sugerido"],
                             cuenta_para_criterio=cuenta and ventana == "criterio",
                             nota=comp.get("nota", "")))
    return rows, series


def kinovea_validation(kcfg: dict, root: Path, views: dict, impacts: dict, meta_pct: list | None,
                       min_length_frac: float = 0.5) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """(detalle, resumen por magnitud, series). `views[v]` = dict(kin, filt, jac)."""
    rows, series = [], []
    clips = [c for c in kcfg.get("clips", []) if views.get(c["view"]) is not None and c["view"] in impacts]
    als = [clip_alignment(c, kcfg, root, views[c["view"]]["kin"], impacts[c["view"]]) for c in clips]
    common: dict[tuple, float] = {}
    if kcfg.get("shared_offset", True):          # mismo video y mismo saque -> mismo origen de tiempo
        own: dict[tuple, list[float]] = {}
        for clip, al in zip(clips, als):
            own.setdefault((clip["view"], al["serve"]), []).append(al["offset"])
        common = {k: float(np.median(o)) for k, o in own.items()}
    for clip, al in zip(clips, als):
        v = views[clip["view"]]
        r, s = validate_clip(clip, kcfg, root, v["kin"], v["filt"], v.get("jac"), impacts[clip["view"]],
                             min_length_frac, offset=common.get((clip["view"], al["serve"])),
                             alignment=al)
        rows += r
        series += [d.assign(serie=k, vista=clip["view"]) for k, d in s.items()]
    det = pd.DataFrame(rows)
    if det.empty:
        return det, pd.DataFrame(), pd.DataFrame()
    lim = meta_pct[-1] if meta_pct else np.nan
    det["cumple"] = np.where(det["ventana"] == "criterio", det["pct_pico"] <= lim, np.nan)
    c = det[det["cuenta_para_criterio"] & det["pct_pico"].notna()]
    res = (c.groupby("magnitud")
           .agg(n_variables=("pct_pico", "size"), error_mediana_pct=("pct_pico", "median"),
                error_max_pct=("pct_pico", "max"), r_mediana=("r", "median"),
                n_cumplen=("cumple", lambda x: int(np.nansum(x.astype(float)))))
           .reset_index())
    res["unidad"] = res["magnitud"].map(UNITS)
    res["meta_pct"] = lim
    res["cumple"] = res["n_cumplen"] == res["n_variables"]
    order = {"angulo": 0, "velocidad_angular": 1, "velocidad_lineal": 2}
    res = res.sort_values("magnitud", key=lambda s: s.map(order).fillna(9)).reset_index(drop=True)
    return det, res, pd.concat(series, ignore_index=True) if series else pd.DataFrame()
