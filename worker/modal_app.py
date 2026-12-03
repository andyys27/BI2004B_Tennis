"""Servicio de análisis para la página web (Modal): subida de videos, cola de trabajos y resultados.

Despliegue (desde la raíz del repo):
    modal deploy worker/modal_app.py

Variables de entorno al desplegar (opcionales):
    ALLOWED_ORIGINS   dominios permitidos (CORS), por omisión "*"
    CODIGOS           códigos de invitación separados por coma; vacía = acceso libre
    ALLOWED_ORIGINS=https://tu-sitio.vercel.app CODIGOS=borregos-tenis,otro-codigo modal deploy worker/modal_app.py

API (la usa web/app/analiza):
    GET  /config                      {"requiere_codigo", "max_mb", "limite_dia"}
    POST /trabajos                    multipart: video, estatura_m, masa_kg, mano, consentimiento=si, codigo
                                      -> {"id": ...}
    GET  /trabajos/{id}               -> {"estado": en_cola|procesando|listo|error, "mensaje", "resultados"?}
    GET  /trabajos/{id}/video         video de control (esqueleto, cara pixelada), si se generó

Privacidad: el video original se borra en cuanto termina el análisis (con o sin error). El video de
control se genera con la cara pixelada. Los resultados se guardan RETENCION_DIAS días.
"""

import os
import time
import uuid
from pathlib import Path

import modal

ROOT = Path(__file__).resolve().parents[1]
MODEL_URL = ("https://storage.googleapis.com/mediapipe-models/pose_landmarker/"
             "pose_landmarker_full/float16/latest/pose_landmarker_full.task")
MAX_MB = 300
RETENCION_DIAS = 7
# Control de acceso y de costo (paso 4). Códigos de invitación: variable CODIGOS al desplegar,
# separados por coma; vacía = sin código. Límites de análisis por día (UTC).
LIMITE_DIA_IP = 5
LIMITE_DIA_CODIGO = 30
LIMITE_DIA_TOTAL = 150

base = (
    modal.Image.debian_slim(python_version="3.11")
    .apt_install("ffmpeg", "libgl1", "libgles2", "libegl1", "libglib2.0-0", "curl")
    .pip_install("numpy", "pandas", "pyarrow", "scipy", "matplotlib", "pyyaml",
                 "mediapipe>=0.10.30,<1.0", "fastapi[standard]", "python-multipart")
    .run_commands(f"mkdir -p /models && curl -L -o /models/pose_landmarker_full.task {MODEL_URL}")
)


def _con_codigo(img: modal.Image) -> modal.Image:
    # Los archivos locales van al final (Modal no permite pasos de construcción después).
    return (img.add_local_dir(ROOT / "src" / "saque", remote_path="/root/saque")
               .add_local_dir(ROOT / "src" / "saque_web", remote_path="/root/saque_web"))


image = _con_codigo(base)

app = modal.App("saque-web")
datos = modal.Volume.from_name("saque-web-datos", create_if_missing=True)
trabajos = modal.Dict.from_name("saque-web-trabajos", create_if_missing=True)
limites = modal.Dict.from_name("saque-web-limites", create_if_missing=True)
DIR = Path("/datos")


def _set(job_id: str, **kw) -> None:
    trabajos[job_id] = {**trabajos.get(job_id, {}), **kw, "actualizado": time.time()}


@app.function(image=image, volumes={str(DIR): datos}, timeout=15 * 60, cpu=4.0, memory=4096)
def procesar(job_id: str, estatura_m: float, masa_kg: float, mano: str) -> None:
    """Corre el pipeline web sobre el video subido y guarda resultados.json y el video de control."""
    from saque_web.analyze import VideoNoValido, analizar

    datos.reload()
    carpeta = DIR / job_id
    video = carpeta / "video_original"
    _set(job_id, estado="procesando", mensaje="Detectando la pose cuadro por cuadro…")
    try:
        res = analizar(video, estatura_m, masa_kg, mano, salida=carpeta, modelo_dir="/models",
                       video_control=True)
        _set(job_id, estado="listo", mensaje="Análisis terminado.", resultados=res)
    except VideoNoValido as e:
        _set(job_id, estado="error", mensaje=str(e))
    except Exception as e:  # noqa: BLE001 - se informa al usuario sin detalles internos
        print(f"[{job_id}] error: {e!r}")
        _set(job_id, estado="error", mensaje="No se pudo analizar el video. Prueba con otro archivo.")
    finally:
        video.unlink(missing_ok=True)          # privacidad: el original no se conserva
        datos.commit()


@app.function(image=image, volumes={str(DIR): datos}, schedule=modal.Period(hours=12))
def limpiar() -> None:
    """Borra trabajos más viejos que RETENCION_DIAS."""
    import shutil
    datos.reload()
    limite = time.time() - RETENCION_DIAS * 86400
    for job_id, t in list(trabajos.items()):
        if t.get("creado", 0) < limite:
            shutil.rmtree(DIR / job_id, ignore_errors=True)
            trabajos.pop(job_id, None)
    datos.commit()


@app.function(image=_con_codigo(base.env({"ALLOWED_ORIGINS": os.environ.get("ALLOWED_ORIGINS", "*"),
                                          "CODIGOS": os.environ.get("CODIGOS", "")})),
              volumes={str(DIR): datos})
@modal.concurrent(max_inputs=20)
@modal.asgi_app()
def api():
    import datetime
    import hashlib

    from fastapi import FastAPI, File, Form, HTTPException, Request, UploadFile
    from fastapi.middleware.cors import CORSMiddleware
    from fastapi.responses import FileResponse

    web = FastAPI(title="saque-web")
    origins = [o.strip() for o in os.environ.get("ALLOWED_ORIGINS", "*").split(",") if o.strip()]
    web.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                       allow_headers=["*"])

    codigos = {c.strip() for c in os.environ.get("CODIGOS", "").split(",") if c.strip()}

    def _contar(clave: str, limite: int, mensaje: str) -> None:
        n = limites.get(clave, 0)
        if n >= limite:
            raise HTTPException(429, mensaje)
        limites[clave] = n + 1

    @web.get("/config")
    def config():
        return {"requiere_codigo": bool(codigos), "max_mb": MAX_MB, "limite_dia": LIMITE_DIA_IP}

    @web.post("/trabajos")
    async def crear(request: Request, video: UploadFile = File(...), estatura_m: float = Form(...),
                    masa_kg: float = Form(...), mano: str = Form("der"), consentimiento: str = Form(""),
                    codigo: str = Form("")):
        if codigos and codigo.strip() not in codigos:
            raise HTTPException(403, "Código de acceso no válido.")
        hoy = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%d")
        ip = (request.headers.get("x-forwarded-for") or (request.client.host if request.client else "")).split(",")[0].strip()
        ip_h = hashlib.sha256(f"{ip}:{hoy}".encode()).hexdigest()[:16]     # no se guarda la IP en claro
        _contar(f"total:{hoy}", LIMITE_DIA_TOTAL, "Se alcanzó el límite de análisis de hoy. Intenta mañana.")
        _contar(f"ip:{hoy}:{ip_h}", LIMITE_DIA_IP, f"Máximo {LIMITE_DIA_IP} análisis por día desde la misma conexión.")
        if codigos:
            _contar(f"codigo:{codigo.strip()}:{hoy}", LIMITE_DIA_CODIGO, "Este código alcanzó su límite de hoy.")
        if consentimiento != "si":
            raise HTTPException(400, "Falta el consentimiento para procesar el video.")
        if not (1.0 <= estatura_m <= 2.3 and 25 <= masa_kg <= 200 and mano in ("der", "izq")):
            raise HTTPException(400, "Revisa la estatura (m), la masa (kg) y la mano.")
        if not (video.content_type or "").startswith("video/"):
            raise HTTPException(400, "El archivo no es un video.")
        job_id = uuid.uuid4().hex
        carpeta = DIR / job_id
        carpeta.mkdir(parents=True)
        total = 0
        with open(carpeta / "video_original", "wb") as f:
            while chunk := await video.read(1 << 20):
                total += len(chunk)
                if total > MAX_MB * (1 << 20):
                    f.close()
                    import shutil
                    shutil.rmtree(carpeta, ignore_errors=True)
                    raise HTTPException(413, f"El video pesa más de {MAX_MB} MB.")
                f.write(chunk)
        datos.commit()
        trabajos[job_id] = dict(estado="en_cola", mensaje="Video recibido; en espera.", creado=time.time())
        procesar.spawn(job_id, estatura_m, masa_kg, mano)
        return {"id": job_id}

    @web.get("/trabajos/{job_id}")
    def estado(job_id: str):
        t = trabajos.get(job_id)
        if t is None:
            raise HTTPException(404, "Trabajo no encontrado (o ya se borró).")
        return {k: t.get(k) for k in ("estado", "mensaje", "resultados")}

    @web.get("/trabajos/{job_id}/video")
    def video_control(job_id: str):
        if job_id not in trabajos:
            raise HTTPException(404, "Trabajo no encontrado.")
        datos.reload()
        p = DIR / job_id / "video_control.mp4"
        if not p.is_file():
            raise HTTPException(404, "Este trabajo no tiene video de control.")
        return FileResponse(p, media_type="video/mp4")

    return web
