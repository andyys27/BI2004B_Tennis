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

| Saque | Carga (ms) | Aceleración (ms) | Flexión máx. rodilla (°) | Altura máx. muñeca (m) | Rapidez pico muñeca (m/s) | ω pico codo (rad/s) | τ secuencia |
|---|---|---|---|---|---|---|---|
| 1 | 524 | 475 | 103 | 1.80 | 11.4\* | —† | 0.00 |
| 2 | 574 | 433 | 105 | 1.79 | 6.2 | 58.6 | 0.89 |
| 3 | 541 | 441 | 104 | 1.82 | 7.9 | 32.6 | 0.84 |
| 4 | 391 | 550 | 105 | 1.77 | 6.2 | —† | −0.11 |
| 5 | 383 | 533 | 107 | 1.79 | 6.5 | 54.5 | 0.60 |

- Flexión de rodilla: ángulo interior mínimo (180° = pierna extendida).
- τ de secuencia: τ de Kendall del orden muslo → tronco → brazo → codo → muñeca (1 = orden próximo-distal perfecto). Ver la sección de secuencia más abajo.
- \* Probable artefacto: en ese saque el brazo de golpeo se pierde cerca del impacto.
- † Excluido porque menos del 80 % de las muestras son válidas en los 200 ms previos al impacto.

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
Pico de |ω| de cada segmento (o rapidez de la muñeca) entre el inicio y 50 ms después del impacto.
Los huecos se ignoran, y una serie con menos del 50 % de muestras válidas se omite.

| Saque | Orden observado | τ |
|---|---|---|
| 1 | brazo > tronco > codo > muñeca > muslo | 0.00 |
| 2 | muslo = tronco > brazo = codo > muñeca | 0.89 |
| 3 | muslo > tronco > brazo = codo = muñeca | 0.84 |
| 4 | brazo = codo > muslo > muñeca > tronco | −0.11 |
| 5 | tronco > muslo > codo > brazo > muñeca | 0.60 |

- Los saques 2 y 3 siguen el orden próximo-distal. En el 1 el pico del muslo cae después del
  impacto, y en el 4 el del tronco; es la parte con más huecos.
- El brazo y el codo suelen alcanzar su pico en el mismo fotograma. En 2D no se pueden separar bien.

![Resumen de la secuencia](../reports/figures/secuencia/secuencia_resumen.png)
![Secuencia cinemática](../reports/figures/secuencia/secuencia_cinematica.png)

## θ, ω y α por articulación, consistencia y asociaciones

![Cinemática angular por articulación](../reports/figures/cinematica/cinematica_articular.png)
![Flexión de rodilla y codo con referencia](../reports/figures/cinematica/flexion_rodilla_codo.png)

- Picos de |ω| entre el inicio y el impacto (media ± DE): codo 38 ± 19 rad/s, hombro 32 ± 17,
  tobillo 14 ± 11, rodilla 9.6 ± 0.6 y cadera 9.3 ± 2.2. Rodilla y cadera son muy repetibles; los
  picos del brazo dependen del QC cerca del impacto (ver `reports/tables/cinematica/picos_articulares.csv`).
- **Consistencia:** la variabilidad entre saques sube en el armado del codo (20–50 %) y justo antes del
  impacto (85–95 %). El **saque 1** es el más distinto de la media en casi todas las articulaciones.
- **Asociaciones (Spearman, n = 5, descriptivo):**
  - Más elevación del CoM se asocia con más altura de contacto y de muñeca (ρ = 0.9).
  - Una fase de aceleración más larga se asocia con una carga más corta y menos elevación (ρ = −0.9).
  - Con 5 saques ninguna de estas asociaciones es concluyente.

![Variabilidad entre saques](../reports/figures/cinematica/variabilidad_saques.png)
![Correlaciones](../reports/figures/fatiga/correlaciones.png)

## Jacobiano, filtrado y control de calidad

- **Jacobiano:** J(θ)ω reproduce la rapidez directa de la muñeca con r mediana de 0.90 y un error
  RMSE/pico de 8.3 ± 3.8 % (3.2–13.5 %): **cumple el criterio de éxito** (< 10–15 %). Las mayores discrepancias están cerca del impacto.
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

Media de los 5 saques, en grados.

| Vista posterior | Inicio | Máx. flexión de rodilla | Impacto |
|---|---|---|---|
| Rodilla | 175 | 105 | 160 |
| Cadera | 174 | 161 | 151 |
| Codo | 173 | 54 | 163 |
| Hombro (brazo-tronco) | 67 | 41 | 123 |
| Tobillo | 130 | 116 | 152 |
| Inclinación del tronco (0 = vertical) | −16 | 18 | 25 |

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
| Flexión máx. de rodilla | alta | +3 % (menos flexión) | +0.7 | 0.07 |
| Altura máx. de muñeca | alta | −0.7 % | −0.6 | 0.44 |
| Rapidez pico de muñeca | media | −43 %\* | −0.5 | 0.18 |
| ω pico de codo (n = 3) | baja | −7 % | −0.5 | 0.97 |

**Lectura:** en los saques 4 y 5 la fase de carga se acorta (~390 ms frente a ~545 ms) y la rodilla se
flexiona un poco menos. Ese patrón es compatible con un menor uso de las piernas al final de la serie,
pero ningún indicador alcanza p < 0.05 y con 5 saques la evidencia de fatiga **no es concluyente**.
Para confirmarlo harían falta series más largas, de unos 20–30 saques.

![Tendencias de fatiga](../reports/figures/fatiga/fatiga_tendencias.png)

## Comparación con la literatura

Referencia: Jacquier-Bret y Gorce (2024), media ± DE. Flexión = 180° − ángulo interior (vista posterior).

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
