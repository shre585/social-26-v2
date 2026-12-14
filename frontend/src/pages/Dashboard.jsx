import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { Database, Download, ExternalLink, FolderOpen, Plus, Trash2 } from 'lucide-react';
import Loader from '../components/Loader';
import { deleteJob, getDownloadAllUrl, getHealth, getJobs } from '../services/api';

export default function Dashboard() {
  const [jobs, setJobs] = useState([]);
  const [health, setHealth] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadData = async () => {
    setLoading(true);
    setError('');
    try {
      const [jobsRes, healthRes] = await Promise.all([getJobs(), getHealth().catch(() => null)]);
      setJobs(jobsRes?.jobs || []);
      setHealth(healthRes);
    } catch (err) {
      setError(err.message || 'Unable to load dashboard jobs.');
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, []);

  const handleDelete = async (jobId) => {
    if (!window.confirm(`Delete job ${jobId}?`)) return;
    try {
      await deleteJob(jobId);
      setJobs((prev) => prev.filter((j) => j.job_id !== jobId));
    } catch (err) {
      setError(err.message || 'Failed to delete job.');
    }
  };

  return (
    <div style={{ maxWidth: '1120px', margin: '0 auto', padding: '2rem 1.5rem 4rem' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '1rem',
          marginBottom: '1.75rem',
        }}
      >
        <div>
          <h1 style={{ fontSize: '2rem', fontWeight: 800 }}>Repurposed Projects Dashboard</h1>
          <p style={{ color: 'var(--text-muted)', fontSize: '0.95rem' }}>
            Persistent job history synced via SQLAlchemy ({health?.database || 'SQLite/PostgreSQL'}).
          </p>
        </div>

        <Link to="/" className="brutal-btn">
          <Plus size={18} />
          <span>New Repurpose Job</span>
        </Link>
      </div>

      {health && (
        <div
          className="brutal-card"
          style={{
            marginBottom: '1.5rem',
            padding: '1rem 1.25rem',
            display: 'flex',
            flexWrap: 'wrap',
            gap: '0.85rem',
            alignItems: 'center',
            justifyContent: 'space-between',
          }}
        >
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.55rem', fontWeight: 700 }}>
            <Database size={18} color="var(--color-caramel)" />
            <span>Database: {String(health.database || '').toUpperCase()}</span>
            <span
              className="brutal-badge"
              style={{
                backgroundColor: health.database_connected ? 'var(--color-matcha)' : 'var(--color-blush)',
                color: '#1D110B',
              }}
            >
              {health.database_connected ? 'Connected' : 'Disconnected'}
            </span>
          </div>
          <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
            <span className="brutal-badge">AI Provider: {String(health.llm_provider || 'mock').toUpperCase()}</span>
            <span className="brutal-badge">Jobs Stored: {jobs.length}</span>
          </div>
        </div>
      )}

      {error && (
        <div
          style={{
            marginBottom: '1.25rem',
            padding: '0.85rem 1rem',
            borderRadius: '12px',
            border: '2px solid var(--color-berry)',
            backgroundColor: 'var(--color-blush)',
            color: '#1D110B',
            fontWeight: 700,
          }}
        >
          {error}
        </div>
      )}

      {loading ? (
        <div style={{ textAlign: 'center', padding: '3rem' }}>
          <Loader text="Loading saved jobs..." />
        </div>
      ) : jobs.length === 0 ? (
        <div className="brutal-card" style={{ textAlign: 'center', padding: '3rem 1.5rem' }}>
          <FolderOpen size={40} color="var(--color-caramel)" style={{ marginBottom: '0.75rem' }} />
          <h3 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: '0.4rem' }}>No saved jobs yet</h3>
          <p style={{ color: 'var(--text-muted)', marginBottom: '1.25rem' }}>
            Upload a video, audio lecture, or document to start creating multi-platform content.
          </p>
          <Link to="/" className="brutal-btn">
            <Plus size={16} />
            <span>Create First Project</span>
          </Link>
        </div>
      ) : (
        <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(310px, 1fr))', gap: '1.15rem' }}>
          {jobs.map((job) => (
            <div key={job.job_id} className="brutal-card" style={{ display: 'flex', flexDirection: 'column', justifyContent: 'space-between', gap: '1rem' }}>
              <div>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.55rem', gap: '0.4rem', flexWrap: 'wrap' }}>
                  <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>
                    {String(job.kind || 'media').toUpperCase()}
                  </span>
                  <span
                    className="brutal-badge"
                    style={{
                      fontSize: '0.72rem',
                      backgroundColor:
                        job.status === 'completed'
                          ? 'var(--color-matcha)'
                          : job.status === 'failed'
                            ? 'var(--color-blush)'
                            : 'var(--color-latte)',
                      color: '#1D110B',
                    }}
                  >
                    {String(job.status || 'pending').toUpperCase()}
                  </span>
                </div>

                <h3 style={{ fontSize: '1.08rem', fontWeight: 800, marginBottom: '0.35rem', wordBreak: 'break-word' }}>
                  {job.filename || job.job_id}
                </h3>
                <div style={{ fontSize: '0.82rem', color: 'var(--text-muted)', fontWeight: 600 }}>
                  Mode: {job.purpose || 'general'} &bull; Clips: {job.clip_count ?? 0}
                </div>
              </div>

              <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
                <Link to={`/results/${job.job_id}`} className="brutal-btn" style={{ flex: 1, fontSize: '0.84rem', padding: '0.45rem 0.75rem' }}>
                  <ExternalLink size={14} />
                  <span>Open</span>
                </Link>
                {job.status === 'completed' && (
                  <a
                    href={getDownloadAllUrl(job.job_id)}
                    className="brutal-btn brutal-btn-secondary"
                    style={{ fontSize: '0.84rem', padding: '0.45rem 0.75rem' }}
                  >
                    <Download size={14} />
                    <span>ZIP</span>
                  </a>
                )}
                <button
                  type="button"
                  onClick={() => handleDelete(job.job_id)}
                  className="brutal-btn brutal-btn-secondary"
                  style={{ fontSize: '0.84rem', padding: '0.45rem 0.65rem', color: 'var(--color-berry)' }}
                  aria-label="Delete job"
                >
                  <Trash2 size={14} />
                </button>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
