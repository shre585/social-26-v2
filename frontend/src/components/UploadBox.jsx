import React, { useRef, useState } from 'react';
import { AlertCircle, Link2, Loader2, Upload } from 'lucide-react';
import { uploadFile, uploadUrl } from '../services/api';

const ACCEPTED_EXTS = '.mp4,.mov,.mkv,.webm,.mp3,.wav,.m4a,.pdf,.docx,.txt,.md';

export default function UploadBox({ onUploaded }) {
  const fileInputRef = useRef(null);
  const [mode, setMode] = useState('file'); // 'file' | 'url'
  const [dragActive, setDragActive] = useState(false);
  const [urlInput, setUrlInput] = useState('');
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [error, setError] = useState('');

  const handleFile = async (file) => {
    if (!file) return;
    setError('');
    setUploading(true);
    setProgress(0);
    try {
      const res = await uploadFile(file, (pct) => setProgress(pct));
      onUploaded(res, file);
    } catch (err) {
      setError(err.message || 'Upload failed.');
    } finally {
      setUploading(false);
    }
  };

  const handleUrlSubmit = async (e) => {
    e.preventDefault();
    const cleaned = urlInput.trim();
    if (!cleaned) {
      setError('Please enter a valid http:// or https:// media URL.');
      return;
    }
    setError('');
    setUploading(true);
    try {
      const res = await uploadUrl(cleaned);
      onUploaded(res, null);
    } catch (err) {
      setError(err.message || 'URL download failed.');
    } finally {
      setUploading(false);
    }
  };

  return (
    <div style={{ marginBottom: '1.75rem' }}>
      <div style={{ display: 'flex', gap: '0.65rem', marginBottom: '1rem', flexWrap: 'wrap' }}>
        <button
          type="button"
          onClick={() => {
            setMode('file');
            setError('');
          }}
          className={`brutal-btn ${mode === 'file' ? '' : 'brutal-btn-secondary'}`}
          style={{ padding: '0.45rem 1rem', fontSize: '0.88rem' }}
        >
          <Upload size={16} />
          <span>Upload File</span>
        </button>
        <button
          type="button"
          onClick={() => {
            setMode('url');
            setError('');
          }}
          className={`brutal-btn ${mode === 'url' ? '' : 'brutal-btn-secondary'}`}
          style={{ padding: '0.45rem 1rem', fontSize: '0.88rem' }}
        >
          <Link2 size={16} />
          <span>Paste YouTube / Media URL</span>
        </button>
      </div>

      {mode === 'file' ? (
        <div
          onDragOver={(e) => {
            e.preventDefault();
            setDragActive(true);
          }}
          onDragLeave={() => setDragActive(false)}
          onDrop={(e) => {
            e.preventDefault();
            setDragActive(false);
            if (!uploading && e.dataTransfer.files?.[0]) {
              handleFile(e.dataTransfer.files[0]);
            }
          }}
          onClick={() => !uploading && fileInputRef.current?.click()}
          role="button"
          tabIndex={0}
          onKeyDown={(e) => {
            if ((e.key === 'Enter' || e.key === ' ') && !uploading) {
              fileInputRef.current?.click();
            }
          }}
          style={{
            border: '3px dashed var(--border)',
            borderRadius: '16px',
            padding: '2.25rem 1.25rem',
            textAlign: 'center',
            cursor: uploading ? 'wait' : 'pointer',
            backgroundColor: dragActive ? 'var(--color-latte)' : 'var(--surface)',
            transition: 'background-color 0.15s ease',
          }}
        >
          <input
            ref={fileInputRef}
            type="file"
            accept={ACCEPTED_EXTS}
            onChange={(e) => handleFile(e.target.files?.[0])}
            style={{ display: 'none' }}
          />
          {uploading ? (
            <div style={{ maxWidth: '340px', margin: '0 auto' }}>
              <Loader2 size={32} className="spin" style={{ marginBottom: '0.65rem', color: 'var(--color-caramel)' }} />
              <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, marginBottom: '0.45rem' }}>
                Uploading... {progress}%
              </div>
              <div
                style={{
                  height: '12px',
                  borderRadius: '9999px',
                  border: '2px solid var(--border)',
                  backgroundColor: 'var(--bg)',
                  overflow: 'hidden',
                }}
              >
                <div
                  style={{
                    width: `${progress}%`,
                    height: '100%',
                    backgroundColor: 'var(--color-caramel)',
                    transition: 'width 0.15s ease',
                  }}
                />
              </div>
            </div>
          ) : (
            <>
              <Upload size={34} style={{ color: 'var(--color-caramel)', marginBottom: '0.65rem' }} />
              <h3 style={{ fontSize: '1.15rem', fontWeight: 800, marginBottom: '0.35rem' }}>
                Drop your video, audio, or document here
              </h3>
              <p style={{ fontSize: '0.88rem', color: 'var(--text-muted)', marginBottom: '0.6rem' }}>
                Supports MP4, MOV, MKV, WebM, MP3, WAV, M4A, PDF, DOCX, TXT, MD
              </p>
              <span className="brutal-badge" style={{ fontSize: '0.78rem' }}>
                Click to browse files
              </span>
            </>
          )}
        </div>
      ) : (
        <form onSubmit={handleUrlSubmit} style={{ display: 'flex', gap: '0.75rem', flexWrap: 'wrap' }}>
          <input
            type="url"
            value={urlInput}
            onChange={(e) => setUrlInput(e.target.value)}
            placeholder="https://www.youtube.com/watch?v=... or direct MP4/MP3 link"
            className="brutal-input"
            style={{ flex: '1 1 280px' }}
            disabled={uploading}
          />
          <button type="submit" disabled={uploading} className="brutal-btn">
            {uploading ? <Loader2 size={16} className="spin" /> : <Link2 size={16} />}
            <span>{uploading ? 'Fetching...' : 'Fetch Media'}</span>
          </button>
        </form>
      )}

      {error && (
        <div
          style={{
            marginTop: '0.85rem',
            padding: '0.75rem 1rem',
            borderRadius: '12px',
            border: '2px solid var(--color-berry)',
            backgroundColor: 'var(--color-blush)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.88rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <AlertCircle size={18} color="#B8473F" />
          <span>{error}</span>
        </div>
      )}
    </div>
  );
}
