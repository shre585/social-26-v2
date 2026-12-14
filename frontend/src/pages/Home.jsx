import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { BookOpen, Gauge, Loader2, Rocket, Sliders, Sparkles, Zap } from 'lucide-react';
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

  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');

  useEffect(() => {
    getPlatforms()
      .then((res) => {
        if (Array.isArray(res?.platforms) && res.platforms.length) {
          setPlatforms(res.platforms);
        }
      })
      .catch(() => {
        // Fallback platform specs already initialized
      });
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
      <section style={{ maxWidth: '1240px', margin: '0 auto', padding: '2.5rem 1.5rem 1rem' }}>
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
              General &amp; Educational AI Repurposer
            </span>
            <h1 style={{ fontSize: 'clamp(2.2rem, 4.5vw, 3.4rem)', fontWeight: 800, lineHeight: 1.08, marginBottom: '1rem' }}>
              One Upload.{' '}
              <span style={{ color: 'var(--color-caramel)' }}>Every Platform.</span>
            </h1>
            <p style={{ fontSize: '1.08rem', color: 'var(--text-muted)', marginBottom: '1.5rem', maxWidth: '540px' }}>
              Turn lectures, podcasts, tutorials, PDFs, or YouTube videos into topic-aligned short clips, quizzes, newsletters, threads, and speed-tuned social posts in seconds.
            </p>
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem' }}>
              <span className="brutal-badge">Sentence-Boundary Clipping</span>
              <span className="brutal-badge">0.25x – 4x Speed Engine</span>
              <span className="brutal-badge">Study Quiz + Viral Hooks</span>
            </div>
          </div>

          <HeroArt />
        </div>
      </section>

      {/* Marquee Ribbon */}
      <div className="marquee-container">
        <div className="marquee-track">
          <span>
            ⚡ SENTENCE-SNAPPED CLIPS &bull; 0.25X TO 4X SPEED CONTROL &bull; INSTAGRAM REELS &bull; YOUTUBE SHORTS &bull; X THREADS &bull; LINKEDIN CAROUSELS &bull; INTERACTIVE STUDY QUIZZES &bull;&nbsp;
          </span>
          <span>
            ⚡ SENTENCE-SNAPPED CLIPS &bull; 0.25X TO 4X SPEED CONTROL &bull; INSTAGRAM REELS &bull; YOUTUBE SHORTS &bull; X THREADS &bull; LINKEDIN CAROUSELS &bull; INTERACTIVE STUDY QUIZZES &bull;&nbsp;
          </span>
        </div>
      </div>

      {/* Main Studio Card */}
      <section style={{ maxWidth: '1080px', margin: '0 auto 4rem', padding: '0 1.5rem' }}>
        <div className="brutal-card">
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

          {/* Dual-Purpose Mode Selector */}
          <div style={{ marginBottom: '1.75rem' }}>
            <label style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.1rem', display: 'block', marginBottom: '0.75rem' }}>
              Content Intelligence Mode
            </label>
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.85rem' }}>
              <button
                type="button"
                onClick={() => setPurpose('general')}
                style={{
                  textAlign: 'left',
                  padding: '1rem',
                  borderRadius: '14px',
                  border: '2.5px solid var(--border)',
                  backgroundColor: purpose === 'general' ? 'var(--color-latte)' : 'var(--surface)',
                  boxShadow: purpose === 'general' ? '4px 4px 0 var(--border)' : '2px 2px 0 var(--border)',
                  cursor: 'pointer',
                  color: 'var(--text)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem', marginBottom: '0.25rem' }}>
                  <Rocket size={18} color="var(--color-caramel)" />
                  <span>General &amp; Creator Mode</span>
                </div>
                <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Viral hooks, high-retention storytelling, punchy headlines, and growth CTAs for creators &amp; brands.
                </p>
              </button>

              <button
                type="button"
                onClick={() => setPurpose('educational')}
                style={{
                  textAlign: 'left',
                  padding: '1rem',
                  borderRadius: '14px',
                  border: '2.5px solid var(--border)',
                  backgroundColor: purpose === 'educational' ? 'var(--color-latte)' : 'var(--surface)',
                  boxShadow: purpose === 'educational' ? '4px 4px 0 var(--border)' : '2px 2px 0 var(--border)',
                  cursor: 'pointer',
                  color: 'var(--text)',
                }}
              >
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem', marginBottom: '0.25rem' }}>
                  <BookOpen size={18} color="var(--color-caramel)" />
                  <span>Educational &amp; Study Mode</span>
                </div>
                <p style={{ fontSize: '0.84rem', color: 'var(--text-muted)' }}>
                  Concept-focused clips, revision cheat sheets, MCQs with explanations, and structured notes.
                </p>
              </button>
            </div>
          </div>

          <PlatformSelector
            platforms={platforms}
            selected={selectedPlatforms}
            onChange={setSelectedPlatforms}
          />

          {/* Pipeline Configuration Grid */}
          <div
            style={{
              border: '2px solid var(--border)',
              borderRadius: '16px',
              padding: '1.25rem',
              backgroundColor: 'var(--surface)',
              marginBottom: '1.75rem',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '1rem' }}>
              <Sliders size={18} color="var(--color-caramel)" />
              <h3 style={{ fontSize: '1.05rem', fontWeight: 800 }}>Tone, Framing &amp; Speed Settings</h3>
            </div>

            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem', marginBottom: '1.15rem' }}>
              <div>
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.3rem' }}>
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
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.3rem' }}>
                  Caption Language
                </label>
                <select value={language} onChange={(e) => setLanguage(e.target.value)} className="brutal-input">
                  <option value="english">English</option>
                  <option value="hinglish">Hinglish (Hindi + English)</option>
                  <option value="hindi">Hindi (Devanagari)</option>
                </select>
              </div>

              <div>
                <label style={{ display: 'block', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.3rem' }}>
                  Video Reframe Mode
                </label>
                <select value={reframe} onChange={(e) => setReframe(e.target.value)} className="brutal-input">
                  <option value="blur">Blurred Background (Preserve Slides)</option>
                  <option value="crop">Center Smart Crop</option>
                  <option value="fit">Fit Inside Letterbox</option>
                </select>
              </div>
            </div>

            {/* Sliders */}
            <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))', gap: '1rem', marginBottom: '1.15rem' }}>
              <div>
                <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
                  <span>Max Clips to Cut</span>
                  <span>{maxClips} clips</span>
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
                  <span>{minClipSec}s</span>
                </label>
                <input
                  type="range"
                  min="5"
                  max="60"
                  value={minClipSec}
                  onChange={(e) => setMinClipSec(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--color-caramel)' }}
                />
              </div>

              <div>
                <label style={{ display: 'flex', justifyContent: 'space-between', fontWeight: 700, fontSize: '0.85rem', marginBottom: '0.25rem' }}>
                  <span>Max Clip Duration</span>
                  <span>{maxClipSec}s</span>
                </label>
                <input
                  type="range"
                  min="15"
                  max="180"
                  value={maxClipSec}
                  onChange={(e) => setMaxClipSec(Number(e.target.value))}
                  style={{ width: '100%', accentColor: 'var(--color-caramel)' }}
                />
              </div>
            </div>

            {/* Speed & Pitch Controls */}
            <div
              style={{
                borderTop: '2px dashed var(--border)',
                paddingTop: '1rem',
                display: 'flex',
                flexDirection: 'column',
                gap: '0.85rem',
              }}
            >
              <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', flexWrap: 'wrap', gap: '0.75rem' }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                  <Gauge size={17} color="var(--color-caramel)" />
                  <span style={{ fontWeight: 800, fontSize: '0.92rem' }}>Default Clip Render Speed</span>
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

              <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem' }}>
                {SPEED_OPTIONS.map((spd) => {
                  const active = Math.abs(defaultSpeed - spd) < 0.01;
                  return (
                    <button
                      key={spd}
                      type="button"
                      onClick={() => setDefaultSpeed(spd)}
                      className={`brutal-btn ${active ? '' : 'brutal-btn-secondary'}`}
                      style={{ padding: '0.3rem 0.7rem', fontSize: '0.8rem', borderWidth: '2px' }}
                    >
                      {spd}x
                    </button>
                  );
                })}
              </div>

              {/* Optional Per-Platform Speed Overrides */}
              {selectedPlatforms.length > 0 && (
                <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(175px, 1fr))', gap: '0.6rem' }}>
                  {selectedPlatforms.map((pid) => {
                    const spec = platforms.find((p) => p.id === pid);
                    return (
                      <div key={pid} style={{ display: 'flex', flexDirection: 'column', gap: '0.2rem' }}>
                        <label style={{ fontSize: '0.75rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                          {spec?.emoji} {spec?.label || pid} Speed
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
                padding: '0.75rem 1rem',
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
              style={{ fontSize: '1.12rem', padding: '0.9rem 2.3rem' }}
            >
              {submitting ? <Loader2 size={20} className="spin" /> : <Zap size={20} fill="#FFFBF3" />}
              <span>{submitting ? 'Starting Pipeline...' : 'Repurpose Content'}</span>
            </button>
          </div>
        </div>
      </section>
    </div>
  );
}
