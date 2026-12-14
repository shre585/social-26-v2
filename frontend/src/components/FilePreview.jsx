import React, { useEffect, useState } from 'react';
import { Download, FileAudio, FileText, Film, X } from 'lucide-react';
import { resolveApiUrl } from '../services/api';
import SpeedPreview from './SpeedPreview';
import SpeedControl from './SpeedControl';

export default function FilePreview({ uploaded, localFile, onClear }) {
  const [objectUrl, setObjectUrl] = useState('');
  const [liveSpeed, setLiveSpeed] = useState(1.0);
  const [preservePitch, setPreservePitch] = useState(true);
  const [renderedOutput, setRenderedOutput] = useState(null);

  useEffect(() => {
    if (!localFile) {
      setObjectUrl('');
      return;
    }
    const url = URL.createObjectURL(localFile);
    setObjectUrl(url);
    return () => URL.revokeObjectURL(url);
  }, [localFile]);

  if (!uploaded) return null;
  const isMedia = uploaded.kind === 'video' || uploaded.kind === 'audio';
  const activeSrc = renderedOutput?.url ? resolveApiUrl(renderedOutput.url) : objectUrl;
  const renderedSpeed = renderedOutput?.speed || 1.0;

  return (
    <div
      style={{
        border: '2.5px solid var(--border)',
        borderRadius: '16px',
        padding: '1.25rem',
        backgroundColor: 'var(--surface)',
        marginBottom: '1.75rem',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.75rem',
          marginBottom: isMedia && activeSrc ? '1rem' : 0,
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.75rem' }}>
          <div
            style={{
              width: '44px',
              height: '44px',
              borderRadius: '12px',
              backgroundColor: 'var(--color-latte)',
              border: '2px solid var(--border)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
            }}
          >
            {uploaded.kind === 'video' ? (
              <Film size={22} />
            ) : uploaded.kind === 'audio' ? (
              <FileAudio size={22} />
            ) : (
              <FileText size={22} />
            )}
          </div>
          <div>
            <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.05rem' }}>
              {uploaded.filename}
            </div>
            <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap', marginTop: '0.2rem' }}>
              <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>
                {uploaded.kind.toUpperCase()}
              </span>
              <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>
                {uploaded.size_mb} MB
              </span>
              {uploaded.duration > 0 && (
                <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>
                  {Math.round(uploaded.duration)}s
                </span>
              )}
            </div>
          </div>
        </div>

        <button
          type="button"
          onClick={onClear}
          className="brutal-btn brutal-btn-secondary"
          style={{ padding: '0.4rem 0.8rem', fontSize: '0.82rem' }}
        >
          <X size={15} />
          <span>Change Source</span>
        </button>
      </div>

      {isMedia && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
          {activeSrc && (
            <SpeedPreview
              src={activeSrc}
              kind={uploaded.kind}
              playbackSpeed={liveSpeed}
              renderedSpeed={renderedSpeed}
              preservePitch={preservePitch}
              maxHeight="340px"
            />
          )}

          <SpeedControl
            jobId={uploaded.job_id}
            clipId="original"
            originalDuration={uploaded.duration || 0}
            previewSpeedValue={liveSpeed}
            initialPreservePitch={preservePitch}
            title="Pre-Pipeline Source Speed Adjuster (0.25x – 4x)"
            onPreviewChange={(spd, pitch) => {
              setLiveSpeed(spd);
              setPreservePitch(pitch);
            }}
            onApplied={(res) => setRenderedOutput(res)}
          />

          {renderedOutput?.download && (
            <div style={{ display: 'flex', justifyContent: 'flex-end' }}>
              <a
                href={resolveApiUrl(renderedOutput.download)}
                className="brutal-btn brutal-btn-secondary"
                style={{ fontSize: '0.85rem', padding: '0.45rem 0.9rem' }}
                download
              >
                <Download size={15} />
                <span>Download Full Source at {renderedOutput.speed}x</span>
              </a>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
