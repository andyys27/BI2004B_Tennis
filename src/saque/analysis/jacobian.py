"""Velocidad de la mano con el Jacobiano:  v = v_hombro + J(θ) ω  (brazo planar de 2 eslabones).

Ángulos absolutos θ1 (brazo) y θ2 (antebrazo) respecto a la horizontal, y hacia arriba.
OJO: la validación frente a la derivada directa de la muñeca es casi una identidad (las longitudes
salen de los mismos marcadores); lo informativo es el CV de las longitudes (¿rigidez/perspectiva?)
y la descomposición por articulación.
"""
from __future__ import annotations
import numpy as np
import pandas as pd


def segment_lengths(df: pd.DataFrame, prox: str, dist: str) -> dict:
    d = np.hypot(df[f"x_{dist}"] - df[f"x_{prox}"], df[f"y_{dist}"] - df[f"y_{prox}"]).to_numpy()
    if not np.isfinite(d).any():
        return dict(L=np.nan, cv=np.nan, l_min=np.nan, l_max=np.nan)
    return dict(L=float(np.nanmedian(d)), cv=float(np.nanstd(d) / np.nanmean(d)),
                l_min=float(np.nanmin(d)), l_max=float(np.nanmax(d)))


def jacobian_2link(th1, th2, L1: float, L2: float) -> np.ndarray:
    th1, th2 = np.asarray(th1, float), np.asarray(th2, float)
    J = np.empty((len(th1), 2, 2))
    J[:, 0, 0], J[:, 0, 1] = -L1 * np.sin(th1), -L2 * np.sin(th2)
    J[:, 1, 0], J[:, 1, 1] = L1 * np.cos(th1), L2 * np.cos(th2)
    return J


def hand_velocity(J: np.ndarray, w1, w2, v_shoulder: np.ndarray | None = None) -> np.ndarray:
    w = np.stack([np.asarray(w1, float), np.asarray(w2, float)], axis=1)[..., None]
    v = (J @ w)[..., 0]
    return v if v_shoulder is None else v + v_shoulder


def contributions(J: np.ndarray, w1, w2, v_hand: np.ndarray) -> pd.DataFrame:
    """Aporte de cada articulación a la velocidad de la mano, proyectado sobre su dirección.

    frac_* = (c_i · v) / |v|².  Con hombro fijo, frac_hombro + frac_codo = 1.
    """
    c1 = J[:, :, 0] * np.asarray(w1, float)[:, None]
    c2 = J[:, :, 1] * np.asarray(w2, float)[:, None]
    den = (v_hand ** 2).sum(axis=1)
    ok = den > 1e-9
    f1, f2 = np.full(len(den), np.nan), np.full(len(den), np.nan)
    f1[ok], f2[ok] = (c1 * v_hand).sum(1)[ok] / den[ok], (c2 * v_hand).sum(1)[ok] / den[ok]
    return pd.DataFrame(dict(contrib_hombro_x=c1[:, 0], contrib_hombro_y=c1[:, 1],
                             contrib_codo_x=c2[:, 0], contrib_codo_y=c2[:, 1],
                             frac_hombro=f1, frac_codo=f2))


def jacobian_from_kinematics(kin: pd.DataFrame, filt: pd.DataFrame, upper="brazo", fore="antebrazo",
                             shoulder="hombro", elbow="codo", wrist="muneca",
                             cv_warn: float = 0.05,
                             window: tuple[float, float] | None = None,
                             min_length_frac: float | None = None) -> tuple[pd.DataFrame, dict]:
    """Calcula v_J, contribuciones y métricas de validación. `kin` y `filt` comparten la malla.

    `window` (t0, t1): ventana crítica del gesto donde se evalúa el error principal
    (`rmse_rel_pico`, `corr_speed`). Sobre todo el recorte el RMSE se diluye con la quietud previa
    (v ≈ 0 en ambas señales); ese valor se conserva en `rmse_rel_pico_completo`.
    `frac_valida_ventana` es la fracción de la ventana con ambas rapideces disponibles.
    `min_length_frac`: fotogramas donde brazo o antebrazo proyectado mide menos de esa fracción de su
    mediana (escorzo: el segmento apunta a la cámara) quedan fuera del error. Ahí el modelo planar
    rígido no aplica: ω 2D se dispara y J(θ)ω la multiplica por la longitud completa.
    `frac_escorzo_ventana` es la fracción de la ventana excluida por ese motivo.
    `rmse_rel_pico` compara la RAPIDEZ |v| (magnitud). `rmse_vec_rel_pico` compara el vector v
    completo (|v_J − v_directa|) y `err_direccion_mediana_deg` el ángulo entre ambos: el modelo de
    longitudes fijas no reproduce el término radial L̇ del 2D y su dirección se desvía.
    """
    l1 = segment_lengths(filt, shoulder, elbow)
    l2 = segment_lengths(filt, elbow, wrist)
    J = jacobian_2link(kin[f"theta_seg_{upper}"], kin[f"theta_seg_{fore}"], l1["L"], l2["L"])
    vs = np.stack([kin[f"vx_{shoulder}"], kin[f"vy_{shoulder}"]], axis=1)
    vJ = hand_velocity(J, kin[f"omega_seg_{upper}"], kin[f"omega_seg_{fore}"], vs)
    vd = np.stack([kin[f"vx_{wrist}"], kin[f"vy_{wrist}"]], axis=1)
    out = pd.DataFrame({"time_s": kin["time_s"], "vx_J": vJ[:, 0], "vy_J": vJ[:, 1],
                        "speed_J": np.hypot(*vJ.T), "speed_directa": np.hypot(*vd.T)})
    out = pd.concat([out, contributions(J, kin[f"omega_seg_{upper}"], kin[f"omega_seg_{fore}"], vJ - vs)],
                    axis=1)
    pico = float(out["speed_directa"].max())
    fin = np.isfinite(out[["speed_J", "speed_directa"]].to_numpy()).all(axis=1)
    win = (np.ones(len(out), bool) if window is None else
           ((out["time_s"] >= window[0]) & (out["time_s"] <= window[1])).to_numpy())
    short = np.zeros(len(out), bool)
    if min_length_frac:
        for (p, d), L in (((shoulder, elbow), l1["L"]), ((elbow, wrist), l2["L"])):
            lt = np.hypot(filt[f"x_{d}"] - filt[f"x_{p}"], filt[f"y_{d}"] - filt[f"y_{p}"]).to_numpy()
            short |= lt < min_length_frac * L

    def _err(m):
        d = out.loc[m & fin]
        if len(d) < 3:
            return np.nan, np.nan
        e = float(np.sqrt(np.mean((d["speed_J"] - d["speed_directa"]) ** 2)))
        return e, float(np.corrcoef(d["speed_J"], d["speed_directa"])[0, 1])

    rmse, corr = _err(win & ~short)
    mv = win & ~short & fin & np.isfinite(vd).all(axis=1)
    dv = vJ[mv] - vd[mv]
    rmse_vec = float(np.sqrt(np.mean((dv ** 2).sum(axis=1)))) if mv.sum() >= 3 else np.nan
    dang = np.angle(np.exp(1j * (np.arctan2(vJ[mv, 1], vJ[mv, 0]) - np.arctan2(vd[mv, 1], vd[mv, 0]))))
    err_dir = float(np.degrees(np.median(np.abs(dang)))) if mv.sum() >= 3 else np.nan
    rmse_all, corr_all = _err(np.ones(len(out), bool))
    met = dict(L_brazo=l1["L"], cv_brazo=l1["cv"], L_antebrazo=l2["L"], cv_antebrazo=l2["cv"],
               rmse_speed=rmse, rmse_rel_pico=rmse / pico if pico else np.nan, corr_speed=corr,
               frac_valida_ventana=float(fin[win].mean()) if win.any() else np.nan,
               frac_escorzo_ventana=float(short[win].mean()) if win.any() else np.nan,
               rmse_vec_rel_pico=rmse_vec / pico if pico else np.nan,
               err_direccion_mediana_deg=err_dir,
               rmse_rel_pico_completo=rmse_all / pico if pico else np.nan,
               corr_speed_completo=corr_all,
               pico_speed_directa=pico, pico_speed_J=float(out["speed_J"].max()),
               longitud_rigida=bool(max(l1["cv"], l2["cv"]) <= cv_warn),
               nota=("" if max(l1["cv"], l2["cv"]) <= cv_warn else
                     "CV de longitud alto: tracking inestable o movimiento fuera de plano (perspectiva)"))
    return out, met
