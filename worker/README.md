# Servicio de análisis (Modal)

Recibe los videos que suben los usuarios desde `web/app/analiza`, los analiza con el pipeline web
(`src/saque_web`, una cámara y sin marcadores) y devuelve los resultados. El pipeline del protocolo
(`src/saque`) no se usa aquí como pipeline: solo se importan sus funciones.

```
navegador ──POST /trabajos (video + datos)──► Modal: api ──spawn──► Modal: procesar (MediaPipe + saque_web)
    ▲                                              │                      │
    └──────GET /trabajos/{id} cada 3 s─────────────┘◄── estado y resultados (modal.Dict) ◄┘
```

## Desplegar

1. Crea una cuenta en [modal.com](https://modal.com) e instala el cliente:
   ```bash
   uv pip install modal
   modal setup
   ```
2. Despliega desde la raíz del repo, con el dominio de la página en Vercel:
   ```bash
   ALLOWED_ORIGINS=https://tu-sitio.vercel.app modal deploy worker/modal_app.py
   ```
   Modal imprime la URL de la API (`https://<usuario>--saque-web-api.modal.run`).
3. En Vercel, agrega la variable de entorno `NEXT_PUBLIC_WORKER_URL` con esa URL y vuelve a desplegar
   la página. Sin esa variable, `/analiza` muestra un aviso en vez del formulario.

Para probar localmente sin desplegar: `modal serve worker/modal_app.py` y
`NEXT_PUBLIC_WORKER_URL=<url temporal> npm run dev` dentro de `web/`.

## Qué hace

| Paso | Detalle |
|---|---|
| Subida | `POST /trabajos`: video ≤ 300 MB, estatura, masa, mano y consentimiento obligatorio |
| Cola | `procesar.spawn(...)`: 4 CPU, 4 GB, máximo 15 min por video |
| Análisis | `saque_web.analizar`: valida el video, MediaPipe *full*, cinemática, saques, secuencia y literatura |
| Resultados | `resultados.json` y `video_control.mp4` (esqueleto, cara pixelada) en el volumen `saque-web-datos` |
| Estado | `GET /trabajos/{id}`: `en_cola` → `procesando` → `listo` o `error` (con mensaje para el usuario) |

**Tiempo:** un clip de 12 s a 120 fps (≈ 1440 fotogramas) tarda ≈ 90 s en una máquina de 12 núcleos.
Un video de 2 minutos puede tardar 10–15 minutos.

## Privacidad y ética

- Se pide consentimiento explícito (persona del video o su tutor si es menor de edad).
- El **video original se borra** en cuanto termina el análisis, con o sin error.
- El video de control se genera con la **cara pixelada** (`src/saque/video/privacy.py`).
- Los resultados y el video de control se borran a los **7 días** (`limpiar`, cada 12 h).
- Los resultados se presentan como análisis técnico con fines educativos, no como diagnóstico ni
  evaluación de riesgo de lesión.

## Costos y límites

Modal cobra por segundo de CPU. Para acotar el gasto: ajusta `MAX_MB`, `timeout` y `cpu` en
`modal_app.py`, y `LIMITES["max_duracion_s"]` en `src/saque_web/settings.py`. No hay cuentas de
usuario; el acceso se controla así:

| Control | Valor | Dónde |
|---|---|---|
| Códigos de invitación | variable `CODIGOS` al desplegar (separados por coma; vacía = acceso libre) | `CODIGOS=borregos-tenis modal deploy worker/modal_app.py` |
| Por conexión | 5 análisis/día (IP guardada solo como hash diario) | `LIMITE_DIA_IP` |
| Por código | 30 análisis/día | `LIMITE_DIA_CODIGO` |
| Total | 150 análisis/día | `LIMITE_DIA_TOTAL` |

`GET /config` le dice a la página si debe pedir código. El historial por jugador vive solo en el
navegador (`localStorage`); el nombre del jugador nunca se envía al servicio.
