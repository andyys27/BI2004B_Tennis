"""Anonimización de la cara en fotogramas y videos (protocolo de privacidad y comité de ética).

La cabeza se ubica con el landmark de la nariz; si no se ve (la jugadora de espaldas o de perfil
extremo), se estima arriba del punto medio de los hombros. La zona se pixela con bloques grandes y
además se desenfoca, de modo que no se puede reconstruir.
"""
from __future__ import annotations

import cv2
import numpy as np
import pandas as pd


def _f(row, k) -> float:
    v = row.get(k, np.nan)
    try:
        return float(v)
    except (TypeError, ValueError):
        return float("nan")


def head_circle(row) -> tuple[float, float, float] | None:
    """(x, y, radio) en px de la cabeza a partir de una fila de markers_px, o None."""
    sh = [(_f(row, f"x_hombro_{s}"), _f(row, f"y_hombro_{s}")) for s in ("izq", "der")]
    sh = [p for p in sh if np.isfinite(p).all()]
    hip = [(_f(row, f"x_cadera_{s}"), _f(row, f"y_cadera_{s}")) for s in ("izq", "der")]
    hip = [p for p in hip if np.isfinite(p).all()]
    trunk = None
    if sh and hip:
        trunk = float(np.hypot(*(np.mean(sh, axis=0) - np.mean(hip, axis=0))))
    width = float(np.hypot(*np.subtract(*sh))) if len(sh) == 2 else None
    scale = max([v for v in (trunk and 0.42 * trunk, width and 0.75 * width) if v] or [0])
    nx, ny = _f(row, "x_nariz"), _f(row, "y_nariz")
    if np.isfinite(nx) and np.isfinite(ny):
        return nx, ny, max(scale, 45.0) if scale else 70.0
    if sh and trunk:
        cx, cy = np.mean(sh, axis=0)
        return float(cx), float(cy - 0.45 * trunk), max(scale, 45.0)
    return None


def blur_circle(img: np.ndarray, cx: float, cy: float, r: float) -> np.ndarray:
    """Pixela y desenfoca un cuadrado de lado 2.6·r centrado en (cx, cy). Modifica `img`."""
    h, w = img.shape[:2]
    r = 1.3 * r
    x0, x1 = int(max(cx - r, 0)), int(min(cx + r, w))
    y0, y1 = int(max(cy - r, 0)), int(min(cy + r, h))
    if x1 - x0 < 2 or y1 - y0 < 2:
        return img
    roi = img[y0:y1, x0:x1]
    small = cv2.resize(roi, (max(1, (x1 - x0) // 14), max(1, (y1 - y0) // 14)), interpolation=cv2.INTER_AREA)
    roi = cv2.resize(small, (x1 - x0, y1 - y0), interpolation=cv2.INTER_NEAREST)
    img[y0:y1, x0:x1] = cv2.GaussianBlur(roi, (0, 0), max(3.0, r / 6))
    return img


def anonymize(img: np.ndarray, row) -> np.ndarray:
    """Copia del fotograma con la cara oculta (si se puede ubicar la cabeza)."""
    out = img.copy()
    c = head_circle(row)
    if c is not None:
        blur_circle(out, *c)
    return out


def head_track(markers_px: pd.DataFrame) -> pd.DataFrame:
    """Círculo de la cabeza por fotograma, con huecos rellenados (interpolación y extremos)
    para que ningún fotograma de un video quede sin anonimizar."""
    rows = [head_circle(r) for _, r in markers_px.iterrows()]
    df = pd.DataFrame([c if c else (np.nan, np.nan, np.nan) for c in rows], columns=["cx", "cy", "r"])
    df.index = markers_px["frame"].to_numpy()
    df = df[~pd.isna(df.index)]
    df.index = df.index.astype(int)
    df = df[~df.index.duplicated()].sort_index()
    return df.interpolate(limit_direction="both")
