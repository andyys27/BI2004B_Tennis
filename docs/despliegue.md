# Guía de despliegue

La plataforma tiene dos partes que se publican por separado:

| Parte | Carpeta | Dónde se publica | Qué hace |
|---|---|---|---|
| Página | `web/` | Vercel (gratis) | Resultados del estudio, formulario `/analiza`, `/historial` |
| Servicio de análisis | `worker/` | Modal (cobra por uso de CPU) | Recibe videos, corre `saque_web` y devuelve resultados |

Orden: primero Modal (para tener su URL), después Vercel, y al final volver a desplegar Modal con el
dominio de Vercel para restringir CORS.

## 0. Antes de empezar

- El código debe estar en GitHub (Vercel despliega desde ahí).
- Corre las pruebas y compila la página localmente:
  ```bash
  .venv/bin/python -m pytest -q
  cd web && npm install && npm run build     # debe listar /, /analiza y /historial
  ```

## 1. Servicio de análisis en Modal

1. Crea una cuenta en <https://modal.com> e instala el cliente en el entorno del proyecto:
   ```bash
   uv pip install modal --python .venv/bin/python
   .venv/bin/modal setup                      # abre el navegador para iniciar sesión
   ```
2. Elige uno o varios códigos de invitación (cualquier texto, separados por coma) y despliega desde la
   raíz del repo:
   ```bash
   CODIGOS=tu-codigo .venv/bin/modal deploy worker/modal_app.py
   ```
   La primera vez tarda unos minutos (construye la imagen con MediaPipe y descarga el modelo).
   Al final imprime la URL de la API, del tipo `https://<usuario>--saque-web-api.modal.run`.
3. Comprueba que responde:
   ```bash
   curl https://<usuario>--saque-web-api.modal.run/config
   # {"requiere_codigo":true,"max_mb":300,"limite_dia":5}
   ```

## 2. Página en Vercel

1. En <https://vercel.com>, **Add New → Project** e importa el repositorio de GitHub.
2. Configuración del proyecto:

   | Campo | Valor |
   |---|---|
   | Root Directory | `web` |
   | Framework Preset | Next.js |
   | Build Command | `npm run build` (por omisión) |
   | Output Directory | por omisión (`out`, exportación estática) |

3. En **Environment Variables** agrega:

   | Variable | Valor |
   |---|---|
   | `NEXT_PUBLIC_WORKER_URL` | la URL de Modal del paso 1, sin `/` al final |

4. **Deploy.** Vercel te da un dominio, por ejemplo `https://saque-kick.vercel.app`.

> Los datos del estudio (`web/public/data`, figuras y videos) ya están en el repo. Si cambias los
> resultados del protocolo, corre `npm run sync` dentro de `web/` y haz commit antes de desplegar.

## 3. Restringir el servicio al dominio de la página

Vuelve a desplegar Modal con el dominio de Vercel, para que solo esa página pueda usar la API:

```bash
ALLOWED_ORIGINS=https://saque-kick.vercel.app CODIGOS=tu-codigo .venv/bin/modal deploy worker/modal_app.py
```

Las variables quedan fijas en cada despliegue: si cambias los códigos, vuelve a desplegar con ambas.

## 4. Prueba completa

1. Abre la página: deben funcionar las pestañas de secuencia, por saque y galería.
2. En `/analiza`, sube un clip corto (10–15 s, de perfil) con el código de acceso y un nombre de jugador.
3. Revisa que:
   - el estado avance `en_cola → procesando → listo` (≈ 1–3 min para un clip corto);
   - el video de control tenga la **cara pixelada**;
   - la sesión aparezca en `/historial`.
4. Prueba un error: un código incorrecto debe dar "Código de acceso no válido".

## Costos y mantenimiento

- **Vercel:** el plan Hobby es gratis para un proyecto académico.
- **Modal:** cobra por segundo de CPU (4 CPU por análisis, ≈ 1–15 min según la duración del video). Revisa
  el consumo en el panel de Modal. Los límites diarios (5 por conexión, 30 por código, 150 en total)
  están en `worker/modal_app.py`.
- Los resultados se borran solos a los 7 días; los videos originales, al terminar cada análisis.
- Para apagar el servicio: `.venv/bin/modal app stop saque-web`. La página seguirá mostrando los
  resultados del estudio; `/analiza` dará error al subir.

## Problemas comunes

| Síntoma | Causa probable |
|---|---|
| `/analiza` muestra un aviso en vez del formulario | Falta `NEXT_PUBLIC_WORKER_URL` en Vercel (hay que volver a desplegar tras agregarla) |
| Error de red / CORS al subir | `ALLOWED_ORIGINS` no coincide exactamente con el dominio (con `https://`, sin `/` final) |
| Las pestañas no responden | Se abrió `out/index.html` como archivo; usa `npm run dev` o el sitio publicado |
| "Se alcanzó el límite" | Límites diarios del servicio; se reinician a las 00:00 UTC |
