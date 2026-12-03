# Análisis cinemático 2D del saque kick (`saque`)

Pipeline en Python que mide en la cancha, con dos cámaras de celular a 120 fps, los ángulos
articulares y la coordinación segmentaria del saque kick de una tenista de Borregos Athletics.
Usa **MediaPipe Pose**, refinado con **estampas de color** en las articulaciones. Compara los
resultados con la literatura (Jacquier-Bret y Gorce, 2024) y con una digitalización manual en
**Kinovea**.

Reto de Biomecánica · Grupo 502 · Tecnológico de Monterrey · diciembre de 2026.
Integrantes: Isabella Céspedes Bobadilla, Andrés Guzmán Pérez, Galia Hernández Torres y
Santiago Jáuregui Martínez.

![Ejemplo sobre el video: ángulos de rodilla, cadera y codo en el saque 3](docs/img/ejemplo_saque.png)

## Contenido

- [Problema y objetivo](#problema-y-objetivo)
- [Resultados principales](#resultados-principales)
- [Cómo funciona](#cómo-funciona)
- [Instalación y uso](#instalación-y-uso)
- [Estructura del repositorio](#estructura-del-repositorio)
- [Salidas](#salidas)
- [Limitaciones](#limitaciones)
- [Documentación](#documentación)

## Problema y objetivo

El saque causa cerca del doble de lesiones que la derecha o el revés, y se repite 100–150 veces por
partido. Si las piernas no aportan energía (poca flexión de rodilla o una secuencia rota), el hombro y
el codo compensan. En el entrenamiento habitual esto se evalúa a ojo; los laboratorios 3D son caros y
no están en la cancha.

- **Objetivo:** analizar los ángulos articulares y la coordinación segmentaria del saque kick para
  identificar patrones de riesgo de lesión, comparándolos con la literatura.
- **Hipótesis:** la tenista presenta una secuencia próximo-distal (rodilla → cadera → codo → muñeca)
  entre la posición de trofeo y el impacto en todos sus saques.
- **Criterios de éxito:**
  1. Secuencia próximo-distal en los 5 saques (τ de Kendall ≥ 0.8, sin inversiones): **se cumple**.
  2. Rodilla en trofeo y codo en impacto dentro de ±1 DE de la literatura.
  3. Error < 15 % en la rapidez de la muñeca predicha por v = J(θ)·ω.
  4. Concordancia con Kinovea: error ≤ 15 % (RMSE / pico).

## Resultados principales

Una jugadora, 5 saques: todo lo que compara saques es **exploratorio**.

| Resultado | Valor | Lectura |
|---|---|---|
| Flexión máxima de rodilla (trofeo) | **75.3 ± 1.2°** | Literatura 64.5 ± 9.7° → +1.1 DE: flexiona más que la media, de forma muy repetible |
| Flexión de codo en el impacto | **17.2 ± 6.4°** (n = 4) | Literatura 30.1 ± 15.9° → −0.8 DE, dentro del rango |
| Extensión de rodilla en el empuje | 74 ± 3° | Las piernas se extienden casi por completo antes de despegar |
| Secuencia próximo-distal | **0 inversiones en 5 de 5 saques** | Kinovea confirma el orden en el saque 1 |
| Desfase rodilla → muñeca | **100 ± 10 ms** | Muy repetible (≈ 1 fotograma de DE) |
| τ de Kendall | 0.82†, 0.82, 0.91, 0.82†, 0.91 | ≥ 0.8 en 5 de 5; < 1 solo por picos simultáneos (≤ 9 ms) |
| Error de v = J(θ)·ω | **11.4 ± 4.4 %** | Cumple la meta (≤ 15 %) |
| Concordancia con Kinovea | Ángulos 4/5 · ω 2/5 · v lineal 4/7 | Buena en ángulos y en la pierna; débil en derivadas del brazo |

† Con 3 eslabones: el pico del codo cae en un tramo sin datos (el brazo apunta a la cámara).

**Conclusión:** la tenista transfiere la energía de abajo hacia arriba en todos sus saques y sus
ángulos clave están dentro de ≈ 1 DE de la literatura, así que no aparece el patrón de riesgo de
«poca flexión de rodilla». El análisis 2D es confiable para ángulos y para la cinemática de la
pierna; las derivadas del brazo cerca del impacto son la parte más débil por el escorzo.

### Comparación con la literatura

![Rodilla y codo frente a Jacquier-Bret y Gorce (2024)](docs/img/comparacion_literatura.png)

![Flexión de rodilla y codo a lo largo del gesto](docs/img/flexion_rodilla_codo.png)

### Ángulos por evento

Convención anatómica: 0° = posición neutra, + flexión. Los puntos huecos son de confianza baja
(algún marcador sin estampa): en el aire se pierden las estampas de la pierna y la rodilla en el
impacto no se puede medir.

![Ángulos por evento, vista posterior](docs/img/posturas_posterior.png)

### Secuencia próximo-distal

Rodilla y cadera alcanzan su pico ≈ 195 ms antes del impacto y la muñeca ≈ 100 ms después de ellas.
Lo que varía entre saques es el codo, que llega 12–51 ms después de las piernas.

![τ de Kendall y desfase rodilla → muñeca por saque](docs/img/secuencia_resumen.png)

![Retraso del codo respecto a las piernas, con la referencia de Kinovea](docs/img/secuencia_codo.png)

### Validación del modelo

![Error de v = J(θ)·ω frente a la meta](docs/img/jacobiano_error.png)

![Concordancia con Kinovea, vista posterior](docs/img/validacion_kinovea_posterior.png)

## Cómo funciona

```
video ──► [pose] MediaPipe + estampas (caché parquet)
            │
            ▼
      [kinematics] fusión estampa/landmark → calibración (m) → control de calidad
                   → filtro Butterworth → θ, ω, α, v
            │
            ▼
      [serves] candidatos (altura de muñeca) → impacto (fin de la caída de la pelota)
               → ventanas por saque → sincronización de la otra vista (altura de cadera)
            │
            ▼
      [analysis] por saque: eventos, fases, secuencia, Jacobiano, CoM, dinámica inversa
                 entre saques: fatiga y variabilidad; validación con Kinovea
            │
            ▼
      [report] figuras, reports/report.md, reports/resultados.json, videos con esqueleto
```

**Vistas** (nombre = posición de la cámara): la **posterior** está detrás de la línea de fondo y ve
el plano sagital de la jugadora (vista principal); la **lateral** está al costado y ve el plano
frontal.

1. **Video y pose.** ffmpeg decodifica el video respetando la rotación del celular y el tiempo real de
   cada fotograma (los celulares pierden fotogramas). MediaPipe *heavy* detecta 19 puntos del cuerpo.
2. **Estampas.** Alrededor de cada punto se busca la estampa amarilla (HSV, área y circularidad). Si
   no se ve, se usa el punto de MediaPipe más el desfase mediano estampa–punto. La fuente de cada
   marcador se guarda para asignar la **confianza** de cada ángulo.
3. **Calibración.** La vara de 1 m da la escala, corregida por profundidad con la altura de la cámara
   (1.30 m). Control: estatura aparente 1.58–1.59 m frente a 1.64 m reales.
4. **Control de calidad y filtrado.** Se eliminan saltos, rapideces imposibles y cambios bruscos de
   longitud de segmento. Butterworth pasa-bajas de 2.º orden sin desfase, con corte por marcador
   según los residuos de Winter (5–9.7 Hz). Derivadas por diferencias centrales.
5. **Variables.** Ángulos de segmento (para el Jacobiano), ángulos interiores y **ángulos
   anatómicos** (0 = neutro, signo referido a la persona); ω, α y velocidades lineales.
6. **Saques y eventos.** Detección de los 5 saques, impacto con la pelota, sincronización entre
   vistas, eventos (inicio, inicio de flexión, trofeo, impacto, fin) y fases.
7. **Secuencia próximo-distal.** Picos de extensión de rodilla y de rapidez de cadera, codo y muñeca
   en los 500 ms previos al impacto; τ-b de Kendall. Un pico pegado a un hueco de datos se marca
   como **no medible** en vez de tomar el borde del hueco.
8. **Modelo v = J(θ)·ω.** Brazo planar de dos eslabones; se compara la rapidez predicha de la muñeca
   con la medida, sin los fotogramas con escorzo.
9. **Cuerpo completo (exploratorio).** Centro de masa (Winter), fuerza del suelo estimada
   F = m(a_CoM + g), palancas y dinámica inversa Newton–Euler.
10. **Validación con Kinovea.** El saque 1 digitalizado a mano en las dos vistas, alineado con un
    desfase común por vista; error = RMSE / pico.

![Detección automática de los 5 saques](docs/img/deteccion_saques.png)

## Instalación y uso

Requisitos: Python ≥ 3.10 y `ffmpeg`/`ffprobe` en el PATH.

```bash
uv sync --extra dev               # o: python -m venv .venv && pip install -e ".[dev]"
uv run saque run                  # pipeline completo (MediaPipe ~5 min por video; queda en caché)
uv run saque run --stages kinematics serves analysis report   # sin repetir MediaPipe
uv run saque calibrate posterior  # fotograma con rejilla para medir la vara de 1 m
uv run saque overlay posterior --serve 3 --slow 4             # video con esqueleto
uv run pytest                     # 71 pruebas con datos sintéticos (sin video)
```

Los videos van en `data/raw/video/posterior.mp4` y `data/raw/video/lateral.mp4`, y las exportaciones
de Kinovea en `data/raw/kinovea/`. Los videos no se suben a git (pesan > 100 MB). El modelo de
MediaPipe se descarga solo a `models/`.

Todos los parámetros (sujeto, cámaras, calibración, umbrales, filtro, Kinovea, referencias) están
en [`config/pipeline.yaml`](config/pipeline.yaml): cambiar un umbral es editar el archivo y volver a
correr.

> **MediaPipe:** se fija `mediapipe>=0.10.30,<1.0`; las versiones 1.x se cierran al cargar el modelo.

## Estructura del repositorio

```
config/pipeline.yaml        toda la configuración
data/raw/video/             videos originales (no versionados)
data/raw/kinovea/           exportaciones de Kinovea (saque 1, vistas posterior y lateral)
data/interim/pose/          pose por fotograma (caché, no versionada)
data/processed/<vista>/     cinemática y series por saque (.parquet, no versionadas)
reports/                    salidas regenerables (no versionadas)
src/saque/
  video/        lectura con ffmpeg, MediaPipe, estampas, impacto con la pelota
  processing/   fusión y calibración de marcadores, QC, filtrado, cinemática y ángulos anatómicos
  analysis/     saques, eventos, cuerpo (CoM/GRF/palancas), Jacobiano, dinámica inversa,
                estadística, fatiga y validación con Kinovea
  reporting/    figuras, reporte Markdown, exportación JSON y videos
  pipeline.py   etapas: pose → kinematics → serves → analysis → report
  cli.py        comando `saque`
tests/          pruebas unitarias y de punta a punta con datos sintéticos
docs/           contexto, metodología, modelo mecánico, resultados interpretados e imágenes
```

## Salidas

Todo lo de `reports/` se regenera con `uv run saque run`.

| Archivo | Contenido |
|---|---|
| `reports/resultados.json` | Punto de entrada para un frontend: metadatos, métricas por saque, resumen (media ± DE), literatura, criterio de éxito, advertencias e índice de tablas, figuras y series |
| `reports/report.md` | Reporte automático con todas las tablas y figuras |
| `reports/tables/<tema>/*.csv` | Calidad, saques, cinemática, secuencia, Jacobiano, cinética y fatiga |
| `reports/figures/<tema>/*.png` | Las figuras de los mismos temas |
| `reports/videos/` | Videos con el esqueleto superpuesto (completos y por saque, cámara lenta ×4) |
| `data/processed/<vista>/*.parquet` | Series temporales completas (θ, ω, α, velocidades, CoM) |

Claves principales de `resultados.json`: `sujeto`, `vistas`, `resumen` (por métrica: `media`, `de`,
`n`, `unidad`, `descripcion`), `saques[]` (por saque: `t_impacto_s`, `fases_ms`, `metricas`),
`literatura`, `criterio_exito`, `advertencias`, `tablas`, `figuras` y `series`. Los valores faltantes
se exportan como `null`.

## Limitaciones

- **2D:** cada vista es una proyección. Las rotaciones fuera del plano (rotación interna del hombro,
  pronación) no se miden, y cerca del impacto el brazo apunta a la cámara (escorzo), lo que invalida
  sus derivadas en esos fotogramas.
- **Marcadores perdidos:** el pico del codo no se pudo medir en los saques 1 y 4, y la rodilla no se
  puede medir en el impacto (sin estampas en el aire).
- **Cinética estimada:** sin plataforma de fuerza ni raqueta en el modelo; momentos y potencias son
  exploratorios.
- **Validación parcial:** Kinovea solo digitalizó el saque 1.
- **Muestra:** una jugadora y 5 saques, sin medida de la velocidad de la pelota.

Mejoras propuestas: captura 3D con dos cámaras calibradas, ≥ 240 fps o radar para la pelota, más
estampas en el brazo, plataforma de fuerza e IMU, series de 20–30 saques y 12–20 jugadores.

## Documentación

- [`docs/contexto.md`](docs/contexto.md): problema, objetivos, hipótesis, diseño y alcance.
- [`docs/metodologia.md`](docs/metodologia.md): cada etapa del pipeline, decisiones y limitaciones.
- [`docs/modelo_mecanico.md`](docs/modelo_mecanico.md): segmentos rígidos y dinámica inversa.
- [`docs/resultados.md`](docs/resultados.md): resultados interpretados de la última corrida.

## Referencias

- Jacquier-Bret, J., & Gorce, P. (2024). Kinematics characteristics of key point of interest during
  tennis serve among tennis players: a systematic review and meta-analysis. *Frontiers in Sports and
  Active Living, 6*, 1432030. https://doi.org/10.3389/fspor.2024.1432030
- Elliott, B., Fleisig, G., Nicholls, R., & Escamilla, R. (2003). Technique effects on upper limb
  loading in the tennis serve. *Journal of Science and Medicine in Sport, 6*(1), 76–87.
- Martin, C., Touzard, P., & Fourel, L. (2024). The use of biomechanical analysis to help reduce
  serve-related injuries. *Aspetar Sports Medicine Journal, 13*.
- Reid, M., Elliott, B., & Alderson, J. (2007). Shoulder joint loading in the high performance flat
  and kick tennis serves. *British Journal of Sports Medicine, 41*(12), 884–889.
- Winter, D. A. (2009). *Biomechanics and Motor Control of Human Movement* (4.ª ed.). Wiley.
