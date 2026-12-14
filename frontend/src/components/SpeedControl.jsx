import React, { useEffect, useState } from 'react';
import { Gauge, Loader2, RotateCcw, Sparkles } from 'lucide-react';
import { applySpeed, previewSpeed } from '../services/api';

const PRESETS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0];

function formatDur(sec) {
  if (!sec && sec !== 0) return '0s';
  const s = Math.max(0, Number(sec));
  const m = Math.floor(s / 60);
  const rem = (s % 60).toFixed(1).replace(/\.0$/, '');
  return m > 0 ? `${m}m ${rem}s` : `${rem}s`;
}

export default function SpeedControl({
  jobId,
  clipId = null,
  platform = null,
  originalDuration = 0,
  initialSpeed = 1.0,
  initialPreservePitch = true,
  previewSpeedValue,
  onPreviewChange,
  onApplied,
  title = 'Playback & Render Speed Control (0.25x – 4x)',
}) {
  const [speed, setSpeed] = useState(Number(previewSpeedValue ?? initialSpeed) || 1.0);
  const [preservePitch, setPreservePitch] = useState(Boolean(initialPreservePitch));
  const [previewInfo, setPreviewInfo] = useState(null);
  const [applying, setApplying] = useState(false);
  const [statusMsg, setStatusMsg] = useState('');
  const [error, setError] = useState('');

  useEffect(() => {
    if (previewSpeedValue !== undefined) {
      setSpeed(Number(previewSpeedValue) || 1.0);
    }
  }, [previewSpeedValue]);

  const handleSpeedSelect = (nextVal) => {
    const val = Math.max(0.25, Math.min(4.0, Number(nextVal)));
    setSpeed(val);
    setStatusMsg('');
    setError('');
    if (typeof onPreviewChange === 'function') {
      onPreviewChange(val, preservePitch);
    }
  };

  useEffect(() => {
    if (!jobId) return;
    const timer = setTimeout(async () => {
      try {
        const res = await previewSpeed({
          job_id: jobId,
          clip_id: clipId,
          platform,
          speed,
          preserve_pitch: preservePitch,
        });
        setPreviewInfo(res);
      } catch {
        // Fallback math below if offline
      }
    }, 120);
    return () => clearTimeout(timer);
  }, [jobId, clipId, platform, speed, preservePitch]);

  const handleApply = async (targetSpeed = speed) => {
    setApplying(true);
    setError('');
    setStatusMsg('');
    try {
      const res = await applySpeed({
        job_id: jobId,
        clip_id: clipId,
        platform,
        speed: targetSpeed,
        preserve_pitch: preservePitch,
      });
      setStatusMsg(
        `Rendered at ${res.speed}x${res.adjusted_duration ? ` (${formatDur(res.adjusted_duration)})` : ''}`
      );
      if (typeof onApplied === 'function') {
        onApplied(res);
      }
    } catch (err) {
      setError(err.message || 'Speed processing failed.');
    } finally {
      setApplying(false);
    }
  };

  const expectedDur = previewInfo?.expected_duration ?? (originalDuration > 0 ? originalDuration / speed : 0);

  return (
    <div
      style={{
        border: '2px solid var(--border)',
        borderRadius: '14px',
        padding: '1.1rem',
        backgroundColor: 'var(--surface)',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.5rem',
          marginBottom: '0.85rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Gauge size={18} color="var(--color-caramel)" />
          <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '0.95rem' }}>{title}</span>
        </div>
        <span className="brutal-badge" style={{ backgroundColor: 'var(--color-latte)' }}>
          {speed}x {previewInfo?.mode ? `• ${previewInfo.mode}` : ''}
        </span>
      </div>

      {/* Presets */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.85rem' }}>
        {PRESETS.map((p) => {
          const active = Math.abs(speed - p) < 0.01;
          return (
            <button
              key={p}
              type="button"
              onClick={() => handleSpeedSelect(p)}
              disabled={applying}
              className={`brutal-btn ${active ? '' : 'brutal-btn-secondary'}`}
              style={{
                padding: '0.28rem 0.65rem',
                fontSize: '0.8rem',
                borderWidth: '2px',
                boxShadow: active ? '2px 2px 0 var(--border)' : 'none',
              }}
            >
              {p}x
            </button>
          );
        })}
      </div>

      {/* Fine Slider */}
      <div style={{ marginBottom: '0.85rem' }}>
        <input
          type="range"
          min="0.25"
          max="4"
          step="0.05"
          value={speed}
          onChange={(e) => handleSpeedSelect(e.target.value)}
          disabled={applying}
          style={{ width: '100%', accentColor: 'var(--color-caramel)', cursor: 'pointer' }}
        />
        <div
          style={{
            display: 'flex',
            justifyContent: 'space-between',
            fontSize: '0.78rem',
            color: 'var(--text-muted)',
            marginTop: '0.25rem',
            fontWeight: 600,
          }}
        >
          <span>Original: {formatDur(originalDuration)}</span>
          <span>Adjusted: {formatDur(expectedDur)}</span>
        </div>
      </div>

      {/* Pitch toggle & Apply */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.75rem',
        }}
      >
        <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer', fontSize: '0.85rem', fontWeight: 700 }}>
          <input
            type="checkbox"
            checked={preservePitch}
            onChange={(e) => {
              const checked = e.target.checked;
              setPreservePitch(checked);
              if (typeof onPreviewChange === 'function') {
                onPreviewChange(speed, checked);
              }
            }}
            disabled={applying}
            style={{ width: '16px', height: '16px', accentColor: 'var(--color-caramel)' }}
          />
          <span>Preserve Audio Pitch (atempo)</span>
        </label>

        <div style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap' }}>
          <button
            type="button"
            onClick={() => {
              handleSpeedSelect(1.0);
              if (jobId) handleApply(1.0);
            }}
            disabled={applying}
            className="brutal-btn brutal-btn-secondary"
            style={{ padding: '0.38rem 0.75rem', fontSize: '0.82rem' }}
          >
            <RotateCcw size={14} />
            <span>Reset 1x</span>
          </button>

          {jobId && (
            <button
              type="button"
              onClick={() => handleApply(speed)}
              disabled={applying}
              className="brutal-btn"
              style={{ padding: '0.38rem 0.9rem', fontSize: '0.82rem' }}
            >
              {applying ? <Loader2 size={14} className="spin" /> : <Sparkles size={14} />}
              <span>{applying ? 'Rendering FFmpeg...' : `Apply ${speed}x Render`}</span>
            </button>
          )}
        </div>
      </div>

      {statusMsg && (
        <div
          style={{
            marginTop: '0.65rem',
            padding: '0.45rem 0.75rem',
            borderRadius: '8px',
            backgroundColor: 'var(--color-matcha)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.82rem',
            border: '1.5px solid var(--border)',
          }}
        >
          ✓ {statusMsg}
        </div>
      )}

      {error && (
        <div
          style={{
            marginTop: '0.65rem',
            padding: '0.45rem 0.75rem',
            borderRadius: '8px',
            backgroundColor: 'var(--color-blush)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.82rem',
            border: '1.5px solid var(--color-berry)',
          }}
        >
          {error}
        </div>
      )}
    </div>
  );
}
