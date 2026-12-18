import os
from pathlib import Path
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parents[3]
load_dotenv(BASE_DIR / ".env")


def resolve_path(value: str) -> Path:
    path = Path(value).expanduser()
    if not path.is_absolute():
        path = BASE_DIR / path
    return path.resolve()

class Settings:
    APP_NAME = os.getenv(
        "APP_NAME",
        "Open 3D Render Server"
    )

    APP_ENV = os.getenv("APP_ENV", "development")

    API_HOST = os.getenv("API_HOST", "127.0.0.1")

    API_PORT = int(os.getenv("API_PORT", "8080"))

    STORAGE_PATH = resolve_path(
        os.getenv("STORAGE_PATH", "storage")
    )

    MAX_UPLOAD_SIZE_MB = int(
        os.getenv("MAX_UPLOAD_SIZE_MB", "500")
    )

    BLENDER_EXECUTABLE = os.getenv("BLENDER_EXECUTABLE", "")
    C4D_EXECUTABLE: str = os.getenv("C4D_EXECUTABLE", "")
    MAYA_EXECUTABLE: str = os.getenv("MAYA_EXECUTABLE", "")
    AFTER_EFFECTS_EXECUTABLE: str = os.getenv("AFTER_EFFECTS_EXECUTABLE", "")
    FFMPEG_EXECUTABLE: str = os.getenv("FFMPEG_EXECUTABLE", "")

    # auto|on|off. auto = activa persistent_data en vídeo+Cycles.
    BLENDER_PERSISTENT_DATA = os.getenv(
        "BLENDER_PERSISTENT_DATA", "auto"
    ).strip().lower()

    # direct|sequence_mux|auto. auto = secuencia+mux si hay ffmpeg, si no direct.
    BLENDER_VIDEO_OUTPUT_MODE = os.getenv(
        "BLENDER_VIDEO_OUTPUT_MODE", "auto"
    ).strip().lower()
    
    # 0 o negativo = sin límite de tiempo
    RENDER_TIMEOUT_SECONDS = int(
        os.getenv("RENDER_TIMEOUT_SECONDS", "3600")
    )

    # Días que se conservan los trabajos terminados (completados/fallidos)
    # antes de que la limpieza automática borre sus ficheros.
    RETENTION_DAYS = int(
        os.getenv("RETENTION_DAYS", "15")
    )

    DATABASE_PATH = STORAGE_PATH / "jobs.db"
    
    JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY", "")

    JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

    ACCESS_TOKEN_EXPIRE_MINUTES = int(
        os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30")
    )

settings = Settings()

for directory in (
    settings.STORAGE_PATH,
    settings.STORAGE_PATH / "uploads",
    settings.STORAGE_PATH / "renders",
    settings.STORAGE_PATH / "logs",
):
    directory.mkdir(parents=True, exist_ok=True)
