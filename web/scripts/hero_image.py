"""Imagen de portada: fotograma de la posición de trofeo (vista posterior) con la cara pixelada.

Uso (desde la raíz del repo, con el entorno del proyecto):
    .venv/bin/python web/scripts/hero_image.py [saque]
Escribe web/public/data/hero.jpg.
"""
from __future__ import annotations
import sys
from pathlib import Path

import cv2
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
from saque.config import load_config  # noqa: E402
from saque.video.privacy import anonymize  # noqa: E402
from saque.video.reader import frame_times, probe, read_frame  # noqa: E402


def main(serve: int = 3) -> None:
    cfg = load_config(ROOT / "config" / "pipeline.yaml")
    video = ROOT / cfg["paths"]["raw_video"] / cfg["views"]["posterior"]["video"]
    ev = pd.read_csv(ROOT / "reports" / "tables" / "saques" / "events.csv")
    t = ev[(ev["vista"] == "posterior") & (ev["saque"] == serve) & (ev["evento"] == "max_flex_rodilla")]["t"].iloc[0]
    px = pd.read_parquet(ROOT / "data" / "processed" / "posterior" / "markers_px.parquet")
    row = px.iloc[int(np.argmin(np.abs(px["time_s"] - t)))]
    info = probe(video)
    img = anonymize(read_frame(info, int(row["frame"]), frame_times(info)), row)
    h, w = img.shape[:2]
    y0 = int(h * 0.12)
    img = img[y0:y0 + int(w * 1.25)]
    out = ROOT / "web" / "public" / "data" / "hero.jpg"
    out.parent.mkdir(parents=True, exist_ok=True)
    cv2.imwrite(str(out), cv2.cvtColor(cv2.resize(img, (720, int(720 * img.shape[0] / w))), cv2.COLOR_RGB2BGR),
                [cv2.IMWRITE_JPEG_QUALITY, 85])
    print(f"Listo: {out.relative_to(ROOT)}")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 3)
