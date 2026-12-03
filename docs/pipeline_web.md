# Pipeline web (`saque_web`): una cámara, sin marcadores

Pipeline **paralelo** al del protocolo, pensado para analizar videos que suban usuarios en la página
web. El pipeline del protocolo (`saque`, `config/pipeline.yaml`) no cambia: `saque_web` solo importa
sus funciones (lectura de video, MediaPipe, QC, filtrado, cinemática, eventos, secuencia y
privacidad) y tiene sus propios parámetros en `src/saque_web/settings.py`.

## Uso

```bash
uv run saque-web analizar video.mp4 --estatura 1.64 --masa 58 --mano der --salida resultados/ [--video-control]
```

Desde Python, para un worker (Modal, Cloud Run, etc.):

```python
from saque_web import analizar
res = analizar("video.mp4", estatura_m=1.64, masa_kg=58, mano="der", salida="out/")
```

`analizar` lanza `VideoNoValido` con un mensaje para el usuario si el video no sirve.

## Diferencias con el protocolo

| | Protocolo (`saque`) | Web (`saque_web`) |
|---|---|---|
| Cámaras | Dos (posterior y lateral), sincronizadas | Una, de perfil |
| Marcadores | Estampas + MediaPipe | Solo MediaPipe (modelo *full*) |
| Escala | Vara de 1 m + altura de cámara | Estatura del usuario (nariz → pie = 0.92 · estatura) |
| Saques | Exactamente 5 | Los que haya (prominencia de la muñeca ≥ 0.25 · estatura) |
| Impacto | Fin de la caída de la pelota | Altura máx. de la muñeca + 40 ms |
| Filtro | Winter 4–20 Hz | Winter 4–12 Hz (y ≤ 0.4 · fps) |
| Confianza de ángulos | Por estampa | Sin estampas: todo es confianza baja en el aire |
| Kinovea, dinámica inversa, fatiga | Sí | No |
| Privacidad | Cara pixelada en figuras y videos | Igual (`--video-control`) |

**Controles del video:** duración ≤ 120 s; ≥ 25 fps (aviso si < 100 fps); persona detectada en ≥ 60 %
de los fotogramas; cuerpo completo visible y con tamaño suficiente; aviso si la cámara no está de
perfil (ancho de caderas / tronco > 0.45).

**Salida (`resultados.json`):** `sujeto`, `calidad` (fps, fracción detectada, relación caderas/tronco,
px por m), `n_saques`, `resumen` (media, DE, n), `saques[]` (impacto, fases, métricas y secuencia con
los picos en ms), `literatura`, `avisos`, `limitaciones` y `filtros`.

## Validación con los videos del protocolo

Se corrió `procesar_pose` sobre la pose de MediaPipe del video posterior (la misma que usa el
protocolo, pero sin estampas, sin vara y sin pelota), con estatura 1.64 m y masa 58 kg:

| Métrica | Web | Protocolo | Lectura |
|---|---|---|---|
| Saques detectados | 5 | 5 | Igual |
| Impacto | ±23 ms del protocolo | fin de la caída de la pelota | Bueno (≈ 2–3 fotogramas) |
| Flexión máx. de rodilla | 78.0 ± 1.9° | 75.3 ± 1.2° | +2.7°: aceptable |
| Flexión de codo en el impacto | 32.0 ± 18.0° | 17.2 ± 6.4° | Mala: MediaPipe pierde el brazo en el impacto |
| Rapidez pico de la muñeca | 6.1 ± 0.4 m/s | 7.6 ± 2.2 m/s | −20 % (el protocolo incluye el artefacto de S1) |
| ω de extensión de rodilla | 7.5 ± 0.5 rad/s | 9.6 ± 0.6 rad/s | −22 % |
| Altura de contacto | 1.77 ± 0.08 m | 2.13 ± 0.04 m | −17 %: el landmark de la muñeca se queda corto |
| Desfase rodilla → muñeca | 70 ± 18 ms | 100 ± 10 ms | −30 % |
| τ de Kendall | 0.58 ± 0.21 | 0.86 ± 0.05 | La cadera de MediaPipe adelanta su pico |

**Lectura:** sin estampas, la flexión de rodilla en el trofeo y la detección de saques e impactos son
confiables. Los valores del brazo cerca del impacto, las rapideces y la secuencia no lo son: no deben
presentarse en la web como comparables a los del protocolo, sino como orientativos, con sus avisos.

## Pendiente

- Calibrar el desfase sistemático de MediaPipe (rodilla, rapideces) con más videos con estampas.
- Validar con otros jugadores, cámaras de celular comunes (30–60 fps) y otras canchas.
- Empaquetar en un contenedor (ffmpeg + MediaPipe) y conectarlo a la página (paso 3: subida y cola de trabajos).
