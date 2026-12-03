"""Parámetros del pipeline web. Son propios de este pipeline: no dependen de config/pipeline.yaml."""

POSE = {
    "model": "full",                 # heavy es más preciso pero ~3 veces más lento
    "min_detection_confidence": 0.5,
    "min_tracking_confidence": 0.5,
    "min_visibility": 0.5,
}

LIMITES = {
    "max_duracion_s": 120.0,         # videos más largos se rechazan (costo de cómputo)
    "min_fps": 25.0,                 # por debajo no se puede fechar nada
    "fps_recomendado": 100.0,        # por debajo se avisa: picos y fases pierden precisión
    "min_frac_detectado": 0.6,       # fracción de fotogramas con persona detectada
    "max_relacion_caderas": 0.45,    # ancho de caderas / tronco: por encima, la cámara no está de perfil
}

QC = {
    "max_marker_speed_m_s": 15.0,
    "jump_z": 8.0,
    "jump_min_rel": 0.02,
    "max_gap_s": 0.05,
    "max_omega_rad_s": 60.0,
}

FILTRO = {"order": 2, "cutoff_range_hz": (4.0, 12.0), "fallback_cutoff_hz": 8.0}

SAQUES = {
    "min_separacion_s": 3.0,
    "pre_impacto_s": 3.0,
    "post_impacto_s": 0.8,
    "min_prominencia_estaturas": 0.25,   # la muñeca sube al menos 1/4 de la estatura en un saque
    "impacto_tras_altura_s": 0.04,       # impacto = altura máx. de la muñeca + 40 ms (protocolo: 30–50 ms)
}

SECUENCIA = {
    "pre_impacto_s": 0.5,
    "tie_ms": 9.0,
    "prominence_frac": 0.15,
    "min_valid_frac": 0.5,
}

# Jacquier-Bret y Gorce (2024): media, DE.
REFERENCIAS = {
    "fuente": "Jacquier-Bret y Gorce (2024)",
    "flexion_max_rodilla_deg": (64.5, 9.7),
    "flexion_codo_impacto_deg": (30.1, 15.9),
}

# Curvas que se devuelven para graficar en la página (s respecto al impacto).
CURVAS = {"desde_s": -1.5, "hasta_s": 0.1}   # después, en el aire, MediaPipe deforma las piernas
