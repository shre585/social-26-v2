import React from 'react';
import { AlertTriangle, CheckCircle2, Circle, Loader2, XCircle } from 'lucide-react';

const STAGES = [
  { key: 'uploaded', label: 'Media Validated' },
  { key: 'extracting_audio', label: 'Audio / Text Extraction' },
  { key: 'transcribing', label: 'Timestamped Speech Transcription' },
  { key: 'detecting_scenes', label: 'Scene Transition Detection' },
  { key: 'analyzing_topics', label: 'AI Topic & Keyword Detection' },
  { key: 'rendering_clips', label: 'FFmpeg Clip & Speed Rendering' },
  { key: 'generating_extras', label: 'Quiz, Hooks & Newsletter Generation' },
  { key: 'completed', label: 'Ready to Export' },
];

export default function ProcessingStatus({ status }) {
  if (!status) return null;
  const currentIdx = Math.max(0, STAGES.findIndex((s) => s.key === status.stage));
  const isFailed = status.status === 'failed';

  return (
    <div className="brutal-card" style={{ maxWidth: '720px', margin: '2rem auto' }}>
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
        <h2 style={{ fontSize: '1.4rem', fontWeight: 800 }}>
          {isFailed ? 'Processing Failed' : 'Repurposing Content...'}
        </h2>
        <span className="brutal-badge" style={{ fontSize: '0.85rem' }}>
          {status.progress || 0}% Complete
        </span>
      </div>

      {/* Progress Bar */}
      <div
        style={{
          height: '16px',
          borderRadius: '9999px',
          border: '2.5px solid var(--border)',
          backgroundColor: 'var(--bg)',
          overflow: 'hidden',
          marginBottom: '1rem',
        }}
      >
        <div
          style={{
            width: `${Math.min(100, Math.max(5, status.progress || 5))}%`,
            height: '100%',
            backgroundColor: isFailed ? 'var(--color-berry)' : 'var(--color-caramel)',
            transition: 'width 0.35s ease',
          }}
        />
      </div>

      <p style={{ fontWeight: 700, fontSize: '0.95rem', marginBottom: '1.25rem', color: 'var(--text-muted)' }}>
        {status.message || 'Working through pipeline stages...'}
      </p>

      {status.warning && (
        <div
          style={{
            marginBottom: '1.25rem',
            padding: '0.75rem 1rem',
            borderRadius: '12px',
            border: '2px solid var(--border)',
            backgroundColor: 'var(--color-latte)',
            color: '#1D110B',
            fontWeight: 600,
            fontSize: '0.88rem',
            display: 'flex',
            alignItems: 'center',
            gap: '0.5rem',
          }}
        >
          <AlertTriangle size={18} color="#B8473F" />
          <span>{status.warning}</span>
        </div>
      )}

      {isFailed && status.error && (
        <div
          style={{
            marginBottom: '1.25rem',
            padding: '0.9rem 1.1rem',
            borderRadius: '12px',
            border: '2.5px solid var(--color-berry)',
            backgroundColor: 'var(--color-blush)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.9rem',
            display: 'flex',
            alignItems: 'flex-start',
            gap: '0.6rem',
          }}
        >
          <XCircle size={20} color="#B8473F" style={{ flexShrink: 0, marginTop: '2px' }} />
          <span>{status.error}</span>
        </div>
      )}

      {/* Stage Checklist */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.6rem' }}>
        {STAGES.map((st, idx) => {
          const done = status.status === 'completed' || idx < currentIdx;
          const active = !isFailed && status.status !== 'completed' && idx === currentIdx;
          return (
            <div
              key={st.key}
              style={{
                display: 'flex',
                alignItems: 'center',
                gap: '0.55rem',
                padding: '0.55rem 0.75rem',
                borderRadius: '10px',
                border: '2px solid var(--border)',
                backgroundColor: done ? 'var(--color-matcha)' : active ? 'var(--color-latte)' : 'var(--surface)',
                color: done || active ? '#1D110B' : 'var(--text-muted)',
                fontWeight: 700,
                fontSize: '0.84rem',
              }}
            >
              {done ? (
                <CheckCircle2 size={16} />
              ) : active ? (
                <Loader2 size={16} className="spin" />
              ) : (
                <Circle size={16} />
              )}
              <span>{st.label}</span>
            </div>
          );
        })}
      </div>
    </div>
  );
}
