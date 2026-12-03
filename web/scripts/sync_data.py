"""Copia los resultados del pipeline del protocolo (reports/) a web/public/data/.

Uso (desde la raíz del repo, después de `uv run saque run`):
    python web/scripts/sync_data.py

Genera:
  public/data/resultados.json   copia de reports/resultados.json
  public/data/secuencia.json    picos por saque (peaks.csv), resumen (sequence.csv) y Kinovea
  public/data/posturas.json     ángulos anatómicos por evento, vista posterior
  public/data/figures/...       las figuras listadas en resultados.json
  public/data/videos/...        videos por saque con esqueleto (vista posterior), si existen
Solo usa la biblioteca estándar.
"""
from __future__ import annotations
import csv, json, shutil, sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REPORTS = ROOT / "reports"
OUT = ROOT / "web" / "public" / "data"


def num(x):
    if x in ("", None):
        return None
    if x in ("True", "False"):
        return x == "True"
    try:
        return float(x)
    except ValueError:
        return x


def read_csv(path: Path) -> list[dict]:
    with open(path, newline="", encoding="utf-8") as f:
        return [{k: num(v) for k, v in row.items()} for row in csv.DictReader(f)]


def main() -> int:
    src = REPORTS / "resultados.json"
    if not src.exists():
        print(f"No existe {src}: corre primero `uv run saque run`.", file=sys.stderr)
        return 1
    keep = {"hero.jpg"}   # la genera scripts/hero_image.py (necesita el entorno del pipeline)
    if OUT.exists():
        for p in OUT.iterdir():
            if p.name not in keep:
                shutil.rmtree(p) if p.is_dir() else p.unlink()
    OUT.mkdir(parents=True, exist_ok=True)
    res = json.loads(src.read_text(encoding="utf-8"))
    (OUT / "resultados.json").write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")

    tab = REPORTS / "tables"
    seq = {
        "picos": read_csv(tab / "secuencia" / "peaks.csv"),
        "resumen": read_csv(tab / "secuencia" / "sequence.csv"),
        "kinovea": read_csv(tab / "secuencia" / "secuencia_kinovea.csv")
        if (tab / "secuencia" / "secuencia_kinovea.csv").exists() else [],
    }
    (OUT / "secuencia.json").write_text(json.dumps(seq, ensure_ascii=False), encoding="utf-8")

    post = [r for r in read_csv(tab / "cinematica" / "posturas.csv")
            if r["vista"] == "posterior" and str(r["variable"]).startswith("theta_anat_")]
    (OUT / "posturas.json").write_text(json.dumps(post, ensure_ascii=False), encoding="utf-8")

    n = 0
    for rels in res.get("figuras", {}).values():
        for rel in rels:
            p = REPORTS / rel
            if p.exists():
                dst = OUT / rel
                dst.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(p, dst)
                n += 1
    vids = sorted((REPORTS / "videos").glob("overlay_posterior_saque*.mp4"))
    if vids:
        (OUT / "videos").mkdir()
        for v in vids:
            shutil.copy2(v, OUT / "videos" / v.name)
    print(f"Listo: {n} figuras, {len(vids)} videos -> {OUT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
