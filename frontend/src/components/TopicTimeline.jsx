import React from 'react';
import { Clock, Scissors } from 'lucide-react';

function fmt(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return `${m}:${String(r).padStart(2, '0')}`;
}

const COLORS = ['#F4B9A0', '#9FB88A', '#E8D2B0', '#C98B5B'];

export default function TopicTimeline({ clips = [], scenes = [], totalDuration = 0, onSelectClip }) {
  if (!clips.length) return null;
  const maxEnd = Math.max(totalDuration || 0, ...clips.map((c) => Number(c.end) || 0), 1);

  return (
    <div className="brutal-card" style={{ marginBottom: '2rem' }}>
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.75rem',
          marginBottom: '1rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
          <Clock size={19} color="var(--color-caramel)" />
          <h3 style={{ fontSize: '1.15rem', fontWeight: 800 }}>Semantic Topic Timeline</h3>
        </div>
        {scenes.length > 0 && (
          <span className="brutal-badge" style={{ fontSize: '0.75rem' }}>
            <Scissors size={13} />
            {scenes.length} FFmpeg Scene Cuts Detected
          </span>
        )}
      </div>

      {/* Horizontal bar */}
      <div
        style={{
          position: 'relative',
          height: '44px',
          borderRadius: '12px',
          border: '2px solid var(--border)',
          backgroundColor: 'var(--bg)',
          overflow: 'hidden',
          marginBottom: '0.85rem',
        }}
      >
        {clips.map((clip, i) => {
          const leftPct = Math.max(0, Math.min(98, (clip.start / maxEnd) * 100));
          const widthPct = Math.max(2, Math.min(100 - leftPct, ((clip.end - clip.start) / maxEnd) * 100));
          return (
            <button
              key={clip.id}
              type="button"
              onClick={() => onSelectClip && onSelectClip(clip.id)}
              title={`${clip.topic}: ${fmt(clip.start)} - ${fmt(clip.end)}`}
              style={{
                position: 'absolute',
                left: `${leftPct}%`,
                width: `${widthPct}%`,
                height: '100%',
                backgroundColor: COLORS[i % COLORS.length],
                color: '#1D110B',
                border: 'none',
                borderRight: '2px solid var(--border)',
                cursor: 'pointer',
                fontFamily: 'var(--font-heading)',
                fontWeight: 800,
                fontSize: '0.75rem',
                overflow: 'hidden',
                whiteSpace: 'nowrap',
                padding: '0 0.35rem',
              }}
            >
              {clip.id.toUpperCase()}
            </button>
          );
        })}
      </div>

      {/* Topic pills */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
        {clips.map((clip, i) => (
          <button
            key={clip.id}
            type="button"
            onClick={() => onSelectClip && onSelectClip(clip.id)}
            className="brutal-badge"
            style={{
              backgroundColor: COLORS[i % COLORS.length],
              color: '#1D110B',
              cursor: 'pointer',
            }}
          >
            <span>{clip.id.toUpperCase()}</span>
            <span>&bull; {clip.topic}</span>
            <span style={{ opacity: 0.78 }}>
              ({fmt(clip.start)} – {fmt(clip.end)})
            </span>
          </button>
        ))}
      </div>
    </div>
  );
}
