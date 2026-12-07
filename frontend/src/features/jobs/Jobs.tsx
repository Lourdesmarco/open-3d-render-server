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

  const hasActiveJobs = jobs.some(
    (job) => job.status === 'queued' || job.status === 'processing'
  );

  useEffect(() => {
    async function loadInitialJobs() {
      try {
        const data = await getJobsRequest();
        setJobs(data);
      } catch (err) {
        console.error('Error al obtener renders:', err);
      }
    }

    void loadInitialJobs();
  }, []);

  // Polling automático cada 2 segundos mientras haya trabajos activos
  useEffect(() => {
    if (!hasActiveJobs) return;

    const interval = setInterval(() => {
      void fetchJobs();
    }, 2000);

    return () => clearInterval(interval);
  }, [hasActiveJobs, fetchJobs]);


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

        {jobs.length === 0 ? (
          <p className="empty-message">Aún no hay trabajos de render creados.</p>
        ) : (
          <JobsTable jobs={jobs} onDelete={handleDeleteJob} />
        )}


        
      </section>
    </div>
  );
}