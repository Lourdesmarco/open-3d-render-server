
import sqlite3
import uuid

from datetime import datetime, timezone
from pathlib import Path

from app.core.config import settings

from contextlib import contextmanager

@contextmanager
def get_connection():
    connection = sqlite3.connect(
        str(settings.DATABASE_PATH),
        timeout=30
    )
    connection.row_factory = sqlite3.Row

    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()



def initialize_database():
    with get_connection() as db:
        db.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                filename TEXT NOT NULL,
                status TEXT NOT NULL,
                created_at TEXT NOT NULL,
                project_path TEXT NOT NULL,
                result_path TEXT,
                error TEXT,
                worker_id TEXT,
                render_type TEXT DEFAULT '2d',
                progress INTEGER DEFAULT 0,
                completed_at TEXT
            )
        """)
        columns = {
            row["name"]
            for row in db.execute("PRAGMA table_info(jobs)").fetchall()
        }

        if "worker_id" not in columns:
            db.execute("ALTER TABLE jobs ADD COLUMN worker_id TEXT")

        if "owner_id" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN owner_id TEXT"
            )
        if "progress" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN progress INTEGER DEFAULT 0"
            )
            # Los trabajos ya finalizados deben mostrarse al 100%.
            db.execute(
                "UPDATE jobs SET progress = 100 WHERE status = 'completed'"
            )

        if "completed_at" not in columns:
            db.execute(
                "ALTER TABLE jobs ADD COLUMN completed_at TEXT"
            )
            # Para los trabajos antiguos usamos created_at como referencia.
            db.execute(
                "UPDATE jobs SET completed_at = created_at "
                "WHERE status = 'completed' AND completed_at IS NULL"
            )
        # Migración automática si la tabla ya existía de antes sin esta columna
        try:
            db.execute("ALTER TABLE jobs ADD COLUMN render_type TEXT DEFAULT '2d'")
            db.commit()
        except Exception:
            # Si la columna ya existía, SQLite lanzará una excepción que simplemente ignoramos
            pass

        db.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_owner
            ON jobs(owner_id)
        """)

        db.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id TEXT PRIMARY KEY,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'student',
                active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL
            )
        """)

def create_job(
    filename: str, 
    project_path: Path, 
    owner_id: str, 
    render_type: str = "2d"):

    job_id = uuid.uuid4().hex

    created_at = datetime.now(
        timezone.utc
    ).isoformat()

    ext = ".mp4" if render_type == "video" else ".png"
    renders_dir = settings.STORAGE_PATH / "renders"
    renders_dir.mkdir(parents=True, exist_ok=True)
    expected_result_path = str(renders_dir / f"render_{job_id}{ext}")

    with get_connection() as db:
        db.execute("""
            INSERT INTO jobs (
                id,
                filename,
                status,
                created_at,
                project_path,
                owner_id,
                render_type,
                result_path,
                progress
            )
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            job_id,
            filename,
            "queued",
            created_at,
            str(project_path),
            owner_id,
            render_type,
            expected_result_path,
            0
        ))

    return get_job(job_id)


def get_job(job_id: str):
    with get_connection() as db:
        row = db.execute(
            "SELECT * FROM jobs WHERE id = ?",
            (job_id,)
        ).fetchone()

    return dict(row) if row else None


def list_jobs(owner_id=None):
    with get_connection() as db:

        if owner_id is None:
            rows = db.execute("""
                SELECT * FROM jobs
                ORDER BY created_at DESC
            """).fetchall()

        else:
            rows = db.execute("""
                SELECT * FROM jobs
                WHERE owner_id = ?
                ORDER BY created_at DESC
            """, (owner_id,)).fetchall()

    return [dict(row) for row in rows]


def update_job(job_id: str, **fields):
    allowed = {
        "status",
        "result_path",
        "error",
        "worker_id",
        "progress",
        "completed_at",
    }

    if not fields or not set(fields).issubset(allowed):
        raise ValueError("Campos de actualización no permitidos")

    assignments = ", ".join(
        f"{key} = ?" for key in fields
    )

    values = list(fields.values()) + [job_id]

    with get_connection() as db:
        cursor = db.execute(
            f"UPDATE jobs SET {assignments} WHERE id = ?",
            values
        )

    return cursor.rowcount > 0


def update_progress(job_id: str, progress: int | None):
    """Actualiza el porcentaje de un trabajo.

    ``None`` deja el progreso como indeterminado (barra animada).
    """
    if progress is not None:
        if not isinstance(progress, int) or not 0 <= progress <= 100:
            raise ValueError("Progreso no válido")
        if progress < 100:
            progress = max(1, progress)

    with get_connection() as db:
        cursor = db.execute(
            "UPDATE jobs SET progress = ? WHERE id = ?",
            (progress, job_id)
        )

    return cursor.rowcount > 0



def claim_next_job(worker_id: str):
    with get_connection() as db:
        db.execute("BEGIN IMMEDIATE")

        row = db.execute("""
            SELECT * FROM jobs
            WHERE status = 'queued'
            ORDER BY created_at ASC
            LIMIT 1
        """).fetchone()

        if row is None:
            return None

        job_id = row["id"]

        db.execute("""
            UPDATE jobs
            SET status = 'processing',
                worker_id = ?,
                progress = NULL
            WHERE id = ?
              AND status = 'queued'
        """, (worker_id, job_id))

        updated = db.execute(
            "SELECT * FROM jobs WHERE id = ?",
            (job_id,)
        ).fetchone()

        return dict(updated)



def delete_job(job_id: str):
    with get_connection() as db: 
        job = get_job(job_id)
        if job:
            db.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
            db.commit()
    return job



def finish_job(job_id: str, result_path: Path):
    update_job(
        job_id,
        status="completed",
        result_path=str(result_path),
        error=None,
        progress=100,
        completed_at=datetime.now(timezone.utc).isoformat(),
    )



def fail_job(job_id: str, error: str):
    update_job(
        job_id,
        status="failed",
        error=error[-4000:]
    )

