import React, { useState } from 'react';
import { Filter, Gauge, Loader2, RefreshCw, Sliders } from 'lucide-react';
import { applySpeed, regenerateClips } from '../services/api';

const PRESETS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0];

export default function ClipEditor({
  jobId,
  kind = 'video',
  config = {},
  clips = [],
  activeTopicFilter,
  onTopicFilterChange,
  onUpdated,
}) {
  const [minSec, setMinSec] = useState(config.min_clip_seconds || 15);
  const [maxSec, setMaxSec] = useState(config.max_clip_seconds || 60);
  const [maxClips, setMaxClips] = useState(config.max_clips || 5);
  const [batchSpeed, setBatchSpeed] = useState(1.0);
  const [preservePitch, setPreservePitch] = useState(config.preserve_pitch ?? true);
  const [regenLoading, setRegenLoading] = useState(false);
  const [batchLoading, setBatchLoading] = useState(false);
  const [msg, setMsg] = useState('');
  const [err, setErr] = useState('');

  const topics = Array.from(new Set(clips.map((c) => c.topic).filter(Boolean)));

  const handleRegenerate = async () => {
    if (minSec >= maxSec) {
      setErr('Min duration must be strictly less than max duration.');
      return;
    }
    setErr('');
    setMsg('');
    setRegenLoading(true);
    try {
      const updated = await regenerateClips({
        job_id: jobId,
        min_clip_seconds: Number(minSec),
        max_clip_seconds: Number(maxSec),
        max_clips: Number(maxClips),
        preserve_pitch: preservePitch,
      });
      setMsg(`Regenerated ${updated.clips?.length || 0} clips with updated boundaries.`);
      if (onUpdated) onUpdated(updated);
    } catch (e) {
      setErr(e.message || 'Clip regeneration failed.');
    } finally {
      setRegenLoading(false);
    }
  };

  const handleBatchSpeed = async () => {
    setErr('');
    setMsg('');
    setBatchLoading(true);
    try {
      await applySpeed({
        job_id: jobId,
        clip_id: 'all_clips',
        platform: null,
        speed: Number(batchSpeed),
        preserve_pitch: preservePitch,
      });
      setMsg(`Applied ${batchSpeed}x speed across all clips!`);
      if (onUpdated) await onUpdated();
    } catch (e) {
      setErr(e.message || 'Batch speed update failed.');
    } finally {
      setBatchLoading(false);
    }
  };

  return (
    <div className="brutal-card" style={{ marginBottom: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
        <Sliders size={19} color="var(--color-caramel)" />
        <h3 style={{ fontSize: '1.15rem', fontWeight: 800 }}>Clip Boundary &amp; Batch Speed Studio</h3>
      </div>

      {/* Topic Filter Chips */}
      {topics.length > 0 && (
        <div style={{ marginBottom: '1.25rem' }}>
          <div style={{ fontSize: '0.82rem', fontWeight: 700, color: 'var(--text-muted)', marginBottom: '0.45rem', display: 'flex', alignItems: 'center', gap: '0.35rem' }}>
            <Filter size={14} />
            <span>Filter Clips by Topic:</span>
          </div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem' }}>
            <button
              type="button"
              onClick={() => onTopicFilterChange('')}
              className={`brutal-btn ${!activeTopicFilter ? '' : 'brutal-btn-secondary'}`}
              style={{ padding: '0.3rem 0.7rem', fontSize: '0.78rem', borderWidth: '2px' }}
            >
              All ({clips.length})
            </button>
            {topics.map((t) => (
              <button
                key={t}
                type="button"
                onClick={() => onTopicFilterChange(activeTopicFilter === t ? '' : t)}
                className={`brutal-btn ${activeTopicFilter === t ? '' : 'brutal-btn-secondary'}`}
                style={{ padding: '0.3rem 0.7rem', fontSize: '0.78rem', borderWidth: '2px' }}
              >
                {t}
              </button>
            ))}
          </div>
        </div>
      )}

      {/* Boundary Sliders */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(190px, 1fr))',
          gap: '1rem',
          marginBottom: '1.1rem',
        }}
      >
        <div>
          <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
            <span>Max Clips</span>
            <span>{maxClips}</span>
          </label>
          <input
            type="range"
            min="1"
            max="12"
            value={maxClips}
            onChange={(e) => setMaxClips(Number(e.target.value))}
            style={{ width: '100%', accentColor: 'var(--color-caramel)' }}
          />
        </div>

        <div>
          <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
            <span>Min Clip Duration</span>
            <span>{minSec}s</span>
          </label>
          <input
            type="range"
            min="5"
            max="60"
            value={minSec}
            onChange={(e) => setMinSec(Number(e.target.value))}
            style={{ width: '100%', accentColor: 'var(--color-caramel)' }}
          />
        </div>

        <div>
          <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
            <span>Max Clip Duration</span>
            <span>{maxSec}s</span>
          </label>
          <input
            type="range"
            min="15"
            max="180"
            value={maxSec}
            onChange={(e) => setMaxSec(Number(e.target.value))}
            style={{ width: '100%', accentColor: 'var(--color-caramel)' }}
          />
        </div>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.75rem', alignItems: 'center', justifyContent: 'space-between' }}>
        <button type="button" onClick={handleRegenerate} disabled={regenLoading} className="brutal-btn">
          {regenLoading ? <Loader2 size={16} className="spin" /> : <RefreshCw size={16} />}
          <span>{regenLoading ? 'Re-cutting Clips...' : 'Regenerate Highlight Clips'}</span>
        </button>

        {(kind === 'video' || kind === 'audio') && (
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
            <Gauge size={16} color="var(--color-caramel)" />
            <select
              value={batchSpeed}
              onChange={(e) => setBatchSpeed(Number(e.target.value))}
              className="brutal-input"
              style={{ width: 'auto', padding: '0.4rem 0.65rem', fontSize: '0.85rem', fontWeight: 700 }}
            >
              {PRESETS.map((p) => (
                <option key={p} value={p}>
                  {p}x Speed
                </option>
              ))}
            </select>
            <button
              type="button"
              onClick={handleBatchSpeed}
              disabled={batchLoading}
              className="brutal-btn brutal-btn-secondary"
              style={{ padding: '0.45rem 0.9rem', fontSize: '0.85rem' }}
            >
              {batchLoading ? <Loader2 size={15} className="spin" /> : null}
              <span>{batchLoading ? 'Applying...' : 'Apply Speed to All Clips'}</span>
            </button>
          </div>
        )}
      </div>

      {msg && (
        <div
          style={{
            marginTop: '0.85rem',
            padding: '0.55rem 0.85rem',
            borderRadius: '10px',
            backgroundColor: 'var(--color-matcha)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.85rem',
            border: '2px solid var(--border)',
          }}
        >
          ✓ {msg}
        </div>
      )}
      {err && (
        <div
          style={{
            marginTop: '0.85rem',
            padding: '0.55rem 0.85rem',
            borderRadius: '10px',
            backgroundColor: 'var(--color-blush)',
            color: '#1D110B',
            fontWeight: 700,
            fontSize: '0.85rem',
            border: '2px solid var(--color-berry)',
          }}
        >
          {err}
        </div>
      )}
    </div>
  );
}
