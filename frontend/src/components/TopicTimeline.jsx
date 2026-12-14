import React from 'react';
import { Clock, Scissors, Tag } from 'lucide-react';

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
          <h3 style={{ fontSize: '1.15rem', fontWeight: 800 }}>Topic &amp; Keyword Cut Timeline</h3>
        </div>
        {scenes.length > 0 && (
          <span className="brutal-badge" style={{ fontSize: '0.75rem' }}>
            <Scissors size={13} />
            {scenes.length} Scene Transitions Detected
          </span>
        )}
      </div>

      {/* Horizontal visual bar */}
      <div
        style={{
          position: 'relative',
          height: '46px',
          borderRadius: '12px',
          border: '2.5px solid var(--border)',
          backgroundColor: 'var(--bg)',
          overflow: 'hidden',
          marginBottom: '0.9rem',
        }}
      >
        {clips.map((clip, i) => {
          const leftPct = Math.max(0, Math.min(98, (clip.start / maxEnd) * 100));
          const widthPct = Math.max(3, Math.min(100 - leftPct, ((clip.end - clip.start) / maxEnd) * 100));
          return (
            <button
              key={clip.id}
              type="button"
              onClick={() => onSelectClip && onSelectClip(clip.id)}
              title={`${clip.topic}: ${(clip.keywords || []).slice(0, 3).join(', ')} (${fmt(clip.start)} - ${fmt(clip.end)})`}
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
                padding: '0 0.4rem',
              }}
            >
              {clip.id.toUpperCase()}
            </button>
          );
        })}
      </div>

      {/* Clickable Topic-Keyword Cards */}
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '0.6rem' }}>
        {clips.map((clip, i) => (
          <button
            key={clip.id}
            type="button"
            onClick={() => onSelectClip && onSelectClip(clip.id)}
            style={{
              textAlign: 'left',
              padding: '0.6rem 0.8rem',
              borderRadius: '12px',
              border: '2px solid var(--border)',
              backgroundColor: COLORS[i % COLORS.length],
              color: '#1D110B',
              boxShadow: '2px 2px 0 var(--border)',
              cursor: 'pointer',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', fontSize: '0.75rem', fontWeight: 800, marginBottom: '0.15rem' }}>
              <span>{clip.id.toUpperCase()}</span>
              <span>
                {fmt(clip.start)} – {fmt(clip.end)}
              </span>
            </div>
            <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '0.88rem', marginBottom: '0.2rem' }}>
              {clip.topic}
            </div>
            {Array.isArray(clip.keywords) && clip.keywords.length > 0 && (
              <div style={{ display: 'flex', alignItems: 'center', gap: '0.25rem', fontSize: '0.72rem', fontWeight: 700, opacity: 0.85 }}>
                <Tag size={11} />
                <span>{clip.keywords.slice(0, 3).join(' • ')}</span>
              </div>
            )}
          </button>
        ))}
      </div>
    </div>
  );
}
