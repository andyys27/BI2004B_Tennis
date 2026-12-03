# Página web de resultados (`web/`)

Sitio estático en Next.js que muestra los resultados del pipeline del protocolo (`saque`):
resultados principales, criterios de éxito, comparación con la literatura, secuencia próximo-distal
interactiva, ángulos por evento, métricas y video de cada saque, validación con Kinovea y la
galería de figuras.

## Actualizar los datos

Los datos salen de `reports/`. Después de correr el pipeline:

```bash
uv run saque run --stages kinematics serves analysis report   # desde la raíz del repo
python web/scripts/sync_data.py                                # copia a web/public/data/
.venv/bin/python web/scripts/hero_image.py                    # foto de portada (cara pixelada)
```

`web/public/data/` se versiona: Vercel no corre el pipeline, solo publica lo que está ahí.

> **Privacidad (protocolo y comité de ética):** todas las figuras con fotogramas reales y todos los
> videos se generan con la cara de la tenista pixelada (`src/saque/video/privacy.py`). Antes de
> publicar, revisa que `public/data/` solo contenga material generado con esa versión del pipeline.

## Desarrollo local

```bash
cd web
npm install
npm run dev        # http://localhost:3000
npm run build      # export estático en web/out/
```

## Despliegue en Vercel

1. Importa el repositorio en Vercel.
2. En **Root Directory** elige `web`.
3. Framework: Next.js (se detecta solo). No hace falta configurar nada más: `next.config.mjs` ya
   pide un export estático.

## Estructura

```
app/page.tsx            página completa (lee los datos en el build)
app/globals.css         estilos
components/             Literatura, Secuencia, PorSaque y Galeria (interactivos)
lib/data.ts             tipos y lectura de public/data/*.json
lib/format.ts           nombres de métricas y formato de números
scripts/sync_data.py    copia resultados, tablas derivadas, figuras y videos desde reports/
public/data/            datos publicados
```

## Análisis de videos subidos (`/analiza`)

La página `/analiza` sube el video al servicio de `worker/` (Modal), que corre el pipeline web
`saque_web` (una cámara, sin marcadores; separado del pipeline del protocolo) y muestra los resultados.
Configura en Vercel la variable `NEXT_PUBLIC_WORKER_URL` con la URL del servicio; sin ella, la página
muestra un aviso. Ver `worker/README.md`.

**Importante:** abre la página con `npm run dev` o desde Vercel. Si abres `out/index.html` con doble
clic (`file://`), el navegador no carga el JavaScript y no funcionan los selectores (galería, saques,
secuencia) ni el formulario.

## Historial (`/historial`)

Cada análisis terminado en `/analiza` se guarda en el navegador (`localStorage`, clave
`saque-historial-v1`) con el nombre del jugador que se escriba. `/historial` compara las sesiones de
cada jugador (medias por métrica y tendencia), permite borrarlas y exportarlas a JSON. Nada de esto se
sube al servidor: otro navegador o dispositivo no ve el historial.
