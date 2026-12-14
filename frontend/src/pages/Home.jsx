import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  BookOpen,
  Check,
  ChevronDown,
  ChevronUp,
  Gauge,
  Loader2,
  Rocket,
  Sliders,
  Sparkles,
  Tag,
  Zap,
} from 'lucide-react';
import FilePreview from '../components/FilePreview';
import HeroArt from '../components/HeroArt';
import PlatformSelector from '../components/PlatformSelector';
import UploadBox from '../components/UploadBox';
import { getPlatforms, startProcessing } from '../services/api';

const FALLBACK_PLATFORMS = [
  { id: 'instagram', label: 'Instagram Reels', emoji: '📸', aspect: '9:16', max_seconds: 90 },
  { id: 'youtube', label: 'YouTube Shorts', emoji: '▶️', aspect: '9:16', max_seconds: 60 },
  { id: 'youtube_long', label: 'YouTube Video', emoji: '📺', aspect: '16:9', max_seconds: 3600 },
  { id: 'facebook', label: 'Facebook Reels', emoji: '👥', aspect: '4:5', max_seconds: 120 },
  { id: 'x', label: 'X (Twitter)', emoji: '🐦', aspect: '16:9', max_seconds: 140 },
  { id: 'snapchat', label: 'Snapchat Spotlight', emoji: '👻', aspect: '9:16', max_seconds: 60 },
  { id: 'linkedin', label: 'LinkedIn Post', emoji: '💼', aspect: '1:1', max_seconds: 120 },
];

const SPEED_OPTIONS = [0.25, 0.5, 0.75, 1.0, 1.25, 1.5, 2.0, 3.0, 4.0];

export default function Home() {
  const navigate = useNavigate();
  const [platforms, setPlatforms] = useState(FALLBACK_PLATFORMS);
  const [selectedPlatforms, setSelectedPlatforms] = useState(['instagram', 'youtube', 'x', 'linkedin']);

  const [uploaded, setUploaded] = useState(null);
  const [localFile, setLocalFile] = useState(null);

  const [purpose, setPurpose] = useState('general');
  const [tone, setTone] = useState('educational');
  const [language, setLanguage] = useState('english');
  const [reframe, setReframe] = useState('blur');
  const [maxClips, setMaxClips] = useState(5);
  const [minClipSec, setMinClipSec] = useState(15);
  const [maxClipSec, setMaxClipSec] = useState(60);
  const [defaultSpeed, setDefaultSpeed] = useState(1.0);
  const [preservePitch, setPreservePitch] = useState(true);
  const [platformSpeeds, setPlatformSpeeds] = useState({});
  const [showPerPlatformSpeed, setShowPerPlatformSpeed] = useState(false);

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    getPlatforms()
      .then((res) => {
        if (Array.isArray(res?.platforms) && res.platforms.length) {
          setPlatforms(res.platforms);
        }
      })
      .catch(() => {});
  }, []);

  const handleSubmit = async () => {
    if (!uploaded?.job_id) {
      setError('Please upload a file or paste a media link first.');
      return;
    }
    if (minClipSec >= maxClipSec) {
      setError('Min clip length must be strictly smaller than max clip length.');
      return;
    }
    setError('');
    setSubmitting(true);
    try {
      const cleanedSpeeds = {};
      Object.entries(platformSpeeds).forEach(([pid, val]) => {
        if (selectedPlatforms.includes(pid) && val) {
          cleanedSpeeds[pid] = Number(val);
        }
      });

      await startProcessing({
        job_id: uploaded.job_id,
        platforms: selectedPlatforms,
        purpose,
        tone,
        language,
        max_clips: Number(maxClips),
        min_clip_seconds: Number(minClipSec),
        max_clip_seconds: Number(maxClipSec),
        reframe,
        default_speed: Number(defaultSpeed),
        platform_speeds: cleanedSpeeds,
        preserve_pitch: preservePitch,
      });
      navigate(`/results/${uploaded.job_id}`);
    } catch (err) {
      setError(err.message || 'Could not start repurposing pipeline.');
      setSubmitting(false);
    }
  };

  return (
    <div>
      {/* Hero Section */}
      <section style={{ maxWidth: '1200px', margin: '0 auto', padding: '2.5rem 1.5rem 1rem' }}>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(310px, 1fr))',
            gap: '2.5rem',
            alignItems: 'center',
          }}
        >
          <div>
            <span className="brutal-badge" style={{ marginBottom: '1rem', backgroundColor: 'var(--color-latte)' }}>
              <Sparkles size={14} />
              Topic-Keyword Smart Repurposer
            </span>
            <h1 style={{ fontSize: 'clamp(2.2rem, 4.5vw, 3.5rem)', fontWeight: 800, lineHeight: 1.06, marginBottom: '1rem' }}>
              One Upload.{' '}
              <span style={{ color: 'var(--color-caramel)' }}>Every Platform.</span>
            </h1>
            <p style={{ fontSize: '1.06rem', color: 'var(--text-muted)', marginBottom: '1.4rem', maxWidth: '530px' }}>
              Social-26 extracts core topic keywords first, cuts clean sentence-aligned clips around them, tunes playback speed (`0.25x–4x`), and builds platform posts, quizzes, and hooks automatically.
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.55rem' }}>
              <span className="brutal-badge">
                <Tag size={13} /> Topic-First Keywords
              </span>
              <span className="brutal-badge">
                <Gauge size={13} /> 0.25x – 4x Pitch-Safe Speed
              </span>
              <span className="brutal-badge">
                <BookOpen size={13} /> Quiz + Viral Hooks
              </span>
            </div>
          </div>

          <HeroArt />
        </div>
      </section>

      {/* Marquee Ribbon */}
      <div className="marquee-container">
        <div className="marquee-track">
          <span>
            ⚡ KEYWORD-GUIDED CLIPPING &bull; 0.25X–4X SPEED ENGINE &bull; INSTAGRAM REELS &bull; YOUTUBE SHORTS &bull; X THREADS &bull; LINKEDIN CAROUSELS &bull; STUDY QUIZZES &bull;&nbsp;
          </span>
          <span>
            ⚡ KEYWORD-GUIDED CLIPPING &bull; 0.25X–4X SPEED ENGINE &bull; INSTAGRAM REELS &bull; YOUTUBE SHORTS &bull; X THREADS &bull; LINKEDIN CAROUSELS &bull; STUDY QUIZZES &bull;&nbsp;
          </span>
        </div>
      </div>

      {/* Main Studio Container */}
      <section style={{ maxWidth: '1100px', margin: '0 auto 4rem', padding: '0 1.5rem' }}>
        {/* 3-Step Workflow Stepper */}
        <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.65rem', justifyContent: 'center', marginBottom: '1.25rem' }}>
          <span
            className="studio-step-pill"
            style={{
              backgroundColor: uploaded ? 'var(--color-matcha)' : 'var(--color-caramel)',
              color: uploaded ? '#1D110B' : '#FFFBF3',
            }}
          >
            {uploaded ? <Check size={14} strokeWidth={3} /> : '1.'} Upload Media / Notes
          </span>
          <span
            className="studio-step-pill"
            style={{
              backgroundColor: uploaded ? 'var(--color-caramel)' : 'var(--surface)',
              color: uploaded ? '#FFFBF3' : 'var(--text)',
            }}
          >
            2. Mode &amp; Platforms ({selectedPlatforms.length})
          </span>
          <span className="studio-step-pill" style={{ backgroundColor: 'var(--surface)', color: 'var(--text)' }}>
            3. Clip Cuts &amp; Speed ({defaultSpeed}x)
          </span>
        </div>

        <div className="brutal-card">
          {/* Step 1: Source Input */}
          <div style={{ marginBottom: '1.75rem' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.85rem', flexWrap: 'wrap', gap: '0.5rem' }}>
              <h2 style={{ fontSize: '1.2rem', fontWeight: 800 }}>1. Source Media or Document</h2>
              <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>MP4 • MP3 • PDF • DOCX • YouTube</span>
            </div>

            {!uploaded ? (
              <UploadBox
                onUploaded={(res, rawFile) => {
                  setUploaded(res);
                  setLocalFile(rawFile);
                  setError('');
                }}
              />
            ) : (
              <FilePreview
                uploaded={uploaded}
                localFile={localFile}
                onClear={() => {
                  setUploaded(null);
                  setLocalFile(null);
                }}
              />
            )}
          </div>

          {/* Step 2: Dual-Purpose Mode Selector */}
          <div style={{ marginBottom: '1.75rem' }}>
            <h2 style={{ fontSize: '1.2rem', fontWeight: 800, marginBottom: '0.85rem' }}>2. Content Intelligence Mode</h2>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(250px, 1fr))', gap: '0.9rem' }}>
              <button
                type="button"
                onClick={() => setPurpose('general')}
                className="brutal-card-interactive"
                style={{
                  textAlign: 'left',
                  padding: '1.1rem',
                  borderRadius: '14px',
                  border: '2.5px solid var(--border)',
                  backgroundColor: purpose === 'general' ? 'var(--color-latte)' : 'var(--surface)',
                  boxShadow: purpose === 'general' ? '4px 4px 0 var(--border)' : '2px 2px 0 var(--border)',
                  cursor: 'pointer',
                  color: 'var(--text)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem' }}>
                    <Rocket size={18} color="var(--color-caramel)" />
                    <span>General &amp; Creator Mode</span>
                  </div>
                  {purpose === 'general' && (
                    <span className="brutal-badge" style={{ backgroundColor: 'var(--color-matcha)', color: '#1D110B', fontSize: '0.7rem' }}>
                      Selected
                    </span>
                  )}
                </div>
                <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Topic-focused viral hooks, storytelling captions, and growth CTAs for creators &amp; brands.
                </p>
              </button>

              <button
                type="button"
                onClick={() => setPurpose('educational')}
                className="brutal-card-interactive"
                style={{
                  textAlign: 'left',
                  padding: '1.1rem',
                  borderRadius: '14px',
                  border: '2.5px solid var(--border)',
                  backgroundColor: purpose === 'educational' ? 'var(--color-latte)' : 'var(--surface)',
                  boxShadow: purpose === 'educational' ? '4px 4px 0 var(--border)' : '2px 2px 0 var(--border)',
                  cursor: 'pointer',
                  color: 'var(--text)',
                }}
              >
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.35rem' }}>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem' }}>
                    <BookOpen size={18} color="var(--color-caramel)" />
                    <span>Educational &amp; Study Mode</span>
                  </div>
                  {purpose === 'educational' && (
                    <span className="brutal-badge" style={{ backgroundColor: 'var(--color-matcha)', color: '#1D110B', fontSize: '0.7rem' }}>
                      Selected
                    </span>
                  )}
                </div>
                <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Isolates concept definitions, revision cheat sheets, MCQs with explanations, and key terms.
                </p>
              </button>
            </div>
          </div>

          <PlatformSelector
            platforms={platforms}
            selected={selectedPlatforms}
            onChange={setSelectedPlatforms}
          />

          {/* Step 3: Tone, Boundaries & Speed Settings */}
          <div className="studio-section">
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
              <Sliders size={18} color="var(--color-caramel)" />
              <h2 style={{ fontSize: '1.12rem', fontWeight: 800 }}>3. Tone, Framing, Clip Cuts &amp; Speed</h2>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem', marginBottom: '1.25rem' }}>
              <div>
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.3rem' }}>
                  Caption Tone
                </label>
                <select value={tone} onChange={(e) => setTone(e.target.value)} className="brutal-input">
                  <option value="educational">Educational &amp; Clear</option>
                  <option value="professional">Executive / Professional</option>
                  <option value="genz">Gen-Z / Crisp Hook</option>
                  <option value="storytelling">Storytelling</option>
                  <option value="inspirational">Inspirational</option>
                  <option value="funny">Witty / Fun</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.3rem' }}>
                  Caption Language
                </label>
                <select value={language} onChange={(e) => setLanguage(e.target.value)} className="brutal-input">
                  <option value="english">English</option>
                  <option value="hinglish">Hinglish (Hindi + English)</option>
                  <option value="hindi">Hindi (Devanagari)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.3rem' }}>
                  Video Reframe Mode
                </label>
                <select value={reframe} onChange={(e) => setReframe(e.target.value)} className="brutal-input">
                  <option value="blur">Blurred Background (Preserve Slides)</option>
                  <option value="crop">Center Smart Crop</option>
                  <option value="fit">Fit Inside Letterbox</option>
                </select>
              </div>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem', marginBottom: '1.25rem' }}>
              <div>
                <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.35rem' }}>
                  <span>Max Clips to Cut</span>
                  <span className="brutal-badge" style={{ fontSize: '0.72rem', padding: '0.1rem 0.5rem' }}>{maxClips}</span>
                </label>
                <input type="range" min="1" max="12" value={maxClips} onChange={(e) => setMaxClips(Number(e.target.value))} style={{ width: '100%' }} />
              </div>

              <div>
                <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.35rem' }}>
                  <span>Min Clip Duration</span>
                  <span className="brutal-badge" style={{ fontSize: '0.72rem', padding: '0.1rem 0.5rem' }}>{minClipSec}s</span>
                </label>
                <input type="range" min="5" max="60" value={minClipSec} onChange={(e) => setMinClipSec(Number(e.target.value))} style={{ width: '100%' }} />
              </div>

              <div>
                <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.84rem', marginBottom: '0.35rem' }}>
                  <span>Max Clip Duration</span>
                  <span className="brutal-badge" style={{ fontSize: '0.72rem', padding: '0.1rem 0.5rem' }}>{maxClipSec}s</span>
                </label>
                <input type="range" min="15" max="180" value={maxClipSec} onChange={(e) => setMaxClipSec(Number(e.target.value))} style={{ width: '100%' }} />
              </div>
            </div>

            {/* Speed & Pitch */}
            <div style={{ borderTop: '2px dashed var(--border)', paddingTop: '1rem' }}>
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem', marginBottom: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Gauge size={17} color="var(--color-caramel)" />
                  <span style={{ fontWeight: 800, fontSize: '0.92rem' }}>Default Clip Speed</span>
                </div>

                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer', fontSize: '0.84rem', fontWeight: 700 }}>
                  <input
                    type="checkbox"
                    checked={preservePitch}
                    onChange={(e) => setPreservePitch(e.target.checked)}
                    style={{ width: '16px', height: '16px', accentColor: 'var(--color-caramel)' }}
                  />
                  <span>Preserve Vocal Pitch (atempo)</span>
                </label>
              </div>

              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.8rem' }}>
                {SPEED_OPTIONS.map((spd) => {
                  const active = Math.abs(defaultSpeed - spd) < 0.01;
                  return (
                    <button
                      key={spd}
                      type="button"
                      onClick={() => setDefaultSpeed(spd)}
                      className={`brutal-btn ${active ? '' : 'brutal-btn-secondary'}`}
                      style={{ padding: '0.32rem 0.72rem', fontSize: '0.8rem', borderWidth: '2px' }}
                    >
                      {spd}x
                    </button>
                  );
                })}
              </div>

              <button
                type="button"
                onClick={() => setShowPerPlatformSpeed((v) => !v)}
                className="brutal-btn brutal-btn-secondary"
                style={{ padding: '0.32rem 0.75rem', fontSize: '0.78rem' }}
              >
                {showPerPlatformSpeed ? <ChevronUp size={14} /> : <ChevronDown size={14} />}
                <span>Per-Platform Speed Overrides</span>
              </button>

              {showPerPlatformSpeed && selectedPlatforms.length > 0 && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(175px, 1fr))', gap: '0.65rem', marginTop: '0.85rem' }}>
                  {selectedPlatforms.map((pid) => {
                    const spec = platforms.find((p) => p.id === pid);
                    return (
                      <div key={pid} style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <label style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                          {spec?.emoji} {spec?.label || pid}
                        </label>
                        <select
                          value={platformSpeeds[pid] ?? ''}
                          onChange={(e) =>
                            setPlatformSpeeds((prev) => ({
                              ...prev,
                              [pid]: e.target.value ? Number(e.target.value) : undefined,
                            }))
                          }
                          className="brutal-input"
                          style={{ padding: '0.35rem 0.55rem', fontSize: '0.82rem' }}
                        >
                          <option value="">Default ({defaultSpeed}x)</option>
                          {SPEED_OPTIONS.map((s) => (
                            <option key={s} value={s}>
                              {s}x
                            </option>
                          ))}
                        </select>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>

          {error && (
            <div
              style={{
                marginBottom: '1.15rem',
                padding: '0.8rem 1rem',
                borderRadius: '12px',
                border: '2px solid var(--color-berry)',
                backgroundColor: 'var(--color-blush)',
                color: '#1D110B',
                fontWeight: 700,
                fontSize: '0.9rem',
              }}
            >
              {error}
            </div>
          )}

          <div style={{ display: 'flex', justifyContent: 'center' }}>
            <button
              type="button"
              onClick={handleSubmit}
              disabled={submitting}
              className="brutal-btn"
              style={{ fontSize: '1.12rem', padding: '0.95rem 2.5rem' }}
            >
              {submitting ? <Loader2 size={20} className="spin" /> : <Zap size={20} fill="#FFFBF3" />}
              <span>{submitting ? 'Analyzing Topics & Starting...' : 'Analyze Keywords & Repurpose'}</span>
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
