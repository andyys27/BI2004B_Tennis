# Análisis cinemático 2D del saque kick (`saque`)

Pipeline en Python que analiza los videos completos de una tenista (dos cámaras, 120 fps) con
**MediaPipe Pose** refinado con **estampitas** en las articulaciones. Detecta los 5 saques y calcula
θ/ω/α articulares, fases, secuencia próximo-distal, velocidad de la muñeca con el Jacobiano,
dinámica inversa exploratoria e indicadores de posible fatiga.

## Uso

```bash
uv sync --extra dev               # o: python -m venv .venv && pip install -e ".[dev]"
                                  # requiere ffmpeg/ffprobe en el PATH
uv run saque run                  # pipeline completo (MediaPipe ~5 min por video; queda en caché)
uv run saque run --stages kinematics serves analysis report   # sin repetir MediaPipe
uv run saque calibrate posterior  # fotograma con rejilla para medir la vara de 1 m
uv run saque overlay posterior --serve 3 --slow 4             # video con esqueleto
uv run pytest                     # 61 pruebas con datos sintéticos (sin video)
```

Los videos van en `data/raw/video/posterior.mp4` y `data/raw/video/lateral.mp4` (no se suben a git:
pesan >100 MB). El modelo de MediaPipe se descarga solo a `models/`.

**Vistas** (nombre = posición de la cámara): **posterior** está detrás de la línea de fondo y ve el
plano sagital de la jugadora (vista principal); **lateral** está al costado y ve el plano frontal.

## Estructura

```
config/pipeline.yaml        toda la configuración (sujeto, vistas, calibración, QC, fatiga, ...)
data/raw/video/             videos originales (solo lectura, no versionados)
data/raw/kinovea/           exportaciones de Kinovea de la primera versión (histórico, no se usan)
data/interim/pose/          pose por fotograma (caché, no versionada)
data/processed/<vista>/     marcadores, cinemática y series por saque (.parquet, no versionadas)
reports/                    resultados versionados (los usa el frontend)
  resultados.json           resumen para el frontend
  report.md                 reporte automático con todas las tablas y figuras
  tables/<tema>/*.csv       calidad, saques, cinematica, secuencia, jacobiano, cinetica, fatiga
  figures/<tema>/*.png      mismos temas que tables/
src/saque/
  video/        lectura con ffmpeg, MediaPipe, estampitas, impacto con la pelota
  processing/   fusión y calibración de marcadores, QC, filtrado, cinemática
  analysis/     saques, eventos, cuerpo (CoM/GRF/palancas), Jacobiano, dinámica inversa, stats, fatiga
  reporting/    figuras, reporte Markdown y exportación JSON
  pipeline.py   etapas: pose → kinematics → serves → analysis → report
  cli.py        comando `saque`
tests/          pruebas unitarias y de punta a punta con datos sintéticos
docs/           contexto, metodología, modelo mecánico y resultados interpretados
```

## Salidas para el frontend

El punto de entrada es **`reports/resultados.json`**:

| Clave | Contenido |
|---|---|
| `sujeto`, `vista_sagital`, `vistas` | metadatos: estatura, masa, lado; cada vista con video, plano, fps y escala |
| `resumen` | por métrica: `media`, `de`, `n`, `unidad`, `descripcion` |
| `saques[]` | por saque: `t_impacto_s`, `fases_ms`, `metricas` (mismas claves que `resumen`) |
| `literatura` | comparación con la referencia (`fuente`, y por métrica: jugadora, referencia, diferencia en ° y en DE) |
| `criterio_exito` | error de cada medición automática frente a Kinovea (RMSE/pico, sin escorzo) contra la meta del proyecto, más el error interno de J(θ)ω |
| `advertencias` | avisos de la corrida (calibración, detección, sincronización) |
| `tablas`, `figuras` | `{tema: [rutas relativas a reports/]}` |
| `series` | rutas de los parquet con las series temporales completas por vista |

Métricas: flexión máxima de rodilla y flexión de codo en el impacto (ángulos anatómicos, 0° =
extendido), extensión de rodilla en el empuje, extensión de cadera e inclinación del tronco en el
impacto, rapidez pico de la muñeca, ω de extensión de rodilla, desfase rodilla → muñeca y τ
próximo-distal, error del Jacobiano, elevación del CoM y pico de GRF estimada. Los valores faltantes se exportan como `null`.

## Documentación

- [`docs/contexto.md`](docs/contexto.md): problema, objetivos, hipótesis, diseño y alcance.
- [`docs/metodologia.md`](docs/metodologia.md): cada etapa del pipeline, decisiones y limitaciones.
- [`docs/modelo_mecanico.md`](docs/modelo_mecanico.md): segmentos rígidos y dinámica inversa.
- [`docs/resultados.md`](docs/resultados.md): resultados interpretados de la última corrida.
- [`reports/report.md`](reports/report.md): reporte automático con todas las tablas y figuras.

> **MediaPipe:** se fija `mediapipe>=0.10.30,<1.0`; las versiones 1.x se cierran al cargar el modelo.
