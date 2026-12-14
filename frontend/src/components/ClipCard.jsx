import React, { useState } from 'react';
import { Clock, Flame, Layers } from 'lucide-react';
import { resolveApiUrl } from '../services/api';
import CopyButton from './CopyButton';
import ResultCard from './ResultCard';
import SpeedControl from './SpeedControl';
import SpeedPreview from './SpeedPreview';

function fmt(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`;
}

export default function ClipCard({ jobId, kind = 'video', clip, platformsMeta = {}, onRefresh }) {
  const platformIds = Object.keys(clip.platforms || {});
  const [activeTab, setActiveTab] = useState(platformIds[0] || 'carousel');
  const [livePreviewSpeed, setLivePreviewSpeed] = useState(clip.speed || 1.0);
  const [livePitch, setLivePitch] = useState(clip.preserve_pitch ?? true);
  const [speedScope, setSpeedScope] = useState('platform'); // 'platform' | 'all'

  const activePlatformData = activeTab !== 'carousel' ? clip.platforms?.[activeTab] : null;
  const activeMedia = activePlatformData?.media || null;
  const srtPath = `/api/download/${jobId}/${clip.id}/captions.srt`;

  return (
    <article id={`clip-card-${clip.id}`} className="brutal-card" style={{ marginBottom: '1.75rem' }}>
      {/* Clip Header */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'flex-start',
          flexWrap: 'wrap',
          gap: '0.75rem',
          marginBottom: '1rem',
        }}
      >
        <div>
          <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.35rem' }}>
            <span className="brutal-badge" style={{ backgroundColor: 'var(--color-caramel)', color: '#FFFBF3' }}>
              {clip.id.toUpperCase()}
            </span>
            <span className="brutal-badge" style={{ backgroundColor: 'var(--color-latte)' }}>
              {clip.topic || 'Topic Highlight'}
            </span>
            <span className="brutal-badge" style={{ fontSize: '0.74rem' }}>
              <Clock size={12} />
              {fmt(clip.start)} – {fmt(clip.end)} ({Math.round(clip.duration || clip.end - clip.start)}s)
            </span>
          </div>
          <h3 style={{ fontSize: '1.3rem', fontWeight: 800, marginBottom: '0.25rem' }}>{clip.title}</h3>
          {clip.hook && (
            <p style={{ color: 'var(--text-muted)', fontSize: '0.94rem', fontWeight: 600 }}>
              &ldquo;{clip.hook}&rdquo;
            </p>
          )}
        </div>

        <span
          className="brutal-badge"
          style={{
            backgroundColor: 'var(--color-berry)',
            color: '#FFFBF3',
            fontSize: '0.82rem',
            padding: '0.35rem 0.8rem',
          }}
        >
          <Flame size={14} />
          {Math.round(clip.score || 80)}% SCORE
        </span>
      </div>

      {/* Keywords */}
      {Array.isArray(clip.keywords) && clip.keywords.length > 0 && (
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '1.1rem' }}>
          {clip.keywords.map((kw, i) => (
            <span key={i} className="brutal-badge" style={{ fontSize: '0.75rem', backgroundColor: 'var(--surface)' }}>
              #{String(kw).replace(/^#/, '')}
            </span>
          ))}
        </div>
      )}

      {/* Platform & Carousel Tabs */}
      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1.15rem' }}>
        {platformIds.map((pid) => {
          const meta = platformsMeta[pid] || {};
          const selected = activeTab === pid;
          return (
            <button
              key={pid}
              type="button"
              onClick={() => setActiveTab(pid)}
              className={`brutal-btn ${selected ? '' : 'brutal-btn-secondary'}`}
              style={{ padding: '0.42rem 0.85rem', fontSize: '0.85rem' }}
            >
              <span>{meta.emoji || '✨'}</span>
              <span>{meta.label || pid}</span>
            </button>
          );
        })}

        {Array.isArray(clip.carousel_slides) && clip.carousel_slides.length > 0 && (
          <button
            type="button"
            onClick={() => setActiveTab('carousel')}
            className={`brutal-btn ${activeTab === 'carousel' ? '' : 'brutal-btn-secondary'}`}
            style={{ padding: '0.42rem 0.85rem', fontSize: '0.85rem' }}
          >
            <Layers size={15} />
            <span>Carousel Cards ({clip.carousel_slides.length})</span>
          </button>
        )}
      </div>

      {/* Carousel Tab */}
      {activeTab === 'carousel' ? (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span style={{ fontSize: '0.86rem', color: 'var(--text-muted)', fontWeight: 600 }}>
              Swipeable multi-slide Instagram / LinkedIn educational carousel deck
            </span>
            <CopyButton text={(clip.carousel_slides || []).join('\n\n---\n\n')} label="Copy All Slides" />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(220px, 1fr))', gap: '0.85rem' }}>
            {(clip.carousel_slides || []).map((slide, idx) => (
              <div
                key={idx}
                style={{
                  border: '2px solid var(--border)',
                  borderRadius: '14px',
                  padding: '1rem',
                  backgroundColor: 'var(--surface)',
                  boxShadow: '3px 3px 0 var(--border)',
                  display: 'flex',
                  flexDirection: 'column',
                  justifyContent: 'space-between',
                  minHeight: '165px',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.5rem' }}>
                  <span className="brutal-badge" style={{ fontSize: '0.7rem' }}>Slide {idx + 1}</span>
                  <CopyButton text={slide} label="Copy" style={{ padding: '0.2rem 0.5rem', fontSize: '0.72rem' }} />
                </div>
                <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.88rem', fontWeight: 600, color: 'var(--text)' }}>
                  {slide}
                </div>
              </div>
            ))}
          </div>
        </div>
      ) : (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: activeMedia?.url ? 'repeat(auto-fit, minmax(290px, 1fr))' : '1fr',
            gap: '1.25rem',
            alignItems: 'start',
          }}
        >
          {activeMedia?.url && (
            <div style={{ display: 'flex', flexDirection: 'column', gap: '0.9rem' }}>
              <SpeedPreview
                src={resolveApiUrl(activeMedia.url)}
                kind="video"
                playbackSpeed={livePreviewSpeed}
                renderedSpeed={activeMedia.speed || 1.0}
                preservePitch={livePitch}
                poster={clip.thumbnail ? resolveApiUrl(clip.thumbnail) : undefined}
                maxHeight="380px"
              />

              {(kind === 'video' || kind === 'audio') && (
                <div>
                  <div style={{ display: 'flex', gap: '0.45rem', marginBottom: '0.5rem', flexWrap: 'wrap' }}>
                    <button
                      type="button"
                      onClick={() => setSpeedScope('platform')}
                      className={`brutal-btn ${speedScope === 'platform' ? '' : 'brutal-btn-secondary'}`}
                      style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                    >
                      Only {platformsMeta[activeTab]?.label || activeTab}
                    </button>
                    <button
                      type="button"
                      onClick={() => setSpeedScope('all')}
                      className={`brutal-btn ${speedScope === 'all' ? '' : 'brutal-btn-secondary'}`}
                      style={{ padding: '0.25rem 0.6rem', fontSize: '0.75rem' }}
                    >
                      All Platforms on {clip.id.toUpperCase()}
                    </button>
                  </div>

                  <SpeedControl
                    jobId={jobId}
                    clipId={clip.id}
                    platform={speedScope === 'platform' ? activeTab : null}
                    originalDuration={clip.original_duration || clip.duration || 0}
                    initialSpeed={activeMedia.speed || clip.speed || 1.0}
                    initialPreservePitch={livePitch}
                    previewSpeedValue={livePreviewSpeed}
                    title={`Clip Speed Control (${speedScope === 'platform' ? activeTab : 'All Platforms'})`}
                    onPreviewChange={(spd, pitch) => {
                      setLivePreviewSpeed(spd);
                      setLivePitch(pitch);
                    }}
                    onApplied={() => onRefresh && onRefresh()}
                  />
                </div>
              )}
            </div>
          )}

          <ResultCard
            jobId={jobId}
            clipId={clip.id}
            platformId={activeTab}
            platformData={activePlatformData}
            platformMeta={platformsMeta[activeTab]}
            srtUrl={clip.srt ? `/api/download/${jobId}/${clip.id}/captions.srt` : srtPath}
            onSaved={() => onRefresh && onRefresh()}
          />
        </div>
      )}
    </article>
  );
}
