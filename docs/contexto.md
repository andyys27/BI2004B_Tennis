# Contexto del proyecto

## Problema

El saque kick se repite 100–150 veces por partido y depende de la coordinación entre piernas, tronco
y brazo de golpeo. Un patrón técnico ineficiente puede bajar el rendimiento y cargar de más hombro,
codo y rodilla. El entrenamiento habitual lo evalúa a ojo: no cuantifica ángulos articulares ni la
secuencia de la cadena cinética.

Este proyecto construye una **herramienta de medición con video 2D**, de bajo costo y en cancha. No
diagnostica lesiones ni mide el riesgo individual a largo plazo.

## Objetivo general

Caracterizar la cinemática del saque kick de una tenista del equipo representativo (Borregos
Athletics) con video 2D, MediaPipe y marcadores adhesivos, procesado en Python, para describir
ángulos articulares, fases, coordinación segmentaria y su consistencia entre saques.

## Objetivos específicos

1. Obtener θ(t), ω(t) y α(t) de rodilla, tobillo, cadera, codo y hombro en cada saque.
2. Segmentar el gesto en fases con eventos reproducibles y medir la secuencia próximo-distal.
3. Estimar la velocidad de la muñeca con el Jacobiano, v = J(θ)·ω, y validarla contra la medida
   directa (criterio de éxito: error < 10–15 %).
4. Comparar ángulos clave con la literatura (flexión de rodilla en trofeo, codo en impacto).
5. Interpretar posturas y brazos de palanca, y estimar momentos articulares de forma exploratoria.
6. Describir la evolución entre saques como indicadores exploratorios de posible fatiga.

## Hipótesis de trabajo

Si la transferencia próximo-distal es adecuada entre la posición de trofeo y el impacto, el brazo de
golpeo alcanza más velocidad con menor estrés articular. Es una hipótesis direccional: con una
jugadora y 5 saques solo se puede explorar, no probar.

## Diseño y datos

| | |
|---|---|
| Participante | 1 jugadora (1.64 m, 58 kg, diestra) |
| Saques | 5 saques kick válidos, grabados de forma continua |
| Cámaras | 2 celulares a 120 fps nominales (~120.16 fps reales, con fotogramas perdidos) |
| Escala | vara de 1 m en el plano de la jugadora; cámara a ~1.30 m de altura |
| Marcadores | estampitas verde-amarillo en hombro, codo, muñeca, cadera, rodilla, tobillo y punta del pie |

**Vistas.** El nombre de cada vista es la posición de la cámara respecto a la cancha:

- **posterior** (`data/raw/video/posterior.mp4`): detrás de la línea de fondo, mirando a la red. Como
  la jugadora saca de perfil a la red, esta cámara ve su **plano sagital**. Es la vista principal.
- **lateral** (`data/raw/video/lateral.mp4`): a un costado, sobre la extensión de la línea de fondo.
  Ve la espalda de la jugadora: **plano frontal** (inclinación de hombros y caderas).

**Datos históricos.** `data/raw/kinovea/` guarda las exportaciones manuales de Kinovea de la primera
versión (un solo saque). El pipeline ya no las usa; se conservan como referencia.

## Alcance

- Todo es cinemática 2D por vista: los ángulos son proyecciones en el plano de cada cámara.
- La pelota solo se usa para fechar el impacto; no se mide su velocidad ni su efecto.
- No hay plataforma de fuerza: la fuerza del suelo y la dinámica inversa son estimaciones
  exploratorias (ver [`modelo_mecanico.md`](modelo_mecanico.md)).
- Con 5 saques de una jugadora no hay inferencia poblacional; las asociaciones no implican causalidad.

Métodos en [`metodologia.md`](metodologia.md); resultados en [`resultados.md`](resultados.md).
