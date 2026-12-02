# Modelo mecánico: segmentos rígidos y dinámica inversa

> Fundamento teórico del pipeline. Parte A: por qué el cuerpo se idealiza como segmentos rígidos y
> qué representan (y qué no) los momentos articulares. Parte B: formulación de la dinámica inversa
> 2D de la extremidad inferior. La implementación está en
> [`src/saque/analysis/inverse_dynamics.py`](../src/saque/analysis/inverse_dynamics.py) y sus
> supuestos actuales en [`metodologia.md`](metodologia.md) §7.

## Parte A. Del sólido continuo al modelo de segmentos rígidos

Este documento cubre el objetivo específico 10 del proyecto. Explica tres cosas:
- cómo se relaciona el análisis de segmentos corporales con la mecánica del sólido continuo;
- qué se pierde al idealizar el cuerpo;
- qué haría falta para pasar de las estimaciones actuales a cargas en los tejidos.

### 1. El cuerpo como medio continuo

Mecánicamente, el cuerpo es un **medio continuo deformable** con varios tejidos de propiedades muy
distintas:

| Tejido | Comportamiento mecánico | Rigidez aproximada |
|---|---|---|
| Hueso cortical | sólido elástico anisótropo, casi rígido a estas cargas | E ≈ 15–20 GPa |
| Tendón y ligamento | viscoelástico, no lineal; trabaja a tracción | E ≈ 1–2 GPa |
| Cartílago | poroelástico, bifásico (sólido + fluido) | E ≈ 1–15 MPa |
| Músculo | activo: genera fuerza, y su rigidez depende de la activación | variable |
| Grasa y piel | blandos, viscoelásticos | kPa |

En un continuo, cada punto material tiene su propio desplazamiento **u(x, t)**. Su estado se describe
con campos:
- **deformación** ε = ½(∇u + ∇uᵀ);
- **tensión** σ, relacionada con ε por la ley constitutiva de cada tejido;
- **equilibrio local**: ∇·σ + ρb = ρü en cada punto del volumen.

Resolver esas ecuaciones da las tensiones dentro de un tendón o del cartílago de la rodilla. Para
eso hacen falta la geometría de cada tejido (imagen médica), sus propiedades y las cargas en sus
fronteras. Se resuelve con elementos finitos.

### 2. La idealización usada: segmentos rígidos articulados

El pipeline no resuelve el continuo. Lo **idealiza** como una cadena de segmentos rígidos (pie,
pierna, muslo, tronco, brazo, antebrazo) unidos por articulaciones ideales (bisagras en 2D). La
idealización se apoya en dos hechos:

1. **El hueso es mucho más rígido que las cargas que recibe.** En el saque, la deformación del hueso
   es del orden de 0.1 % (≈ 1000 µε). Sobre una pierna de ~0.40 m eso es ≈ 0.4 mm, frente a
   desplazamientos de cientos de milímetros entre segmentos. Tratar cada segmento como rígido es un
   error despreciable para la cinemática.
2. **Las ecuaciones del continuo se integran sobre el volumen de cada segmento.** Al integrar el
   equilibrio local en todo el segmento, las tensiones internas se cancelan por pares (acción y
   reacción) y solo quedan las resultantes en sus fronteras. Esas son las ecuaciones de
   **Newton–Euler** que usa `analysis/inverse_dynamics.py`:

   - ΣF = m·a_CoM (traslación del centro de masa del segmento)
   - ΣM_CoM = I·α (rotación alrededor de su centro de masa)

   Toda la distribución de masa del continuo queda resumida en cuatro parámetros por segmento:
   **masa, posición del centro de masa, longitud y momento de inercia**. En el proyecto salen de las
   fracciones de Winter (`inverse_dynamics.anthropometry`).

El centro de masa del cuerpo completo (`analysis/body.py`) aplica la misma idea a todo el cuerpo: es
la media ponderada de los centros de masa de 15 segmentos. La fuerza estimada del suelo,
F = m(a_CoM + g), es la segunda ley de Newton para el sistema completo. Las fuerzas internas
(músculos y articulaciones) se cancelan y solo quedan el peso y la reacción del suelo.

### 3. Qué representan y qué no los resultados del proyecto

| Magnitud del proyecto | Lo que es en el continuo | Lo que NO es |
|---|---|---|
| Ángulo articular θ, ω, α | rotación relativa entre dos cuerpos rígidos | deformación de los tejidos |
| Momento articular neto (p. ej. rodilla ≈ 167 N·m en el empuje) | resultante de **todas** las tensiones que cruzan la articulación (músculos, ligamentos, contacto óseo), reducida a un momento | la fuerza de un músculo o la tensión en un ligamento |
| Fuerza articular neta | resultante de fuerzas en la frontera del segmento | la fuerza de contacto entre cartílagos (que es mayor, porque los músculos co-contraen) |
| Potencia articular | flujo neto de energía mecánica a través de la articulación | el trabajo de un músculo concreto |
| Brazo de palanca del peso | geometría de la línea de acción respecto al eje articular | el brazo de palanca de un tendón |

En particular:
- **Un mismo momento neto lo producen infinitas combinaciones de fuerzas musculares.** Es el
  problema de redundancia muscular. El momento neto no dice cuánto trabaja cada músculo ni cuánta
  co-contracción hay.
- **La fuerza de contacto en la rodilla es varias veces mayor que la fuerza neta**, porque los
  extensores y los flexores tiran a la vez. Las cargas en el cartílago no se pueden leer de estos
  resultados.
- **La tensión (N/m²) en un tejido** requiere además su geometría (área de sección, forma) y su ley
  constitutiva. Ninguna de las dos sale del video.

### 4. Supuestos de la idealización y su efecto en este proyecto

| Supuesto | Realidad | Efecto |
|---|---|---|
| Segmentos rígidos | los tejidos blandos se mueven respecto al hueso (masas oscilantes, artefacto de piel) | ruido en las aceleraciones; sobreestima los picos de α y de los momentos del brazo de golpeo |
| Articulaciones como bisagras en 2D | el hombro es una articulación esférica y la rodilla rueda y desliza | los ángulos 2D son proyecciones; el hombro no se puede modelar bien en un plano |
| Parámetros de Winter | proceden de cadáveres de varones adultos | error de ~5–10 % en masas e inercias para esta jugadora |
| Fuerza del suelo estimada por el CoM | sin plataforma: reparto 50/50 entre pies y centro de presión supuestos | los momentos del tren inferior son estimaciones exploratorias |
| Sin raqueta | la raqueta (~0.3 kg en el extremo) carga la muñeca | subestima los momentos del codo y el hombro cerca del impacto |

### 5. Camino hacia las cargas en los tejidos

De menor a mayor esfuerzo:

1. **Fuerzas externas medidas.** Plataforma de fuerza sincronizada (la GRF y el centro de presión
   dejan de ser supuestos) y raqueta instrumentada o modelada como un segmento más.
2. **Cinemática 3D.** Dos o más cámaras calibradas y sincronizadas, o captura óptica con marcadores,
   para modelar el hombro y la rotación del tronco fuera del plano.
3. **Modelo músculo-esquelético** (por ejemplo OpenSim). Reparte los momentos netos entre músculos por
   optimización o con EMG, y da las fuerzas musculares y de contacto articular.
4. **Modelo de elementos finitos** de la región de interés (rodilla, hombro o codo). Toma como
   condiciones de frontera las fuerzas del paso 3 y resuelve el continuo para obtener las tensiones
   y deformaciones en cartílago, ligamentos o tendones. Requiere imagen médica (RM o TC) del sujeto
   y propiedades de cada tejido.

Solo en el paso 4 se vuelve al sólido continuo con el que empieza este documento, y solo ahí se
podría hablar de carga en el tejido y, con estudios longitudinales, de riesgo de lesión. Este
proyecto llega a la etapa previa al paso 1: cinemática 2D y dinámica inversa con fuerzas externas
estimadas.

---

## Parte B. Dinámica inversa 2D de la extremidad inferior

Este documento describe la metodología analítica y computacional empleada para determinar las fuerzas internas y los torques articulares en la extremidad inferior (tobillo, rodilla y cadera) durante una maniobra dinámica con fase de contacto y fase aérea (brinco), utilizando un enfoque de **Dinámica Inversa en 2D (plano sagital)**.

> **Estado del modelo:** las ecuaciones cerradas de este documento son la formulación inicial y no deben confundirse con la implementación actual. El módulo [`analysis/inverse_dynamics.py`](../src/saque/analysis/inverse_dynamics.py) usa balances vectoriales de Newton-Euler por segmento. La implementación actual (`run_serve_inverse_dynamics`, por saque) usa una GRF estimada a partir de la aceleración del centro de masa, F = m(a_CoM + g). Se reparte 50 % por pierna (pies juntos en la carga) y se aplica en un centro de presión fijo a mitad del pie. Sin plataforma de fuerza estos momentos del apoyo son estimaciones exploratorias. Con `inverse_dynamics.grf.mode: none` se vuelve a GRF = 0 (vuelo). El tren superior es un cálculo 2D exploratorio que supone fuerza externa nula en muñeca y excluye mano, raqueta y pelota. Ninguno de estos modos sustituye la validación con las cargas externas relevantes medidas.

---

### 1. Fundamento del Proyecto

El objetivo de la **dinámica inversa** es calcular las fuerzas netas y los momentos (torques) musculares que actúan en cada articulación a partir de dos fuentes de datos experimentales:
1. **Cinemática:** Posición angular ($\theta$), velocidad angular ($\omega$) y aceleración angular ($\alpha$) de cada segmento corporal en el tiempo.
2. **Cinética externa:** Fuerzas de reacción del suelo ($GRF$) medidas mediante plataformas de fuerza.

El modelo sigue un enfoque recursivo **de distal a proximal** (de abajo hacia arriba): se inicia en el punto de contacto con el entorno (el pie) y se avanza secuencialmente hacia la pierna (rodilla) y el muslo (cadera), resolviendo las ecuaciones de equilibrio dinámico de Newton-Euler para cada cuerpo rígido.

---

### 2. Variables Involucradas

#### A. Variables Cinemáticas y Cinéticas (entrada desde el pipeline)
* $\theta_1, \theta_2, \theta_3$: Ángulos absolutos (en radianes) de los segmentos pie, pierna y muslo respecto a la horizontal.
* $\omega_1, \omega_2, \omega_3$ ($\dot{\theta}_i$): Velocidades angulares ($\text{rad/s}$) de cada segmento.
* $\alpha_1, \alpha_2, \alpha_3$ ($\ddot{\theta}_i$): Aceleraciones angulares ($\text{rad/s}^2$) de cada segmento.
* $GRF_x$: Componente horizontal (anteroposterior) de la fuerza de reacción del suelo ($\text{N}$).
* $vGRF$: Componente vertical de la fuerza de reacción del suelo ($\text{N}$).

#### B. Parámetros Antropométricos y Geométricos (Constantes del Sujeto)
Estimados mediante las tablas antropométricas de **David A. Winter** para una atleta femenina de $1.64\text{ m}$ y masa total $M = 58.0\text{ kg}$:
* $l_1, l_2, l_3$: Longitudes anatómicas de pie, pierna y muslo ($\text{m}$).
* $m_1, m_2, m_3$: Masas de los segmentos ($\text{kg}$), calculadas como porcentaje del peso total ($1.45\%$, $4.65\%$ y $10.0\%$ respectivamente).
* $r_1, r_2, r_3$: Distancia desde la articulación proximal hasta el centro de masa (CoM) de cada segmento ($\text{m}$).
* $d_i$: Distancia complementaria desde el centro de masa hasta la articulación distal ($d_i = l_i - r_i$).
* $I_1, I_2, I_3$: Momentos de inercia de cada segmento respecto a su centro de masa ($\text{kg}\cdot\text{m}^2$), calculados mediante el radio de giro $\rho_i$ ($I_i = m_i \rho_i^2$).
* $h$: Altura efectiva del centro de presión en el pie ($\text{m}$).
* $g$: Aceleración gravitacional ($9.81\text{ m/s}^2$).

#### C. Variables Incógnitas (Salida del Algoritmo)
* $F_{x1}, F_{z1}, T_1$: Fuerzas horizontal, vertical ($\text{N}$) y torque articular ($\text{N}\cdot\text{m}$) en el **tobillo**.
* $F_{x2}, F_{z2}, T_2$: Fuerzas horizontal, vertical ($\text{N}$) y torque articular ($\text{N}\cdot\text{m}$) en la **rodilla**.
* $F_{x3}, F_{z3}, T_3$: Fuerzas horizontal, vertical ($\text{N}$) y torque articular ($\text{N}\cdot\text{m}$) en la **cadera**.

---

### 3. Procedimiento Analítico y Ecuaciones Base

El análisis se rige por las ecuaciones fundamentales de movimiento de Newton-Euler en el plano $X-Z$:

$$\sum F_x = m \ddot{x}_{CoM} \qquad \sum F_z = m \ddot{z}_{CoM} \qquad \sum M_{CoM} = I \alpha$$

#### Nivel 1: Pie y Articulación del Tobillo
Se evalúa en dos regímenes físicos dependiendo del contacto con el suelo:

1. **Fase de Apoyo ($vGRF > \text{umbral}$):**
   El pie interactúa con el suelo y transmite las fuerzas de reacción al tobillo (despreciando la masa del pie frente a la magnitud de la $GRF$ o considerándolo en equilibrio cuasi-estático):
   $$F_{x1} = GRF_x$$
   $$F_{z1} = vGRF$$
   $$T_1 = GRF_x \cdot l_1 - vGRF \cdot h$$

2. **Fase Aérea / Despegue ($vGRF \le \text{umbral}$):**
   Al perder contacto con la superficie, desaparecen las fuerzas externas:
   $$GRF_x = 0, \quad vGRF = 0 \implies F_{x1} = 0, \quad F_{z1} = 0, \quad T_1 = 0$$

---

#### Nivel 2: Pierna y Articulación de la Rodilla
Se deriva la posición del centro de masa de la pierna respecto al origen para obtener sus aceleraciones lineales ($\ddot{x}_2, \ddot{z}_2$):

$$\ddot{x}_2 = -r_1 (\cos\theta_1 \omega_1^2 + \sin\theta_1 \alpha_1) - r_2 (\cos\theta_2 \omega_2^2 + \sin\theta_2 \alpha_2)$$
$$\ddot{z}_2 = -r_1 (\sin\theta_1 \omega_1^2 - \cos\theta_1 \alpha_1) - r_2 (\sin\theta_2 \omega_2^2 - \cos\theta_2 \alpha_2)$$

Aplicando el equilibrio de fuerzas y momentos sobre el segmento:

$$F_{x2} = F_{x1} - m_2 \ddot{x}_2$$
$$F_{z2} = F_{z1} - m_2 g - m_2 \ddot{z}_2$$
$$T_2 = T_1 + F_{x1} r_1 \cos\theta_1 + F_{z1} r_1 \sin\theta_1 - F_{z2} d_2 \sin\theta_1 + F_{x2} d_2 \cos\theta_1 - I_2 \alpha_2$$

---

#### Nivel 3: Muslo y Articulación de la Cadera (Fin de Cadena)
Se calcula la aceleración lineal del centro de masa del muslo ($\ddot{x}_3, \ddot{z}_3$) propagando la cinemática desde el tobillo y la rodilla:

$$\ddot{x}_3 = -l_1 \cos\theta_1 \omega_1^2 - l_1 \sin\theta_1 \alpha_1 - l_2 \cos\theta_2 \omega_2^2 - l_2 \sin\theta_2 \alpha_2 - r_3 (\cos\theta_3 \omega_3^2 + \sin\theta_3 \alpha_3)$$
$$\ddot{z}_3 = -l_1 \sin\theta_1 \omega_1^2 + l_1 \cos\theta_1 \alpha_1 - l_2 \sin\theta_2 \omega_2^2 + l_2 \cos\theta_2 \alpha_2 - r_3 (\sin\theta_3 \omega_3^2 - \cos\theta_3 \alpha_3)$$

Al cerrar la cadena cinemática en la cadera (sin incluir el tronco), se obtienen las fuerzas y el torque neto ejercidos sobre la articulación coxofemoral:

$$F_{x3} = F_{x2} - m_3 \ddot{x}_3$$
$$F_{z3} = F_{z2} - m_3 g - m_3 \ddot{z}_3$$
$$T_3 = T_2 + F_{x2}(l_1\cos\theta_1 - l_2\cos\theta_2 + r_3\cos\theta_3) - F_{z2}(l_1\sin\theta_1 - l_2\sin\theta_2 + r_3\sin\theta_3) - I_3\alpha_3$$

---

### 4. Flujo Algorítmico Computacional

El algoritmo implementado sigue una estructura secuencial discreta evaluada instante por instante ($i = 1, 2, \dots, N$):

1. **Ingesta y Preprocesamiento:**
   * Lectura tabular de series temporales cinemáticas ($\theta, \omega, \alpha$) y cinéticas ($GRF$).
   * Inicialización de parámetros antropométricos escalados a la estatura y masa del sujeto.
2. **Preasignación de Memoria:**
   * Creación de vectores columna vacíos de tamaño $N \times 1$ para optimizar el tiempo de ejecución.
3. **Iteración Temporal (Bucle Principal):**
   * *Paso 3.1 (Detección de Evento):* Evaluación condicional sobre $vGRF(i)$ para discriminar entre fase de impulso/apoyo y fase de vuelo.
   * *Paso 3.2 (Resolución Distal):* Cálculo de reacciones en el tobillo ($F_{x1}, F_{z1}, T_1$).
   * *Paso 3.3 (Propagación Cinemática-Dinámica):* Sustitución de variables en las ecuaciones de aceleración de CoM y resolución de fuerzas/torques en rodilla ($F_{x2}, F_{z2}, T_2$) y cadera ($F_{x3}, F_{z3}, T_3$).
4. **Postprocesamiento y Visualización:**
   * Generación de curvas temporales de torques y fuerzas articulares para identificar picos de carga mecánica antes y después del despegue.
