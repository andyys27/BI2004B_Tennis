"""Pipeline paralelo para la página web: análisis de videos subidos por usuarios.

Es independiente del pipeline del protocolo (`saque`), que se queda exactamente como está (dos
cámaras, estampas, vara de calibración, Kinovea). Este paquete solo *importa* funciones de `saque`
(lectura de video, MediaPipe, filtrado, cinemática, eventos, secuencia, privacidad); no modifica
ninguna ni lee `config/pipeline.yaml`.

Diferencias con el protocolo:
  - una sola cámara, de perfil (plano sagital);
  - sin estampas: solo landmarks de MediaPipe (confianza menor, sobre todo en el aire);
  - escala a partir de la estatura que da el usuario (no hay vara ni altura de cámara);
  - número de saques libre; impacto = máximo de rapidez de la muñeca (no se sigue la pelota);
  - sin Kinovea, sin dinámica inversa ni fatiga.

Uso:
    saque-web analizar video.mp4 --estatura 1.64 --masa 58 --mano der --salida resultados/
"""
from .analyze import analizar

__all__ = ["analizar"]
