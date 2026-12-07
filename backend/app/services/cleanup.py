import logging
import shutil

from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.core.config import settings
from app.services import job_manager


logger = logging.getLogger(__name__)

LOGS_DIR = settings.STORAGE_PATH / "logs"


def remove_job_files(job: dict):
    """Borra de disco los ficheros asociados a un trabajo."""

    project_path = job.get("project_path")
    result_path = job.get("result_path")

    files = [LOGS_DIR / f"{job['id']}.log"]

    if project_path:
        files.append(Path(project_path))

    if result_path:
        files.append(Path(result_path))

    for file_path in files:
        try:
            if file_path.is_file():
                file_path.unlink()
        except Exception as exc:
            logger.warning(
                "No se pudo eliminar el archivo %s: %s",
                file_path,
                exc
            )

    if project_path:
        upload_dir = Path(project_path).parent
        try:
            if upload_dir.is_dir():
                shutil.rmtree(upload_dir, ignore_errors=False)
        except Exception as exc:
            logger.warning(
                "No se pudo eliminar la carpeta %s: %s",
                upload_dir,
                exc
            )


def purge_job(job: dict):
    """Elimina un trabajo de la base de datos y sus ficheros."""

    job_manager.delete_job(job["id"])
    remove_job_files(job)


def purge_expired_jobs(retention_days: int) -> int:
    """Borra los trabajos terminados hace más de ``retention_days`` días.

    Se usa ``completed_at`` cuando existe; para trabajos antiguos o fallidos
    se toma ``created_at`` como referencia.
    """

    cutoff = (
        datetime.now(timezone.utc) - timedelta(days=retention_days)
    ).isoformat()

    with job_manager.get_connection() as db:
        rows = db.execute("""
            SELECT * FROM jobs
            WHERE status IN ('completed', 'failed')
              AND COALESCE(completed_at, created_at) < ?
        """, (cutoff,)).fetchall()

    purged = 0

    for row in rows:
        purge_job(dict(row))
        purged += 1

    return purged


def _remove_old_entries(directory: Path, keep, cutoff_ts: float) -> int:
    removed = 0

    if not directory.is_dir():
        return removed

    for entry in directory.iterdir():
        if entry.name in keep:
            continue

        try:
            if entry.stat().st_mtime >= cutoff_ts:
                continue

            if entry.is_dir():
                shutil.rmtree(entry)
            else:
                entry.unlink()

            removed += 1
        except Exception as exc:
            logger.warning(
                "No se pudo eliminar %s: %s",
                entry,
                exc
            )

    return removed


def remove_orphan_files(retention_days: int) -> int:
    """Borra ficheros antiguos que no pertenecen a ningún trabajo."""

    jobs = job_manager.list_jobs()

    valid_job_ids = {job["id"] for job in jobs}

    valid_results = {
        Path(job["result_path"]).name
        for job in jobs
        if job.get("result_path")
    }

    valid_logs = {f"{job_id}.log" for job_id in valid_job_ids}
    valid_logs.add("cleanup.log")

    cutoff_ts = (
        datetime.now(timezone.utc) - timedelta(days=retention_days)
    ).timestamp()

    return sum((
        _remove_old_entries(
            settings.STORAGE_PATH / "uploads",
            valid_job_ids,
            cutoff_ts
        ),
        _remove_old_entries(
            settings.STORAGE_PATH / "renders",
            valid_results,
            cutoff_ts
        ),
        _remove_old_entries(
            LOGS_DIR,
            valid_logs,
            cutoff_ts
        ),
    ))
