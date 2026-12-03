"""Secuencia con huecos, orden observado, picos articulares, correlaciones y resumen de QC."""
import numpy as np
import pandas as pd
import pytest

from saque.analysis import events, stats


def test_peak_times_ignora_nan():
    t = np.linspace(0, 1, 101)
    y = np.sin(np.pi * t)            # pico en t = 0.5
    y[:10] = np.nan                  # antes: argmax devolvía el primer NaN
    pk = events.peak_times({"a": (t, y)}, (0, 1))
    assert pk["a"]["t"] == pytest.approx(0.5)
    assert np.isfinite(pk["a"]["amp"])
    assert pk["a"]["frac_valida"] == pytest.approx(0.9, abs=0.01)


def test_peak_times_omite_series_con_pocos_datos():
    t = np.linspace(0, 1, 11)
    y = np.full(11, np.nan)
    y[5] = 1.0
    assert "a" not in events.peak_times({"a": (t, y)}, (0, 1), min_valid_frac=0.5)


def test_orden_observado_no_es_el_esperado():
    peaks = {"a": {"t": 0.3}, "b": {"t": 0.1}, "c": {"t": 0.2}}
    sm = events.sequence_metrics(peaks, ["a", "b", "c"])
    assert sm["observed"] == "b > c > a"
    assert sm["n_invertidos"] == 1
    assert sm["lags_ms"] == pytest.approx([-200, 100])


def test_orden_con_empates_y_cadena_incompleta():
    peaks = {"a": {"t": 0.1}, "b": {"t": 0.1}}
    sm = events.sequence_metrics(peaks, ["a", "b", "c"])
    assert sm["observed"] == "a = b"
    assert "cadena incompleta" in sm["nota"] and "simultáneo" in sm["nota"]


def test_joint_peaks():
    t = np.linspace(0, 1, 101)
    kin = pd.DataFrame({"time_s": t, "omega_interior_codo": -5 * np.sin(np.pi * t),
                        "alpha_interior_codo": np.cos(np.pi * t)})
    jp = stats.joint_peaks(kin, ["codo", "rodilla"], 0, 1, t_ref=1.0)
    w = jp[jp["magnitud"] == "omega"].iloc[0]
    assert w["pico_abs"] == pytest.approx(5)
    assert w["t_rel_impacto_ms"] == pytest.approx(-500)
    assert set(jp["articulacion"]) == {"codo"}


def test_spearman_matrix():
    wide = pd.DataFrame({"a": [1, 2, 3, 4, 5], "b": [2, 4, 6, 8, 10], "c": [5, 4, 3, 2, 1],
                         "k": [1, 1, 1, 1, 1]})
    m = stats.spearman_matrix(wide).set_index(["var_a", "var_b"])
    assert m.loc[("a", "b"), "rho"] == pytest.approx(1)
    assert m.loc[("a", "c"), "rho"] == pytest.approx(-1)
    assert "k" not in set(m.reset_index()["var_a"]) | set(m.reset_index()["var_b"])


def test_qc_summary():
    log = pd.DataFrame({"archivo": ["lateral"] * 5,
                        "indice": [np.nan, np.nan, 10, 11, np.nan],
                        "tipo": ["longitud_segmento", "longitud_segmento", "salto_tracking",
                                 "salto_tracking", "huecos"],
                        "accion": ["tronco: 10 fotogramas a NaN", "brazo: 5 fotogramas a NaN",
                                   "marcador_codo_a_NaN", "marcador_codo_a_NaN",
                                   "x_codo: 4 interpoladas, 22 sin resolver"]})
    q = stats.qc_summary(log).set_index("tipo")["muestras"]
    assert q["longitud_segmento"] == 15
    assert q["salto_tracking"] == 2
    assert "huecos" not in q


def test_inicio_es_fin_de_la_quietud_no_el_borde():
    """Rutina previa (muñeca a 0.6 m/s) -> quietud -> lanzamiento/carga -> impacto."""
    fs = 120.0
    t = np.arange(0, 3.0, 1 / fs)
    v = np.where(t < 0.4, 0.6, 0.05)                         # rutina previa y luego quietud
    v = v + np.clip((t - 0.6) * 2, 0, None) * (t < 2.0)       # el gesto empieza en t = 0.6
    v = v + 8 * np.exp(-0.5 * ((t - 2.5) / 0.08) ** 2)        # impacto en 2.5
    knee = 2.8 - 1.0 * np.exp(-0.5 * ((t - 1.8) / 0.25) ** 2)  # flexión de rodilla después
    ev = events.detect_events({"wrist_speed": (t, v), "knee_angle": (t, knee)})
    # Fin de la quietud = cruce del umbral (5 % del pico) en la rampa que empieza en 0.6 s,
    # no el borde de la ventana (t = 0) ni la rutina previa.
    t_cross = t[np.argmax((t > 0.4) & (v > 0.05 * v.max()))]
    assert ev["inicio"]["t"] == pytest.approx(t_cross, abs=2 / fs)
    assert 0.6 < ev["inicio"]["t"] < 1.0
    assert ev["inicio"]["metodo"].startswith("fin_quietud")


def test_pico_local_ignora_borde_de_ventana():
    t = np.linspace(0, 1, 101)
    y = np.sin(np.pi * t / 0.5) * (t < 0.5) + 3 * np.clip(t - 0.8, 0, None) * 10   # sube al final
    pk = events.peak_times({"a": (t, y)}, (0, 1), use_abs=False, local=True)
    assert pk["a"]["t"] == pytest.approx(0.25, abs=0.01) and pk["a"]["metodo"] == "max_local"


def test_empate_de_un_fotograma_no_penaliza_tau():
    peaks = {"a": {"t": 0.100}, "b": {"t": 0.095}, "c": {"t": 0.200}}   # a y b a 5 ms
    sm = events.sequence_metrics(peaks, ["a", "b", "c"], tie_ms=9)
    assert sm["n_invertidos"] == 0 and sm["tau"] > 0.8
    assert sm["desfase_total_ms"] == pytest.approx(100)


def test_empates_no_se_encadenan_en_tau():
    # cadera 8 ms antes que rodilla, codo 8 ms después de rodilla: cadera y codo a 16 ms no empatan
    peaks = {"rodilla": {"t": -0.1834}, "cadera": {"t": -0.1917}, "codo": {"t": -0.1751},
             "muneca": {"t": -0.0919}}
    sm = events.sequence_metrics(peaks, ["rodilla", "cadera", "codo", "muneca"], tie_ms=9)
    assert sm["tau"] == pytest.approx(4 / np.sqrt(6 * 4))
    assert sm["n_invertidos"] == 0


def test_jacobiano_excluye_escorzo_del_error():
    from saque.analysis.jacobian import jacobian_from_kinematics
    from saque.processing import kinematics
    fs, t = 100, np.arange(0, 1, 0.01)
    th = 2 * np.pi * t
    Lb = np.where((t > 0.4) & (t < 0.5), 0.1, 1.0)            # brazo en escorzo
    df = pd.DataFrame({"time_s": t, "x_h": 0.0, "y_h": 0.0, "x_c": Lb * np.cos(th), "y_c": Lb * np.sin(th)})
    df["x_m"], df["y_m"] = df["x_c"] + np.cos(th), df["y_c"] + np.sin(th)
    kin = kinematics.compute_kinematics(df, fs, segments={"brazo": ["h", "c"], "antebrazo": ["c", "m"]},
                                        linear=["h", "m"])
    kw = dict(shoulder="h", elbow="c", wrist="m", window=(0, 1))
    _, con = jacobian_from_kinematics(kin, df, min_length_frac=0.5, **kw)
    _, sin = jacobian_from_kinematics(kin, df, **kw)
    assert con["frac_escorzo_ventana"] == pytest.approx(0.09, abs=0.02)
    assert con["rmse_rel_pico"] < sin["rmse_rel_pico"]


def test_retraso_del_codo_respecto_a_las_piernas():
    from saque.pipeline import _lag_columns
    peaks = {"rodilla": {"t": 0.80}, "cadera": {"t": 0.81}, "codo": {"t": 0.85}}
    assert _lag_columns(peaks, {"codo": ["rodilla", "cadera"]})["retraso_codo_ms"] == pytest.approx(45)
    assert np.isnan(_lag_columns({"codo": {"t": 1}}, {"codo": ["rodilla"]})["retraso_codo_ms"])


def test_alineacion_con_kinovea_recupera_el_desfase():
    from saque.analysis.validation import align_offset
    t = np.arange(0, 10, 1 / 120)
    y = np.exp(-((t - 6.0) / 0.3) ** 2) + 0.3 * np.sin(t)
    tk = np.arange(0, 2, 1 / 120)                    # clip de Kinovea que empieza en 0
    yk = np.interp(tk + 5.2, t, y)
    r, off = align_offset(t, y, tk, yk, (3, 9))
    assert off == pytest.approx(5.2, abs=0.01) and r > 0.99


def _pierna(face, knee_deg, hip_deg=0.0):
    """Persona de perfil mirando a `face` (+1 = +x): hombro, cadera, rodilla, tobillo y punta."""
    q, k = np.radians(hip_deg), np.radians(knee_deg)
    hip = np.array([0.0, 1.0])
    knee = hip + 0.45 * np.array([face * np.sin(q), -np.cos(q)])               # muslo adelante = flexión
    ank = knee + 0.45 * np.array([face * np.sin(q - k), -np.cos(q - k)])       # pierna atrás = flexión
    pts = dict(h=[0.0, 1.5], c=hip, r=knee, t=ank, p=ank + [face * 0.2, 0.0])
    return pd.DataFrame({f"{a}_{m}": [v[i]] for m, v in pts.items() for i, a in enumerate("xy")})


@pytest.mark.parametrize("face", [1, -1])
def test_angulos_anatomicos_signo_referido_a_la_persona(face):
    from saque.processing.kinematics import anatomical_angle, forward_sign
    for knee, hip in ((60, 20), (-10, -25)):        # flexión y (hiper)extensión
        df = _pierna(face, knee, hip)
        f = forward_sign(df, "t", "p")
        assert f == face
        assert np.degrees(anatomical_angle(df, "flexion", ["c", "r", "t"], f, -1))[0] == pytest.approx(knee)
        assert np.degrees(anatomical_angle(df, "flexion", ["h", "c", "r"], f, 1))[0] == pytest.approx(hip)
    df = _pierna(face, 0)
    assert np.degrees(anatomical_angle(df, "flexion_abs", ["c", "r", "t"], 1))[0] == pytest.approx(0, abs=1e-6)
    assert np.degrees(anatomical_angle(df, "dorsiflexion", ["r", "t", "p"], 1))[0] == pytest.approx(0, abs=1e-6)
    df["x_h"] = face * 0.5 * np.tan(np.radians(10))                       # tronco 10° hacia adelante
    assert np.degrees(anatomical_angle(df, "inclination", ["c", "h"], face))[0] == pytest.approx(10)


def test_empuje_de_rodilla_hasta_perder_la_estampa():
    from saque.pipeline import _knee_push
    t = np.arange(0, 0.5, 0.01)
    flex = np.radians(np.clip(80 - 400 * (t - 0.1), 0, 80))       # 80° en t = 0.1, extendida en 0.3
    est = np.where(t > 0.25, 0.0, 1.0)                            # sin estampa desde 0.26
    k = pd.DataFrame(dict(time_s=t, theta_anat_rodilla=flex, estampa_rodilla=est))
    ev = {"max_flex_rodilla": {"t": 0.1}, "impacto": {"t": 0.4}}
    r = _knee_push(k, ev)
    assert r["flexion_rodilla_fin_estampa_deg"] == pytest.approx(20, abs=0.5)
    assert r["extension_rodilla_empuje_deg"] == pytest.approx(60, abs=0.5)
    assert r["t_fin_estampa_rodilla_ms"] == pytest.approx(-150, abs=1)


def test_pico_pegado_a_un_hueco_es_no_medible():
    t = np.arange(0, 1, 0.01)
    y = np.exp(-((t - 0.5) / 0.1) ** 2)
    y[45:60] = np.nan                                  # el pico real (t = 0.5) cae en el hueco
    pk = events.peak_times({"codo": (t, y)}, (0, 1), use_abs=False, local=True)["codo"]
    assert pk["censurado"] and pk["metodo"] == "censurado_hueco"
    assert pk["hueco"] == (pytest.approx(0.45), pytest.approx(0.59))
    z = np.exp(-((t - 0.3) / 0.05) ** 2)
    z[60:70] = np.nan                                  # hueco lejos del pico: no censura
    assert not events.peak_times({"a": (t, z)}, (0, 1), use_abs=False, local=True)["a"]["censurado"]


def test_desfase_comun_impuesto_al_clip():
    from saque.analysis.validation import r_at_offset
    t = np.arange(0, 10, 1 / 120)
    y = np.sin(2 * np.pi * 0.4 * t) + np.exp(-((t - 6.0) / 0.2) ** 2)
    tk = np.arange(0, 2, 1 / 120)
    yk = np.interp(tk + 5.2, t, y)
    assert r_at_offset(t, y, tk, yk, 5.2) == pytest.approx(1.0, abs=1e-6)
    assert r_at_offset(t, y, tk, yk, 5.25) < 0.999


# ------------------------------------------------------------------ pipeline web (paralelo)
def test_web_calibracion_por_estatura():
    from saque_web.analyze import calibracion_por_estatura
    n = 50
    px = pd.DataFrame({"y_nariz": np.full(n, 100.0), "x_nariz": np.full(n, 500.0),
                       "y_punta_der": np.full(n, 1100.0), "x_punta_der": np.full(n, 520.0),
                       "y_talon_der": np.full(n, 1100.0), "x_talon_der": np.full(n, 480.0)})
    cal = calibracion_por_estatura(px, 1.70)
    # nariz -> pie = 1000 px = 0.92 · 1.70 m
    assert cal.m_per_px == pytest.approx(0.92 * 1.70 / 1000)
    assert cal.origin_px[1] == pytest.approx(1100.0)


def test_web_rechaza_persona_pequena():
    from saque_web.analyze import VideoNoValido, calibracion_por_estatura
    px = pd.DataFrame({"y_nariz": [100.0] * 5, "x_nariz": [0.0] * 5,
                       "y_punta_der": [150.0] * 5, "x_punta_der": [0.0] * 5})
    with pytest.raises(VideoNoValido):
        calibracion_por_estatura(px, 1.70)


def test_web_modelo_lado_izquierdo():
    from saque_web.analyze import modelo
    m = modelo("izq")
    assert m["joints"]["codo"] == ["hombro_izq", "codo_izq", "muneca_izq"]
    assert m["sequence"]["muneca"] == "speed_muneca_izq"
