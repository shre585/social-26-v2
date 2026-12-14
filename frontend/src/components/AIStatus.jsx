import React, { useState } from 'react';
import { Cpu, Loader2, RefreshCw } from 'lucide-react';
import { retryAnalysis } from '../services/api';

export default function AIStatus({ jobId, provider, model, aiStatus, onRetried }) {
  const [retrying, setRetrying] = useState(false);
  const [msg, setMsg] = useState('');

  if (!provider && !aiStatus) return null;

  const isFallback = aiStatus === 'fallback' || provider === 'mock';

  const handleRetry = async () => {
    setRetrying(true);
    setMsg('');
    try {
      const updated = await retryAnalysis({ job_id: jobId });
      setMsg('AI analysis refreshed successfully.');
      if (onRetried) onRetried(updated);
    } catch (e) {
      setMsg(e.message || 'Retry failed.');
    } finally {
      setRetrying(false);
    }
  };

  return (
    <div
      style={{
        border: '2px solid var(--border)',
        borderRadius: '14px',
        padding: '0.85rem 1.15rem',
        backgroundColor: isFallback ? 'var(--color-latte)' : 'var(--color-matcha)',
        color: '#1D110B',
        marginBottom: '1.5rem',
        display: 'flex',
        justifyContent: 'space-between',
        alignItems: 'center',
        flexWrap: 'wrap',
        gap: '0.75rem',
      }}
    >
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', flexWrap: 'wrap' }}>
        <Cpu size={18} />
        <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '0.92rem' }}>
          {isFallback
            ? 'Intelligent Heuristic Engine Active'
            : `AI Engine Active: ${String(provider).toUpperCase()}`}
        </span>
        {model && (
          <span className="brutal-badge" style={{ backgroundColor: '#FFFBF3', color: '#1D110B', fontSize: '0.72rem' }}>
            {model}
          </span>
        )}
        {msg && <span style={{ fontSize: '0.82rem', fontWeight: 700 }}>&bull; {msg}</span>}
      </div>

      {jobId && (
        <button
          type="button"
          onClick={handleRetry}
          disabled={retrying}
          className="brutal-btn brutal-btn-secondary"
          style={{ padding: '0.35rem 0.8rem', fontSize: '0.8rem', backgroundColor: '#FFFBF3', color: '#1D110B' }}
        >
          {retrying ? <Loader2 size={14} className="spin" /> : <RefreshCw size={14} />}
          <span>{retrying ? 'Re-analyzing...' : 'Retry AI Analysis'}</span>
        </button>
      )}
    </div>
  );
}
