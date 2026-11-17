import { useState, type ChangeEvent, type FormEvent } from 'react';
import { Upload, Settings, Image, Film } from 'lucide-react';
import { uploadJobRequest } from '../features/jobs/Jobs.api';

// Formatos soportados por nuestra arquitectura modular
const SUPPORTED_EXTENSIONS = ['.blend', '.c4d', '.ma', '.mb', '.aep'];
const ACCEPT_ATTRIBUTE = SUPPORTED_EXTENSIONS.join(',');

const getEngineName = (extension: string): string => {
  switch (extension.toLowerCase()) {
    case '.blend': return 'Blender Render Engine';
    case '.c4d': return 'Cinema 4D Commandline Engine';
    case '.ma':
    case '.mb': return 'Autodesk Maya (Arnold Engine)';
    case '.aep': return 'Adobe After Effects (aerender)';
    default: return 'Motor Desconocido';
  }
};

type UploadSectionProps = {
  onUploaded: () => void;
};

export default function UploadSection({ onUploaded }: UploadSectionProps) {
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [detectedEngine, setDetectedEngine] = useState<string | null>(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [renderType, setRenderType] = useState<'2d' | 'video'>('2d');

  const handleFileChange = (e: ChangeEvent<HTMLInputElement>) => {
    setFileError(null);
    const file = e.target.files?.[0];

    if (!file) {
      setSelectedFile(null);
      setDetectedEngine(null);
      return;
    }

    const ext = '.' + file.name.split('.').pop()?.toLowerCase();

    if (!SUPPORTED_EXTENSIONS.includes(ext)) {
      setFileError(`Formato no soportado (${ext}). Formatos válidos: ${SUPPORTED_EXTENSIONS.join(', ')}`);
      setSelectedFile(null);
      setDetectedEngine(null);
      e.target.value = ''; // Reset input
      return;
    }

    setSelectedFile(file);
    setDetectedEngine(getEngineName(ext));
  };

  const handleUpload = async (e: FormEvent) => {
    e.preventDefault();
    if (!selectedFile) return;

    setUploading(true);
    setError(null);

    try {
      await uploadJobRequest(selectedFile, renderType);
      setSelectedFile(null);
      onUploaded();
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Error al subir el proyecto');
    } finally {
      setUploading(false);
    }
  };

  return (
    <section className="upload-section">
      <h2>Nuevo Render (.blend, .c4d, .ma, .mb, .aep)</h2>
      <form onSubmit={handleUpload} className="upload-form">
        <input
          type="file"
          accept={ACCEPT_ATTRIBUTE}
          id="file-upload"
          onChange={handleFileChange}
          style={{ display: 'none' }}
        />
        
        <label htmlFor="file-upload" className="file-dropzone">
          <Upload size={24} />
          <span>{selectedFile ? selectedFile.name : 'Haz clic para seleccionar un archivo'}</span>
        </label>

        {fileError && <p className="error-message" style={{ color: '#ef4444', marginTop: '8px' }}>{fileError}</p>}

        {selectedFile && detectedEngine && (
          <div className="file-preview-card">
            <Settings size={16} className="engine-icon"/> 
            <strong>Motor asignado:</strong> {detectedEngine}
          </div>
        )}

        {/* SELECTOR DE TIPO DE RENDER */}
        <div className="render-type-selector">
          <label className="section-label">Tipo de Salida:</label>
          <div className="radio-group">
            <label className={`radio-card ${renderType === '2d' ? 'active' : ''}`}>
              <input
                type="radio"
                name="renderType"
                value="2d"
                checked={renderType === '2d'}
                onChange={() => setRenderType('2d')}
              />
              <Image size={18} />
              <span>Imagen 2D (Fija)</span>
            </label>

            <label className={`radio-card ${renderType === 'video' ? 'active' : ''}`}>
              <input
                type="radio"
                name="renderType"
                value="video"
                checked={renderType === 'video'}
                onChange={() => setRenderType('video')}
              />
              <Film size={18} />
              <span>Video / Animación</span>
            </label>
          </div>
        </div>

        <button 
          type="submit" 
          className="btn btn-primary" 
          disabled={!selectedFile || uploading}
        >
          {uploading ? 'Enviando...' : 'Enviar a renderizar'}
        </button>
      </form>
      {error && <p className="error-message">{error}</p>}
    </section>
  );
}
