# Resultados e interpretación (corrida del 2-dic-2026)

> Una jugadora, 5 saques, cinemática 2D. Todo lo que compara saques es **exploratorio**.
> Las tablas completas y el reporte automático están en [`reports/report.md`](../reports/report.md);
> este documento es la **lectura interpretada** de esa corrida. Nombres de vista = posición de la
> cámara: **posterior** (detrás de la línea de fondo; ve el plano sagital de la jugadora) y
> **lateral** (al costado; ve el plano frontal).

## Detección de saques e impacto

Se detectan automáticamente los 5 saques en las dos vistas. El impacto se fecha con el fin de la caída
de la pelota, y en los 5 casos el fotograma marcado muestra la pelota en las cuerdas.

| Métrica | Valor |
|---|---|
| Saques detectados | 5 / 5 (impactos a los 5.0, 13.1, 22.8, 31.2 y 41.2 s del video posterior) |
| Desfase entre vistas | lateral = posterior + 0.64 s (correlación de cadera 0.75) |
| Fotogramas perdidos | 24 (posterior) y 15 (lateral), corregidos con el tiempo real de cada fotograma |
| Estatura aparente (control de escala) | 1.58 m (posterior), 1.59 m (lateral); real 1.64 m |

![Impactos, vista posterior](../reports/figures/saques/impactos_posterior.png)
![Impactos, vista lateral](../reports/figures/saques/impactos_lateral.png)

## Seguimiento de las estampitas

Porcentaje de fotogramas en que la posición del marcador viene de la estampita (el resto usa
MediaPipe corregido o queda como hueco):

| Vista posterior | Hombro | Codo | Muñeca | Cadera | Rodilla | Tobillo | Punta |
|---|---|---|---|---|---|---|---|
| % estampita | 96 | 71 | 80 | 63 | 74 | 72 | 69 |

En la vista lateral: cadera izq. 91 %, rodilla izq. 86 %, tobillos 64 % y 51 %.

## Cinemática por saque (vista posterior)

| Saque | Carga (ms) | Aceleración (ms) | Flexión máx. rodilla (°) | Extensión de rodilla en el empuje (°) | Altura máx. muñeca (m) | Rapidez pico muñeca (m/s) | ω extensión rodilla (rad/s) | Desfase rodilla → muñeca (ms) | τ secuencia |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 524 | 475 | 77 | 78 | 1.80 | 11.4\* | 9.7 | 117 | 0.82† |
| 2 | 574 | 433 | 75 | 70 | 1.79 | 6.2 | 9.0 | 92 | 0.82 |
| 3 | 541 | 441 | 75 | 74 | 1.82 | 7.9 | 9.3 | 100 | 0.91 |
| 4 | 391 | 550 | 75 | 75 | 1.77 | 6.2 | 10.6 | 92 | 0.82† |
| 5 | 383 | 533 | 74 | 74 | 1.79 | 6.5 | 9.4 | 100 | 0.91 |

- † τ con 3 eslabones: el pico del codo cae en un hueco de datos (ver la sección de secuencia).
- Flexión de rodilla: ángulo anatómico, 0° = pierna extendida. Antes se reportaba el ángulo interior
  (180° = extendida); 105° de ángulo interior equivalen a 75° de flexión.
- Extensión en el empuje: flexión en el trofeo − flexión en el último fotograma con estampa en
  cadera, rodilla y tobillo (100–134 ms antes del impacto). En ese fotograma la rodilla ya está
  extendida (−1° a 5°). Sustituye a la flexión en el impacto, que no se puede medir (ver
  «Ángulos por evento»).
- Desfase rodilla → muñeca: tiempo entre el pico de extensión de rodilla y el de rapidez de la muñeca.
- τ de secuencia: τ de Kendall del orden rodilla → cadera → codo → muñeca (1 = orden próximo-distal perfecto). Ver la sección de secuencia más abajo.
- \* Probable artefacto: en ese saque el brazo de golpeo se pierde cerca del impacto.
- ω de extensión de rodilla: pico del empuje de piernas, 9.6 ± 0.6 rad/s. Sustituye al pico de ω del codo, que en 2D da
  valores espurios (33–59 rad/s) cuando el brazo apunta a la cámara (escorzo).

![Curvas por saque](../reports/figures/cinematica/curvas_por_saque.png)

## Fases y secuencia próximo-distal

![Fases por saque](../reports/figures/saques/fases.png)

**Eventos y fases:**
- **Inicio:** fin de la última quietud de la muñeca (≥ 0.1 s por debajo del 5 % de su pico) antes de
  la flexión de rodilla, a 2.26–2.36 s del impacto.
- **Preparación** (lanzamiento y armado): del inicio al inicio de la flexión de rodilla; dura
  1.26–1.36 s.
- **Carga, aceleración y seguimiento:** como antes.
- **Vista lateral:** usa los eventos de la posterior trasladados con el desfase de 0.64 s, porque los
  suyos no eran confiables.
- 
Cadena: extensión de rodilla (ω) → rapidez lineal de cadera → codo → muñeca. De cada serie se toma el
máximo local principal, con su signo, en los 500 ms previos al impacto. Picos a ≤ 1 fotograma (9 ms
a 120 Hz) cuentan como simultáneos (`=`). Un pico pegado a un hueco de datos, con la serie subiendo
hacia él, es **no medible**: el pico real puede estar dentro del hueco. No entra en el orden, en τ ni
en los retrasos, y el saque se reporta con los eslabones restantes.

| Saque | Rodilla (ms) | Cadera (ms) | Codo (ms) | Muñeca (ms) | Orden observado | Desfase rodilla → muñeca (ms) | τ |
|---|---|---|---|---|---|---|---|
| 1 | −208 | −208 | no medible\* | −92 | rodilla = cadera > muñeca | 117 | 0.82 (3 eslabones) |
| 2 | −183 | −192 | −175 | −92 | cadera = rodilla = codo‡ > muñeca | 92 | 0.82 |
| 3 | −192 | −192 | −150 | −92 | rodilla = cadera > codo > muñeca | 100 | 0.91 |
| 4 | −192 | −200 | no medible\* | −100 | cadera = rodilla > muñeca | 92 | 0.82 (3 eslabones) |
| 5 | −183 | −192 | −142 | −84 | cadera = rodilla > codo > muñeca | 100 | 0.91 |
| **Media ± DE** | −192 ± 10 | −197 ± 7 | −156 ± 17 (n = 3) | −92 ± 6 | | **100 ± 10** | |
| **Kinovea, S1** | −217 | −214 | −164 | −97 | rodilla = cadera > codo > muñeca | 120 | 0.91 |

\* Hueco en la rapidez del codo de −225 a −109 ms (S1) y de −200 a −92 ms (S4): el brazo apunta a la
cámara (su longitud proyectada baja a 1–2 px y la estampa del codo queda sobre la del hombro) y el
control de calidad borra ese tramo. Antes se tomaba como pico el último valor antes del hueco (−233 y
−208 ms), con la serie todavía subiendo: eso hacía parecer que el codo se adelantaba a las piernas en
S1 (τ = 0.18) y S4. Kinovea, que sí digitalizó ese tramo en S1, ubica el pico del codo en −164 ms,
después de las piernas.
τ con 3 eslabones no es directamente comparable con τ con 4.

‡ En S2 la cadera va 8 ms antes que la rodilla y el codo 8 ms después de la rodilla; cadera y codo
están separados 17 ms, así que solo empatan con la rodilla. Los empates se evalúan par por par, sin
encadenar (antes se encadenaban y τ salía 0.71).

- **Coordinación del codo** (`retraso_codo_ms` = pico del codo − media de rodilla y cadera): en los
  saques medibles el codo espera a las piernas, +12 ms en el 2, +42 ms en el 3 y +46 ms en el 5. En
  Kinovea, S1 da +51 ms. En ningún saque medible el codo se adelanta a las piernas.

![Coordinación del codo](../reports/figures/secuencia/secuencia_codo.png)

- **Resultado principal:** en los 5 saques, las piernas (rodilla y cadera) alcanzan su pico
  ~195 ms antes del impacto y la muñeca ~100 ms después de ellas. La secuencia de abajo hacia
  arriba es muy repetible (DE de 10 ms, poco más de un fotograma). Kinovea lo confirma en S1:
  120 ms de desfase (pipeline: 117 ms) y el mismo orden.
- Rodilla y cadera alcanzan su pico a la vez: es el mismo empuje de piernas.
- **El codo es lo que varía entre saques:** llega entre 12 y 51 ms después de las piernas. En los
  saques 1 y 4 su pico cae en un tramo sin datos (el brazo apunta a la cámara).
- No hay ninguna inversión del orden próximo-distal en los eslabones medibles de los 5 saques.
- El pico de la muñeca (−92 ± 6 ms) es el de la fase de subida del brazo. Cerca del impacto la mano
  se mueve hacia la red, en profundidad respecto a la cámara, así que su rapidez 2D baja justo en el
  impacto.
- **Por qué cambió el análisis:** antes se tomaba el pico de |ω| de muslo, tronco, brazo y codo entre
  el inicio (−2.3 s) y +50 ms. Ese criterio captaba el lanzamiento de la bola (brazo a −1881 ms en
  el saque 1) y valores de seguimiento en el borde de la ventana (muslo y tronco a +50 ms). Además,
  cuando el brazo apunta a la cámara su ángulo 2D gira ~π en pocos fotogramas, lo que daba ω
  espurias de ~50 rad/s y empates artificiales brazo = codo. Las rapideces lineales de las
  articulaciones no tienen ese problema. Tronco y hombro quedan fuera porque su pico varía ±140 ms
  entre saques.

![Resumen de la secuencia](../reports/figures/secuencia/secuencia_resumen.png)
![Secuencia cinemática](../reports/figures/secuencia/secuencia_cinematica.png)

## θ, ω y α por articulación, consistencia y asociaciones

![Cinemática angular por articulación](../reports/figures/cinematica/cinematica_articular.png)
![Flexión de rodilla y codo con referencia](../reports/figures/cinematica/flexion_rodilla_codo.png)
![Ejemplo sobre el video (saque 3)](../reports/figures/cinematica/ejemplo_saque.png)

En el ejemplo, el sector azul es el ángulo interior entre los dos segmentos (180° = extendido). La
etiqueta da la flexión anatómica (0° = extendido), que es la que se reporta. En el impacto, la
etiqueta de la rodilla sale en gris: no hay estampa y la jugadora ya giró (la cámara la ve de
espaldas), así que en esta vista no se puede medir el ángulo de rodilla.

En la figura de flexión, el tramo punteado marca dónde algún marcador no tiene estampa y se usa el
landmark de MediaPipe: la flexión del codo en el armado (~125°) y el final de la curva de rodilla.

- Picos de |ω| entre el inicio y el impacto (media ± DE): codo 38 ± 19 rad/s, hombro 32 ± 17,
  tobillo 14 ± 11, rodilla 9.6 ± 0.6 y cadera 9.3 ± 2.2. Rodilla y cadera son muy repetibles; los
  picos del brazo dependen del QC cerca del impacto (ver `reports/tables/cinematica/picos_articulares.csv`).
- **Consistencia:** la variabilidad entre saques sube en el armado del codo (40–60 %) y antes del
  impacto (85–100 %); en rodilla, cadera y tobillo ese último tramo es en parte el marcador de
  MediaPipe sin estampa. El **saque 1** es el más distinto de la media en casi todas las
  articulaciones.
- **Asociaciones (Spearman, n = 5, descriptivo):**
  - Más elevación del CoM se asocia con más altura de contacto y de muñeca (ρ = 0.9).
  - Una fase de aceleración más larga se asocia con una carga más corta y menos elevación (ρ = −0.9).
  - Con 5 saques ninguna de estas asociaciones es concluyente.

![Variabilidad entre saques](../reports/figures/cinematica/variabilidad_saques.png)
![Correlaciones](../reports/figures/fatiga/correlaciones.png)

## Criterio de éxito: concordancia con Kinovea

**Definición (única, declarada en `config/pipeline.yaml`, bloque `kinovea`):** error = RMSE / pico de
Kinovea en todo el clip digitalizado; en las variables del brazo se excluyen los fotogramas con
escorzo. Cumple si el error es ≤ 15 % (extremo superior de la meta de 10–15 %). Se evalúan las tres
magnitudes de la diapositiva 3: ángulos (°), velocidades angulares (rad/s) y velocidades lineales (m/s).

- Kinovea es la digitalización manual del equipo sobre el mismo video: el criterio mide concordancia
  entre la medición automática y la manual, no exactitud absoluta.
- Saque digitalizado: **saque 1** (declarado por el equipo). La correlación no puede identificarlo,
  porque los 5 saques difieren en r < 0.01; la tabla incluye el saque que sugiere la correlación solo
  como verificación.
- Velocidades angulares de Kinovea: se derivan de su ángulo con el mismo filtro que el pipeline (sus
  columnas v_* traen saltos de ±360° al cruzar ±180°).
- No cuentan para el criterio: el archivo de ángulos de codo de Kinovea (inconsistente con sus propias
  posiciones), la altura de la muñeca y el clip lateral de velocidades lineales (alineación r = 0.87 < 0.9).

| Magnitud | Variables | Error mediano | Error máximo | Cumplen ≤ 15 % |
|---|---|---|---|---|
| Ángulos (°) | 5 | 4.0 % | 22.5 % | 4 de 5 |
| Velocidades angulares (rad/s) | 5 | 16.7 % | 21.3 % | 2 de 5 |
| Velocidades lineales (m/s) | 7 | 9.9 % | 28.5 % | 4 de 7 |

**Alineación en el tiempo:** todas las exportaciones de una vista salen del mismo video y comparten
origen de tiempo, así que se usa un solo desfase por vista: la mediana de los desfases de cada clip
(posterior 2.223 s, lateral 3.024 s). El clip del brazo, alineado por separado con la altura de la
muñeca (una señal lenta dominada por el lanzamiento), quedaba ~45 ms antes que los otros tres
(2.183 s frente a 2.223–2.232 s). Con el desfase común mejoran el codo (ángulo 11.1 → 9.6 %, rapidez
10.1 → 6.6 %, ω r = 0.37 → 0.60) y el modelo J(θ)ω (9.5 → 6.2 %), y la secuencia de Kinovea en S1
coincide con la del pipeline.

**Lo que cumple:** ángulos de rodilla (2.9 %) y tobillo (2.0 %) en la vista posterior, rodilla
izquierda lateral (4.0 %) y codo (9.6 %); velocidad angular de rodilla (10.7 %) y tobillo (14.8 %);
rapidez de codo (6.6 %), cadera (9.2 %) y tobillo (9.9 %), y el modelo J(θ)ω (6.2 %).

**Lo que no cumple, y por qué:**
- Rapidez de la rodilla (28.5 %) y de la muñeca (15.8 %): saltos falsos del pipeline justo antes y
  después del impacto, cuando la pierna despega y se pierde el seguimiento. En el saque 1, la muñeca
  da un pico falso de 11.4 m/s en el impacto. Con el desfase anterior (mal alineado) ese error quedaba
  disimulado (14.6 %).
- Rapidez del hombro (16.8 %) y velocidad angular del codo (18.5 %, r = 0.60): el pipeline usa
  puntos de MediaPipe en esos tramos (la estampa del codo no se detecta en el armado) y la derivada
  amplifica su ruido.
- Velocidad angular de rodilla lateral (21.3 %) y tobillo lateral (22.5 % en ángulo, 16.7 % en
  velocidad): la cámara lateral ve a la jugadora de espaldas, así que la flexión aparece acortada.

**Lectura:** el pipeline concuerda con Kinovea en ángulos y en la mayoría de las velocidades lineales.
Las velocidades angulares (derivadas) solo concuerdan en la rodilla y el tobillo posteriores. Por
magnitud, el criterio no se cumple completo en ninguna de las tres; lo que sí se puede afirmar es que se
cumple para los ángulos y velocidades de la pierna en la vista posterior.

![Concordancia con Kinovea, vista posterior](../reports/figures/calidad/validacion_kinovea_posterior.png)
![Concordancia con Kinovea, vista lateral](../reports/figures/calidad/validacion_kinovea_lateral.png)

## Jacobiano, filtrado y control de calidad

- **Jacobiano:** se compara la **rapidez** |v| (magnitud de la velocidad) de la muñeca predicha por
  J(θ)ω con la medida en el video. El error se evalúa en la parte decisiva del gesto (de 300 ms antes
  a 50 ms después del impacto), sin los fotogramas con escorzo. El error RMSE/pico es **11.4 ± 4.4 %** (5.9, 7.6,
  12.8, 15.6 y 15.1 % en los saques 1–5), con r mediana de 0.93. **Cumple el criterio de éxito**
  (media ≤ 15 %, límite superior de la meta de 10–15 %); los saques 4 y 5 quedan en ese límite.
  - **Escorzo:** fotogramas donde el brazo o el antebrazo se ven con menos del 50 % de su longitud
    porque apuntan a la cámara. Son el 5–26 % de la ventana, sobre todo hacia −150 ms. Ahí la ω 2D
    se dispara y J(θ)ω la multiplica por la longitud completa del segmento: da 12–18 m/s cuando la
    muñeca va a 6–8 m/s. Ningún modelo planar rígido es válido en esos fotogramas. Si se incluyen,
    el error sube a 21 ± 10 %.
  - Sobre todo el recorte (−3 a +0.8 s) el error sale en 8.3 ± 3.8 % (`rmse_rel_pico_completo`),
    pero esa cifra está diluida por la quietud previa, con v ≈ 0 en ambas señales.
  - El saque 1 tiene datos en solo el 40 % de la ventana.
  - **Vector completo** (magnitud y dirección): el error es 21.6 % (10.3, 28.3, 20.9, 27.5 y 20.9 %)
    y la dirección se desvía 24° en mediana. El modelo de longitudes fijas no reproduce el término
    radial L̇ (cambio de longitud aparente del segmento en 2D). Acierta la magnitud, pero no del todo
    la dirección; es una limitación del análisis 2D.
- **Filtrado:** la fc de Winter va de 5 a 9.7 Hz (mediana 8.8 Hz).
- **Control de calidad (posterior):** se anularon ~22 % de las muestras por saltos de tracking, ~16 %
  por rapidez imposible y ~16 % por longitud de segmento.
- **Control de calidad (lateral):** ~25 % por longitud de segmento, ~17 % por saltos de tracking y
  ~6 % por rapidez imposible.
- Los porcentajes se suman sobre marcadores y segmentos, en % de los fotogramas del video.

![Validación del Jacobiano](../reports/figures/jacobiano/jacobiano_validacion.png)
![Error del Jacobiano frente a la meta](../reports/figures/jacobiano/jacobiano_error.png)
![Residuos de Winter](../reports/figures/calidad/filtrado_residuos.png)
![QC](../reports/figures/calidad/qc_resumen.png)

## Centro de masa, salto y fuerza del suelo estimada

El centro de masa (CoM) se estima con las fracciones segmentarias de Winter. La fuerza vertical del
suelo se estima como **F = m·(a_CoM + g)**, sin plataforma de fuerza. Como control, de pie da
1.00–1.02 veces el peso en ambas vistas.

| Saque (posterior) | Altura de contacto (m) | Elevación máx. CoM (m) | v vertical máx. CoM (m/s) | Pico de fuerza (× peso) | Impulso neto (N·s) | Avance del CoM (m) |
|---|---|---|---|---|---|---|
| 1 | 2.09 | 0.19 | 1.23 | 2.1 | 76 | 0.01 |
| 2 | 2.14 | 0.20 | 1.91 | 2.7 | 123 | 0.06 |
| 3 | 2.18 | 0.21 | 1.95 | 2.9 | 127 | 0.08 |
| 4 | 2.09 | 0.17 | 1.87 | 3.6 | 128 | 0.27 |
| 5 | 2.13 | 0.18 | 2.01 | 3.3 | 133 | 0.19 |

- **Referencia:** la postura en reposo durante los 0.3 s previos al inicio del gesto.
- **Altura de contacto:** posición de la pelota en el impacto (≈ 1.3 veces la estatura).
- **Base de apoyo:** los tobillos pasan de estar separados unos 0.43 m al inicio a quedar juntos
  (0.01–0.03 m) en la carga. Es la postura de pies juntos típica del saque.
- **Vista lateral (control):** la elevación del CoM da 0.16 m. La diferencia con la posterior viene
  de la escala y la perspectiva de cada vista.
- **Tiempo de vuelo:** no se reporta, porque con marcadores 2D la altura de los pies no es confiable.
- **Fuerza cerca del impacto:** tampoco es confiable, porque el brazo de golpeo tiene huecos y una
  aceleración muy alta. Solo se interpreta el impulso de piernas.

![Centro de masa y fuerza estimada](../reports/figures/cinetica/com_fuerza_suelo.png)
![Trayectorias de muñeca y CoM](../reports/figures/cinetica/trayectorias.png)

## Ángulos por evento y rango de movimiento

Media ± DE de los 5 saques, en grados. Convención anatómica: 0° = posición neutra, y el signo se
refiere a la persona («adelante» = hacia donde apunta el pie). Rodilla, cadera y codo: + flexión,
− extensión. Tobillo: + dorsiflexión respecto a la postura de inicio, porque las estampas del tobillo
y de la punta no marcan el eje del pie. Codo y hombro van sin signo: en 2D el plano del brazo gira
con la rotación del húmero, y el lado de la flexión proyectada no es anatómico.

| Vista posterior | Inicio | Máx. flexión de rodilla (trofeo) | Impacto |
|---|---|---|---|
| Rodilla: flexión | 5 ± 1 | **75 ± 1** | no medible\* |
| Cadera: flexión (+) / extensión (−) | −6 ± 0 | 19 ± 2 | −29 ± 11\* |
| Tobillo: dorsiflexión (+) / plantar (−) | 0 | 13 ± 10 | no medible\* |
| Codo: flexión | 7 ± 3 | 126 ± 4 (MediaPipe) | **17 ± 6** (n = 4) |
| Hombro: elevación brazo-tronco | 67 ± 6 | 41 ± 3 (MediaPipe) | 123 ± 11 |
| Tronco: inclinación (+ adelante) | +16 ± 1 | −18 ± 3 | −25 ± 10 |

\* Confianza baja en los 5 saques. En el aire se pierden las estampas de cadera, rodilla y tobillo
(desde 100–134 ms antes del impacto), y el landmark de MediaPipe con un desfase fijo dobla la rodilla
entre −12° y −39°. Es una «hiperextensión» que no es real: en Kinovea (S1) la rodilla está recta,
−5°. Además, en el impacto la jugadora ya giró y la pierna sale del plano de la cámara. La extensión
de cadera (muslo detrás del tronco) concuerda con el arqueo del saque, pero su magnitud no es fiable.
La rodilla se reporta como extensión en el empuje (74 ± 3°).
El ángulo interior ([0°, 180°]) no distingue flexión de extensión: la cadera en el impacto (151° de
ángulo interior) parecía «29° de flexión», y en realidad es extensión.

| Vista lateral (plano frontal) | Inicio | Máx. flexión de rodilla | Impacto |
|---|---|---|---|
| Inclinación de la línea de hombros | 11 | −35 | 59 |
| Inclinación de la línea de caderas | −21 | −35 | −13 |
| Hombros − caderas | 31 | 0 | 67 |
| Inclinación lateral del tronco | 4 | −20 | 28 |

La línea de hombros pasa de −35° en la carga a +59° en el impacto: es el movimiento de "hombro
sobre hombro" del saque.

![Ángulos por evento](../reports/figures/cinematica/posturas_posterior.png)
![Plano frontal](../reports/figures/cinematica/plano_frontal_lateral.png)
![Rango de movimiento](../reports/figures/cinematica/rango_movimiento.png)

## Palancas y dinámica inversa (exploratorio)

En la máxima flexión de rodilla, la línea del peso pasa unos **0.19–0.21 m detrás de las rodillas**.
Eso da un momento estático del peso de unos 110–120 N·m sobre cada rodilla, que los extensores deben
contrarrestar.

![Palancas](../reports/figures/cinetica/palancas_posterior.png)

Medianas de los picos de dinámica inversa:

| | Momento | Potencia |
|---|---|---|
| Hombro | 50 N·m | 2632 W |
| Codo | 4 N·m | 92 W |
| Cadera | 121 N·m (96–194) | 524 W (388–1674) |
| Rodilla | 167 N·m (127–208) ≈ 2.9 N·m/kg | 842 W (580–1556) |
| Tobillo | 29 N·m | 99 W |

**Tren inferior con GRF estimada.** No hay plataforma de fuerza, así que la fuerza del suelo se estima
con el centro de masa como F = m·(a_CoM + g), en horizontal y vertical.
- Supuestos: 50 % de la fuerza en cada pierna, porque en la carga los pies quedan juntos, y centro de
  presión a mitad del pie.
- Los picos se buscan entre el inicio de la flexión de rodilla y el despegue.
- El pico de rodilla cae entre 225 y 290 ms antes del impacto, en el empuje.
- La potencia de cadera sale *negativa* en el empuje: el tronco rota hacia atrás (el arco del saque
  kick) contra un momento flexor estimado. Puede ser control excéntrico real, pero depende del centro
  de presión supuesto.
- Antes se usaba GRF = 0 y los momentos de cadera y rodilla salían en 86 y 20 N·m; no representaban
  el apoyo.
- Las longitudes de los segmentos son la mediana de cada ventana: al ampliarla a 3 s cambian un poco
  los valores.

Todo es exploratorio. Sin plataforma, el reparto entre pies y el centro de presión son supuestos; el
tren superior no incluye la raqueta, y los picos del hombro están inflados por la doble derivada del
brazo de golpeo.

![Picos de dinámica inversa](../reports/figures/cinetica/dinamica_inversa_picos.png)

## Indicadores de posible fatiga

| Variable | Confianza | Cambio saque 1 → 5 | ρ Spearman | p (pendiente) |
|---|---|---|---|---|
| Duración de la carga | alta | −27 % | −0.7 | 0.09 |
| Duración de la aceleración | alta | +12 % | +0.6 | 0.19 |
| Flexión máx. de rodilla | alta | −4 % (77° → 74°) | −0.7 | 0.07 |
| Altura máx. de muñeca | alta | −0.7 % | −0.6 | 0.44 |
| Rapidez pico de muñeca | media | −43 %\* | −0.5 | 0.18 |
| ω de extensión de rodilla | alta | −3 % | +0.2 | 0.65 |

**Lectura:** en los saques 4 y 5 la fase de carga se acorta (~390 ms frente a ~545 ms) y la rodilla se
flexiona un poco menos. Ese patrón es compatible con un menor uso de las piernas al final de la serie,
pero ningún indicador alcanza p < 0.05 y con 5 saques la evidencia de fatiga **no es concluyente**.
Para confirmarlo harían falta series más largas, de unos 20–30 saques.

![Tendencias de fatiga](../reports/figures/fatiga/fatiga_tendencias.png)

## Comparación con la literatura

Referencia: Jacquier-Bret y Gorce (2024), media ± DE. Flexión anatómica (0° = extendido), vista
posterior, solo con los saques que tienen estampa en los tres marcadores (el codo de S1 se pierde en
el impacto).

| Variable | Tenista (n = 5) | Literatura | Diferencia |
|---|---|---|---|
| Flexión máxima de rodilla (trofeo) | 75.3 ± 1.2° | 64.5 ± 9.7° | +10.8° (+1.1 DE) |
| Flexión de codo en el impacto | 17.2 ± 6.4° (n = 4) | 30.1 ± 15.9° | −12.9° (−0.8 DE) |

![Comparación con la literatura](../reports/figures/cinematica/comparacion_literatura.png)

Ninguna de las dos se aleja más de ~1 DE de la referencia: no aparece el patrón de riesgo de "poca
flexión de rodilla". La rodilla se flexiona algo **más** que la media publicada y de forma muy
repetible; el codo llega casi extendido al impacto.

## Limitaciones

Cinemática 2D por vista (proyecciones), un solo sujeto, impacto fechado con la pelota pero sin medir su
velocidad, dinámica inversa con supuestos fuertes (GRF estimada por el CoM, muñeca libre). Ver
[`metodologia.md`](metodologia.md) §8.

## Trabajo futuro

Lo que requiere datos nuevos, más allá de lo que permiten estos videos:

- **Velocidad de la pelota:** a 120 fps quedan muy pocos fotogramas útiles después del impacto. Un
  radar o una cámara de ≥ 240 fps daría la medida de rendimiento necesaria para probar la hipótesis
  H0 (transferencia próximo-distal ↔ rendimiento).
- **Cinemática 3D:** dos cámaras calibradas (p. ej. con las líneas de la cancha) y sincronizadas
  con una señal común. Se probó el 3D de una sola cámara de MediaPipe y se descartó: las dos vistas
  discrepaban 20–50° en casi todos los ángulos.
- **Fuerza del suelo medida:** una plataforma de fuerza validaría la GRF estimada por el CoM.
- **Fatiga:** series de 20–30 saques y más jugadores; con 5 saques ninguna tendencia es concluyente.
- **Cargas en los tejidos:** ver [`modelo_mecanico.md`](modelo_mecanico.md) §5.
