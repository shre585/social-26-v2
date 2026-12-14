import React, { useEffect, useRef } from 'react';

export default function SpeedPreview({
  src,
  kind = 'video',
  playbackSpeed = 1.0,
  renderedSpeed = 1.0,
  preservePitch = true,
  poster,
  maxHeight = '420px',
}) {
  const mediaRef = useRef(null);
  const numericTarget = Number(playbackSpeed) || 1.0;
  const numericRendered = Number(renderedSpeed) || 1.0;
  const effectiveRate = Math.max(0.1, Math.min(8.0, numericTarget / numericRendered));

  useEffect(() => {
    const el = mediaRef.current;
    if (!el) return;
    try {
      el.playbackRate = effectiveRate;
      el.defaultPlaybackRate = effectiveRate;
      if ('preservesPitch' in el) el.preservesPitch = Boolean(preservePitch);
      if ('mozPreservesPitch' in el) el.mozPreservesPitch = Boolean(preservePitch);
      if ('webkitPreservesPitch' in el) el.webkitPreservesPitch = Boolean(preservePitch);
    } catch {
      // Ignore unsupported property setters
    }
  }, [effectiveRate, preservePitch, src]);

  if (!src) return null;

  return (
    <div style={{ position: 'relative', width: '100%' }}>
      {kind === 'audio' ? (
        <audio
          ref={mediaRef}
          src={src}
          controls
          style={{ width: '100%', borderRadius: '10px', border: '2px solid var(--border)' }}
        />
      ) : (
        <video
          ref={mediaRef}
          src={src}
          poster={poster}
          controls
          playsInline
          preload="metadata"
          style={{
            width: '100%',
            maxHeight,
            borderRadius: '12px',
            border: '2px solid var(--border)',
            backgroundColor: '#000',
            display: 'block',
          }}
        />
      )}
      {Math.abs(effectiveRate - 1.0) > 0.02 && (
        <div
          style={{
            position: 'absolute',
            top: '10px',
            right: '10px',
            backgroundColor: 'rgba(29, 17, 11, 0.85)',
            color: '#FFFBF3',
            padding: '0.2rem 0.55rem',
            borderRadius: '8px',
            fontSize: '0.75rem',
            fontWeight: 800,
            border: '1.5px solid var(--color-caramel)',
            pointerEvents: 'none',
          }}
        >
          Live Preview: {numericTarget.toFixed(2).replace(/\.?0+$/, '')}x
        </div>
      )}
    </div>
  );
}
