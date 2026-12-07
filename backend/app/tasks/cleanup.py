import logging
import os
import sys
import time

from app.core.config import settings
from app.services import cleanup, job_manager


LOCK_PATH = settings.STORAGE_PATH / "logs" / "cleanup.lock"
LOCK_STALE_SECONDS = 6 * 60 * 60


def configure_logging():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(message)s",
        handlers=[
            logging.StreamHandler(sys.stdout),
            logging.FileHandler(
                settings.STORAGE_PATH / "logs" / "cleanup.log",
                encoding="utf-8"
            ),
        ],
    )


def acquire_lock() -> bool:
    if LOCK_PATH.exists():
        age = time.time() - LOCK_PATH.stat().st_mtime

        if age < LOCK_STALE_SECONDS:
            return False

        LOCK_PATH.unlink(missing_ok=True)

    try:
        with LOCK_PATH.open("x", encoding="utf-8") as lock:
            lock.write(str(os.getpid()))
        return True
    except FileExistsError:
        return False


def main() -> int:
    configure_logging()
    logger = logging.getLogger(__name__)

    if not acquire_lock():
        logger.info("Ya hay una limpieza en curso; se omite esta ejecución.")
        return 0

    try:
        job_manager.initialize_database()

        logger.info(
            "Iniciando limpieza (retención: %s días)",
            settings.RETENTION_DAYS
        )

        purged = cleanup.purge_expired_jobs(settings.RETENTION_DAYS)
        orphans = cleanup.remove_orphan_files(settings.RETENTION_DAYS)

        logger.info(
            "Limpieza completada: %s trabajos y %s ficheros huérfanos",
            purged,
            orphans
        )

        return 0

    except Exception:
        logger.exception("Error durante la limpieza")
        return 1

    finally:
        LOCK_PATH.unlink(missing_ok=True)


if __name__ == "__main__":
    raise SystemExit(main())
