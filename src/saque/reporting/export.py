"""Resumen en JSON para el frontend: reports/resultados.json.

Un solo archivo con lo que una interfaz necesita para mostrar los resultados sin leer los CSV:
metadatos de la sesión, métricas clave por saque, su resumen (media ± DE) y el índice de tablas y
figuras (rutas relativas a reports/). Las tablas completas siguen en reports/tables/<tema>/ y las series en
data/processed/<vista>/*.parquet.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
import pandas as pd

# Variables clave por saque: (nombre, unidad, descripción).
METRICS = {
    "flexion_max_rodilla_deg": ("°", "Flexión máxima de rodilla (posición de trofeo); 0 = extendida"),
    "flexion_codo_impacto_deg": ("°", "Flexión de codo en el impacto; 0 = extendido (solo con estampa)"),
    "extension_cadera_impacto_deg": ("°", "Extensión de cadera en el impacto (muslo detrás del tronco); "
                                          "confianza baja: sin estampa en el aire"),
    "inclinacion_tronco_impacto_deg": ("°", "Inclinación del tronco en el impacto respecto a la vertical; "
                                            "+ hacia adelante, − hacia atrás"),
    "extension_rodilla_empuje_deg": ("°", "Extensión de rodilla en el empuje: flexión en el trofeo − "
                                          "flexión al perder la estampa (≈ 100 ms antes del impacto)"),
    "rapidez_pico_muneca_m_s": ("m/s", "Rapidez pico de la muñeca de golpeo"),
    "omega_ext_rodilla_rad_s": ("rad/s", "Pico de velocidad angular de extensión de rodilla (empuje)"),
    "retraso_codo_piernas_ms": ("ms", "Pico del codo − pico de las piernas (rodilla y cadera); + = espera. "
                                "Vacío si el pico del codo cae en un hueco de datos (no medible)"),
    "altura_contacto_m": ("m", "Altura de la muñeca en el impacto"),
    "desfase_rodilla_muneca_ms": ("ms", "Desfase entre el pico de extensión de rodilla y el de la muñeca"),
    "tau_proximo_distal": ("", "τ de Kendall del orden próximo-distal (1 = ideal)"),
    "error_jacobiano_pct": ("%", "Error RMSE/pico de la rapidez |v| de la muñeca, J(θ)·ω frente a la "
                                "medida (impacto − 300 ms a impacto + 50 ms, sin fotogramas con escorzo)"),
    "error_jacobiano_vector_pct": ("%", "Error RMSE/pico del vector velocidad (magnitud y dirección), "
                                       "misma ventana"),
    "elevacion_max_com_m": ("m", "Elevación máxima del centro de masa"),
    "grf_pico_bw": ("BW", "Fuerza vertical del suelo estimada (pico, en pesos corporales)"),
}


def _read(path: Path) -> pd.DataFrame:
    return pd.read_csv(path) if path.exists() else pd.DataFrame()


def _clean(x):
    """NaN/inf -> None y tipos de numpy -> nativos (JSON válido)."""
    if isinstance(x, dict):
        return {k: _clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [_clean(v) for v in x]
    if isinstance(x, np.bool_):
        return bool(x)
    if isinstance(x, (np.integer,)):
        return int(x)
    if isinstance(x, (float, np.floating)):
        return None if not math.isfinite(float(x)) else round(float(x), 4)
    return x


def _posture(post: pd.DataFrame, view: str, event: str, var: str, sign: float = 1.0,
             only_high: bool = False) -> dict[int, float]:
    """Ángulo anatómico (°) en un evento por saque. Si no hay theta_anat_*, usa 180° − interior."""
    anat = f"theta_anat_{var}"
    d = post[(post["vista"] == view) & (post["evento"] == event)]
    if anat in set(d["variable"]):
        d = d[d["variable"] == anat]
        if only_high and "confianza" in d:
            d = d[d["confianza"] == "alta"]
        return {int(s): sign * v for s, v in zip(d["saque"], d["valor"])}
    d = d[d["variable"] == f"theta_interior_{var}"]
    return {int(s): 180.0 - v for s, v in zip(d["saque"], d["valor"])}   # interior -> flexión


def _criterio(paths, meta, resumen) -> dict:
    """Criterio de éxito: concordancia con Kinovea por magnitud (°, rad/s, m/s); ver analysis/validation."""
    out = dict(meta_pct=meta,
               definicion="RMSE / pico de Kinovea en todo el clip validado; en variables del brazo se "
                          "excluyen fotogramas con escorzo. Cumple si <= extremo superior de la meta.")
    res, det = _read(paths.table("criterio_exito")), _read(paths.table("validacion_kinovea"))
    if not res.empty:
        out["por_magnitud"] = [{k: _clean(v) for k, v in r.items()} for r in res.to_dict("records")]
        out["cumple"] = bool(res["cumple"].all())
    if not det.empty:
        d = det[det["ventana"] == "criterio"]
        out["variables"] = [dict(vista=r["vista"], saque=_clean(r["saque"]), variable=r["variable"],
                                 magnitud=r["magnitud"], error_pct=_clean(r["pct_pico"]), r=_clean(r["r"]),
                                 cuenta=bool(r["cuenta_para_criterio"]),
                                 cumple=None if not r["cuenta_para_criterio"] else bool(r["cumple"]),
                                 nota=r["nota"] if isinstance(r["nota"], str) else "")
                            for _, r in d.iterrows()]
    jac = resumen.get("error_jacobiano_pct", {}).get("media")
    out["error_jacobiano_interno_pct"] = jac
    return out


def per_serve_metrics(paths, view: str) -> pd.DataFrame:
    """Tabla saque × métrica de la vista sagital (la de `fatigue.view`)."""
    post, seq, jac = _read(paths.table("posturas")), _read(paths.table("sequence")), _read(paths.table("jacobian_metrics"))
    body, fat, jp = _read(paths.table("cuerpo")), _read(paths.table("fatiga_valores_por_saque")), _read(paths.table("picos_articulares"))
    serves = _read(paths.table("saques"))
    ids = sorted(int(s) for s in serves.loc[serves["vista"] == view, "saque"]) if not serves.empty else []
    cols: dict[str, dict[int, float]] = {}
    if not post.empty:
        cols["flexion_max_rodilla_deg"] = _posture(post, view, "max_flex_rodilla", "rodilla", only_high=True)
        cols["flexion_codo_impacto_deg"] = _posture(post, view, "impacto", "codo", only_high=True)
        if "theta_anat_cadera" in set(post["variable"]):
            cols["extension_cadera_impacto_deg"] = _posture(post, view, "impacto", "cadera", sign=-1.0)
        if "theta_anat_tronco" in set(post["variable"]):
            cols["inclinacion_tronco_impacto_deg"] = _posture(post, view, "impacto", "tronco")
    if not fat.empty:
        d = fat[fat["variable"] == "rapidez_pico_muneca"]
        cols["rapidez_pico_muneca_m_s"] = dict(zip(d["saque"].astype(int), d["valor"]))
    pk = _read(paths.table("peaks"))
    if not pk.empty:
        d = pk[(pk["vista"] == view) & (pk["serie"] == "rodilla")]
        cols["omega_ext_rodilla_rad_s"] = dict(zip(d["saque"].astype(int), d["amplitud"]))
    for df, src, dst, k in ((seq, "desfase_total_ms", "desfase_rodilla_muneca_ms", 1.0),
                            (seq, "retraso_codo_ms", "retraso_codo_piernas_ms", 1.0),
                            (body, "altura_contacto_m", "altura_contacto_m", 1.0),
                            (body, "extension_rodilla_empuje_deg", "extension_rodilla_empuje_deg", 1.0),
                            (seq, "tau_kendall", "tau_proximo_distal", 1.0),
                            (jac, "rmse_rel_pico", "error_jacobiano_pct", 100.0),
                            (jac, "rmse_vec_rel_pico", "error_jacobiano_vector_pct", 100.0),
                            (body, "elevacion_max_com_m", "elevacion_max_com_m", 1.0),
                            (body, "grf_pico_bw", "grf_pico_bw", 1.0)):
        if not df.empty and src in df:
            d = df[df["vista"] == view]
            cols[dst] = dict(zip(d["saque"].astype(int), d[src] * k))
    out = pd.DataFrame({m: [cols.get(m, {}).get(s, np.nan) for s in ids] for m in METRICS}, index=ids)
    out.index.name = "saque"
    return out


def write_results_json(ctx, figures: list[Path]) -> Path:
    cfg, rep, paths = ctx.cfg, ctx.paths.reports, ctx.paths
    view = cfg["fatigue"]["view"]
    cal, serves, phases = _read(paths.table("calibracion")), _read(paths.table("saques")), _read(paths.table("phases"))
    metrics = per_serve_metrics(paths, view)

    views = {}
    for v, vc in cfg["views"].items():
        c = cal[cal["vista"] == v].iloc[0].to_dict() if not cal.empty and v in set(cal["vista"]) else {}
        views[v] = dict(video=vc.get("video"),
                        plano="sagital" if v == view else "frontal",
                        fps=c.get("fps"), px_por_m=c.get("px_por_m"),
                        frac_detectado=c.get("frac_detectado"),
                        figura_impactos=paths.figure(f"impactos_{v}").relative_to(rep).as_posix())

    saques = []
    for s, row in metrics.iterrows():
        sv = serves[(serves["vista"] == view) & (serves["saque"] == s)] if not serves.empty else serves
        ph = phases[(phases["vista"] == view) & (phases["saque"] == s)] if not phases.empty else phases
        saques.append(dict(
            saque=int(s),
            t_impacto_s=float(sv["t_impacto"].iloc[0]) if len(sv) else None,
            fases_ms={r["fase"]: r["duracion_ms"] for _, r in ph.iterrows()},
            metricas=row.to_dict()))

    resumen = {m: dict(media=metrics[m].mean(), de=metrics[m].std(), n=int(metrics[m].notna().sum()),
                       unidad=u, descripcion=d) for m, (u, d) in METRICS.items()}
    refs = cfg.get("referencias") or {}
    literatura = []
    for metric, key in (("flexion_max_rodilla_deg", "flexion_rodilla_trofeo_deg"),
                        ("flexion_codo_impacto_deg", "flexion_codo_impacto_deg")):
        if refs.get(key) and resumen[metric]["n"]:
            r, ref = resumen[metric], refs[key]
            literatura.append(dict(metrica=metric, jugadora=r["media"], de=r["de"], n=r["n"],
                                   referencia=ref[0], de_referencia=ref[1],
                                   diferencia=r["media"] - ref[0],
                                   diferencia_en_de=(r["media"] - ref[0]) / ref[1]))
    meta = refs.get("error_jacobiano_meta_pct")

    def by_group(files):
        out: dict[str, list[str]] = {}
        for f in sorted(files):
            rel = Path(f).relative_to(rep)
            out.setdefault(rel.parts[1] if len(rel.parts) > 2 else "otros", []).append(rel.as_posix())
        return out

    warn = _read(paths.table("advertencias"))
    data = dict(
        version=2,
        sujeto={k: cfg["subject"][k] for k in ("height_m", "body_mass_kg", "hitting_side")},
        vista_sagital=view,
        vistas=views,
        n_saques=len(saques),
        resumen=resumen,
        saques=saques,
        literatura=dict(fuente=refs.get("fuente"), comparaciones=literatura),
        criterio_exito=_criterio(paths, meta, resumen),
        advertencias=warn["advertencia"].dropna().tolist() if not warn.empty else [],
        tablas=by_group(paths.tables.rglob("*.csv")),
        figuras=by_group(figures),
        series={v: sorted(p.relative_to(ctx.paths.root).as_posix()
                          for p in (ctx.paths.processed / v).glob("*.parquet"))
                for v in cfg["views"]},
    )
    out = rep / "resultados.json"
    out.write_text(json.dumps(_clean(data), ensure_ascii=False, indent=2))
    return out
