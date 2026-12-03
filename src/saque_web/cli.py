"""Comando `saque-web` (pipeline paralelo de la página web)."""
from __future__ import annotations

import argparse
import json
import sys

from .analyze import VideoNoValido, analizar


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="saque-web", description="Análisis de un video de saque (una cámara, sin marcadores)")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analizar", help="analiza un video y escribe resultados.json")
    a.add_argument("video")
    a.add_argument("--estatura", type=float, required=True, help="estatura en m")
    a.add_argument("--masa", type=float, required=True, help="masa en kg")
    a.add_argument("--mano", default="der", choices=["der", "izq"], help="mano de golpeo")
    a.add_argument("--salida", default="resultados_web", help="carpeta de salida")
    a.add_argument("--video-control", action="store_true", help="video con esqueleto y cara pixelada")
    args = p.parse_args(argv)
    try:
        res = analizar(args.video, args.estatura, args.masa, args.mano, args.salida,
                       video_control=args.video_control)
    except VideoNoValido as e:
        print(f"Video no válido: {e}", file=sys.stderr)
        return 2
    print(json.dumps({k: res[k] for k in ("n_saques", "resumen", "avisos")}, ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
