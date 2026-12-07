import {
  Download,
  RefreshCw,
  AlertCircle,
  CheckCircle2,
  Clock3,
  Image,
  Film,
  Trash2,
} from 'lucide-react';
import { downloadRenderJob } from '../features/jobs/Jobs.api';
import type { RenderJob } from '../features/jobs/types';
import '../features/jobs/Jobs.css';

type JobsTableProps = {
  jobs: RenderJob[];
  onDelete: (jobId: string) => void | Promise<void>;
};

function getJobProgress(job: RenderJob): number | null {
  if (job.status === 'completed') {
    return 100;
  }

  if (typeof job.progress === 'number') {
    return Math.min(100, Math.max(0, job.progress));
  }

  switch (job.status) {
    case 'queued':
    case 'failed':
      return 0;
    case 'processing':
      return null;
    default:
      return 0;
  }
}

export default function JobsTable({ jobs, onDelete }: JobsTableProps) {
  const handleDelete = (jobId: string) => {
    if (!confirm('¿Estás seguro de que deseas eliminar este trabajo?')) return;

    void onDelete(jobId);
  };

  return (
    <div className="jobs-table">
      <div className="jobs-table-header">
        <span>ARCHIVO</span>
        <span>TIPO</span>
        <span>ESTADO</span>
        <span>PROGRESO</span>
        <span>FECHA</span>
        <span>ACCIONES</span>
      </div>

      {jobs.map((job) => {
        const progress = getJobProgress(job);

        return (
          <div className="job-row" key={job.id}>
            <span className="job-name">{job.filename}</span>
            <span className="job-type">
              {job.render_type === 'video' ? (
                <span className="badge badge-video">
                  <Film size={12} /> Vídeo
                </span>
              ) : (
                <span className="badge badge-2d">
                  <Image size={12} /> Imagen
                </span>
              )}
            </span>
            <span className={`job-status ${job.status}`}>
              {job.status === 'processing' && <RefreshCw size={14} className="spin" />}
              {job.status === 'queued' && <Clock3 size={14} />}
              {job.status === 'completed' && <CheckCircle2 size={14} />}
              {job.status === 'failed' && <AlertCircle size={14} />}
              {job.status}
            </span>
            <span className="job-progress">
              <span
                className={`progress-track${progress === null ? ' is-indeterminate' : ''}`}
                role="progressbar"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={progress ?? undefined}
              >
                <span
                  className={`progress-value ${job.status}`}
                  style={progress === null ? undefined : { width: `${progress}%` }}
                />
              </span>
              <span className="progress-label">
                {progress === null ? '···' : `${progress}%`}
              </span>
            </span>
            <span className="job-date">{new Date(job.created_at).toLocaleString()}</span>
            <span className="job-actions">
              {job.result_available && (
                <button
                  type="button"
                  className="btn-action"
                  onClick={() => downloadRenderJob(job.id, job.filename)}
                >
                  <Download size={16} /> Descargar
                </button>
              )}
              {job.error && <span className="error-text" title={job.error}>Ver error</span>}
              <button
                type="button"
                className="btn-action btn-delete"
                onClick={() => handleDelete(job.id)}
                title="Eliminar trabajo"
              >
                <Trash2 size={16} />
              </button>
            </span>
          </div>
        );
      })}
    </div>
  );
}
