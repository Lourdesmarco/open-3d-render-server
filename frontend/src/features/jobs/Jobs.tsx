import { useState, useEffect, useCallback } from 'react';
import { getJobsRequest, deleteJobRequest } from './Jobs.api';
import UploadSection from '../../components/UploadSection';
import JobsTable from '../../components/JobsTable';
import type { RenderJob } from './types';
import './Jobs.css';

export default function Jobs() {

  const [jobs, setJobs] = useState<RenderJob[]>([]);

  const fetchJobs = useCallback(async () => {
    
    try {
      const data = await getJobsRequest();
      setJobs(data);
    } catch (err) {
      console.error("Error al obtener renders:", err);
    }
  }, []);

  // Polling automático cada 3 segundos si hay trabajos pendientes o en proceso
  useEffect(() => {
    fetchJobs();

    const interval = setInterval(() => {
      const hasActive = jobs.some(j => j.status === 'queued' || j.status === 'processing');
      if (hasActive) {
        fetchJobs();
      }
    }, 3000);

    return () => clearInterval(interval);
  }, [fetchJobs, jobs]);


  const handleDeleteJob = async (jobId: string) => {
    try {
      await deleteJobRequest(jobId);
      // Actualizar la lista local filtrando el trabajo eliminado
      setJobs((prevJobs) => prevJobs.filter((job) => job.id !== jobId));
    } catch {
      alert('No se pudo eliminar el trabajo de renderizado');
    }
  };

  return (
    <div className="jobs-container">
      {/* PAGE INTRODUCTION */}
      <section className="dashboard-intro">
        <div>
          <p className="dashboard-eyebrow">
            ESPACIO DE TRABAJO / 003
          </p>

          <h1>
            Tus trabajos 
            <br />
            de render<span>.</span>
          </h1>

          <p className="dashboard-subtitle">
            Sube nuevos trabajos y visualiza o descarga
            los renders ya procesados.
          </p>
        </div>

        <div className="dashboard-date">
          <span>OPEN 3D RENDER</span>
          <span>ÁREA DE USUARIO</span>
        </div>
      </section>
      
      <UploadSection onUploaded={fetchJobs} />

      <section className="jobs-list-section">
        <h2>Historial de Renders</h2>
        <JobsTable jobs={jobs} onDelete={handleDeleteJob} />
      </section>
    </div>
  );
}