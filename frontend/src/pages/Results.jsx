import React, { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ChevronDown,
  ChevronUp,
  Clock,
  Download,
  FileText,
  Film,
  Gauge,
  Share2,
  Tag,
  Trash2,
} from 'lucide-react';
import AIStatus from '../components/AIStatus';
import ClipCard from '../components/ClipCard';
import ClipEditor from '../components/ClipEditor';
import ExtrasPanel from '../components/ExtrasPanel';
import Loader from '../components/Loader';
import ProcessingStatus from '../components/ProcessingStatus';
import SpeedControl from '../components/SpeedControl';
import SpeedPreview from '../components/SpeedPreview';
import TopicTimeline from '../components/TopicTimeline';
import {
  deleteJob,
  getDownloadAllUrl,
  getPlatforms,
  getResults,
  getStatus,
  resolveApiUrl,
} from '../services/api';

function fmtDuration(sec) {
  const s = Math.max(0, Math.round(sec || 0));
  const m = Math.floor(s / 60);
  const r = s % 60;
  return m > 0 ? `${m}m ${r}s` : `${r}s`;
}

export default function Results() {
  const { jobId } = useParams();
  const navigate = useNavigate();

  const [statusData, setStatusData] = useState(null);
  const [results, setResults] = useState(null);
  const [platformsMap, setPlatformsMap] = useState({});
  const [error, setError] = useState('');
  const [topicFilter, setTopicFilter] = useState('');
  const [showFullSpeed, setShowFullSpeed] = useState(false);
  const [fullSpeedPreview, setFullSpeedPreview] = useState(1.0);
  const [fullPitch, setFullPitch] = useState(true);
  const [fullSpeedOutput, setFullSpeedOutput] = useState(null);
  const [showTranscript, setShowTranscript] = useState(false);

  const errCountRef = useRef(0);
  const pollTimerRef = useRef(null);

  const fetchResultsData = useCallback(async () => {
    try {
      const data = await getResults(jobId);
      setResults(data);
      const latestOrig = data?.speed_settings?.original;
      if (latestOrig) {
        setFullSpeedOutput(latestOrig);
        setFullSpeedPreview(latestOrig.speed || 1.0);
        setFullPitch(latestOrig.preserve_pitch ?? true);
      }
      setError('');
    } catch (err) {
      setError(err.message || 'Unable to load results.');
    }
  }, [jobId]);

  useEffect(() => {
    getPlatforms()
      .then((res) => {
        const map = {};
        (res?.platforms || []).forEach((p) => {
          map[p.id] = p;
        });
        setPlatformsMap(map);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    let active = true;
    errCountRef.current = 0;

    const poll = async () => {
      if (!active) return;
      try {
        const st = await getStatus(jobId);
        if (!active) return;
        errCountRef.current = 0;
        setStatusData(st);
        setError('');

        if (st.status === 'completed') {
          await fetchResultsData();
          return;
        }
        if (st.status === 'failed') {
          return;
        }
      } catch (err) {
        if (!active) return;
        if (err.status === 404) {
          setError('Job not found or expired on server.');
          return;
        }
        errCountRef.current += 1;
        if (errCountRef.current >= 24) {
          setError(err.message || 'Lost connection to backend server after multiple retries.');
          return;
        }
      }
      if (active) {
        pollTimerRef.current = setTimeout(poll, 2000);
      }
    };

    poll();
    return () => {
      active = false;
      if (pollTimerRef.current) clearTimeout(pollTimerRef.current);
    };
  }, [jobId, fetchResultsData]);

  const handleDelete = async () => {
    if (!window.confirm('Delete this job and all generated clips from storage?')) return;
    try {
      await deleteJob(jobId);
      navigate('/dashboard');
    } catch (err) {
      setError(err.message || 'Delete failed.');
    }
  };

  if (error) {
    return (
      <div style={{ maxWidth: '720px', margin: '3rem auto', padding: '0 1.5rem' }}>
        <div
          className="brutal-card"
          style={{
            backgroundColor: 'var(--color-blush)',
            borderColor: 'var(--color-berry)',
            color: '#1D110B',
          }}
        >
          <h2 style={{ color: '#B8473F', marginBottom: '0.5rem', fontSize: '1.4rem' }}>Unable to load results</h2>
          <p style={{ fontWeight: 700, marginBottom: '1.25rem' }}>{error}</p>
          <Link to="/" className="brutal-btn">
            <ArrowLeft size={16} />
            <span>Return to Upload</span>
          </Link>
        </div>
      </div>
    );
  }

  if (!statusData) {
    return (
      <div style={{ maxWidth: '720px', margin: '4rem auto', textAlign: 'center' }}>
        <Loader text="Connecting to pipeline status..." />
      </div>
    );
  }

  if (statusData.status !== 'completed' || !results) {
    return (
      <div style={{ maxWidth: '900px', margin: '1rem auto', padding: '0 1.5rem' }}>
        <ProcessingStatus status={statusData} />
      </div>
    );
  }

  const allClips = results.clips || [];
  const filteredClips = topicFilter ? allClips.filter((c) => c.topic === topicFilter) : allClips;
  const isMedia = results.kind === 'video' || results.kind === 'audio';
  const origDur = results.metadata?.original_duration || results.metadata?.duration || 0;

  return (
    <div style={{ maxWidth: '1160px', margin: '0 auto', padding: '2rem 1.5rem 4rem' }}>
      {/* Top Action Bar */}
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.75rem',
          marginBottom: '1.5rem',
        }}
      >
        <Link to="/" className="brutal-btn brutal-btn-secondary" style={{ fontSize: '0.88rem' }}>
          <ArrowLeft size={16} />
          <span>New Upload</span>
        </Link>

        <div style={{ display: 'flex', gap: '0.65rem', flexWrap: 'wrap' }}>
          {isMedia && (
            <button
              type="button"
              onClick={() => setShowFullSpeed((s) => !s)}
              className="brutal-btn brutal-btn-secondary"
              style={{ fontSize: '0.88rem' }}
            >
              <Gauge size={16} />
              <span>{showFullSpeed ? 'Hide Full Speed Panel' : 'Full Video Speed (0.25x–4x)'}</span>
            </button>
          )}
          <a href={getDownloadAllUrl(jobId)} className="brutal-btn" style={{ fontSize: '0.88rem' }}>
            <Download size={16} />
            <span>Download All (.zip)</span>
          </a>
          <button
            type="button"
            onClick={handleDelete}
            className="brutal-btn brutal-btn-secondary"
            style={{ fontSize: '0.88rem', color: 'var(--color-berry)' }}
          >
            <Trash2 size={16} />
            <span>Delete</span>
          </button>
        </div>
      </div>

      {/* Overview Header */}
      <div className="brutal-card" style={{ marginBottom: '1.5rem' }}>
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.5rem' }}>
          <span className="brutal-badge">{results.kind?.toUpperCase()}</span>
          <span className="brutal-badge" style={{ backgroundColor: 'var(--color-matcha)', color: '#1D110B' }}>
            {(results.pipeline_config?.purpose || 'general').toUpperCase()} MODE
          </span>
          <span className="brutal-badge">ID: {jobId}</span>
        </div>
        <h1 style={{ fontSize: 'clamp(1.5rem, 3vw, 2.1rem)', fontWeight: 800, marginBottom: '0.6rem', wordBreak: 'break-word' }}>
          {results.filename}
        </h1>
        {results.summary && (
          <p style={{ color: 'var(--text-muted)', fontSize: '0.98rem', lineHeight: 1.55, marginBottom: '0.85rem' }}>
            {results.summary}
          </p>
        )}
        {Array.isArray(results.keywords) && results.keywords.length > 0 && (
          <div
            style={{
              padding: '0.75rem 0.95rem',
              borderRadius: '12px',
              border: '2px solid var(--border)',
              backgroundColor: 'var(--surface)',
              display: 'flex',
              alignItems: 'center',
              flexWrap: 'wrap',
              gap: '0.45rem',
            }}
          >
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.8rem', fontWeight: 800, color: 'var(--text-muted)', marginRight: '0.2rem' }}>
              <Tag size={14} color="var(--color-caramel)" />
              Main Keywords:
            </span>
            {results.keywords.map((kw, i) => (
              <span
                key={i}
                className="brutal-badge"
                style={{
                  fontSize: '0.78rem',
                  backgroundColor: i < 2 ? 'var(--color-matcha)' : 'var(--color-latte)',
                  color: '#1D110B',
                }}
              >
                {String(kw).replace(/^#/, '')}
              </span>
            ))}
          </div>
        )}
      </div>

      {/* AI Engine Diagnostic Banner (only shown on Results page) */}
      <AIStatus
        jobId={jobId}
        provider={results.ai_provider}
        model={results.ai_model}
        aiStatus={results.ai_status}
        onRetried={(updated) => setResults(updated)}
      />

      {results.warning && (
        <div
          style={{
            marginBottom: '1.5rem',
            padding: '0.85rem 1.1rem',
            borderRadius: '14px',
            border: '2px solid var(--border)',
            backgroundColor: 'var(--color-latte)',
            color: '#1D110B',
            fontWeight: 600,
            display: 'flex',
            alignItems: 'center',
            gap: '0.6rem',
          }}
        >
          <AlertTriangle size={18} color="#B8473F" />
          <span>{results.warning}</span>
        </div>
      )}

      {/* Optional Full Media Speed Studio */}
      {isMedia && showFullSpeed && (
        <div className="brutal-card" style={{ marginBottom: '1.75rem' }}>
          <h3 style={{ fontSize: '1.15rem', fontWeight: 800, marginBottom: '0.9rem' }}>
            Full Source Speed Renderer (0.25x – 4x)
          </h3>
          {fullSpeedOutput?.url && (
            <div style={{ marginBottom: '1rem' }}>
              <SpeedPreview
                src={resolveApiUrl(fullSpeedOutput.url)}
                kind={results.kind}
                playbackSpeed={fullSpeedPreview}
                renderedSpeed={fullSpeedOutput.speed || 1.0}
                preservePitch={fullPitch}
                maxHeight="360px"
              />
            </div>
          )}
          <SpeedControl
            jobId={jobId}
            clipId="original"
            originalDuration={origDur}
            initialSpeed={fullSpeedOutput?.speed || 1.0}
            initialPreservePitch={fullPitch}
            previewSpeedValue={fullSpeedPreview}
            onPreviewChange={(spd, pitch) => {
              setFullSpeedPreview(spd);
              setFullPitch(pitch);
            }}
            onApplied={(res) => {
              setFullSpeedOutput(res);
              fetchResultsData();
            }}
          />
          {fullSpeedOutput?.download && (
            <div style={{ marginTop: '0.85rem', display: 'flex', justifyContent: 'flex-end' }}>
              <a href={resolveApiUrl(fullSpeedOutput.download)} className="brutal-btn" download>
                <Download size={15} />
                <span>Download Full Media ({fullSpeedOutput.speed}x)</span>
              </a>
            </div>
          )}
        </div>
      )}

      {/* Stats Grid */}
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(200px, 1fr))',
          gap: '1rem',
          marginBottom: '2rem',
        }}
      >
        <div className="brutal-card" style={{ textAlign: 'center', padding: '1.1rem' }}>
          <Clock size={22} color="var(--color-caramel)" style={{ marginBottom: '0.35rem' }} />
          <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.6rem' }}>
            {fmtDuration(origDur)}
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 800, color: 'var(--text-muted)' }}>SOURCE DURATION</div>
        </div>

        <div className="brutal-card" style={{ textAlign: 'center', padding: '1.1rem' }}>
          <Film size={22} color="var(--color-caramel)" style={{ marginBottom: '0.35rem' }} />
          <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.6rem' }}>
            {allClips.length}
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 800, color: 'var(--text-muted)' }}>HIGHLIGHT CLIPS</div>
        </div>

        <div className="brutal-card" style={{ textAlign: 'center', padding: '1.1rem' }}>
          <Share2 size={22} color="var(--color-caramel)" style={{ marginBottom: '0.35rem' }} />
          <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.6rem' }}>
            {results.pipeline_config?.platforms?.length || 0}
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 800, color: 'var(--text-muted)' }}>PLATFORMS FORMATTED</div>
        </div>

        <div className="brutal-card" style={{ textAlign: 'center', padding: '1.1rem' }}>
          <FileText size={22} color="var(--color-caramel)" style={{ marginBottom: '0.35rem' }} />
          <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.6rem' }}>
            {results.transcript?.length || 0}
          </div>
          <div style={{ fontSize: '0.78rem', fontWeight: 800, color: 'var(--text-muted)' }}>TRANSCRIPT SEGMENTS</div>
        </div>
      </div>

      {/* Topic Timeline */}
      <TopicTimeline
        clips={allClips}
        scenes={results.scenes || []}
        totalDuration={origDur}
        onSelectClip={(cid) => {
          document.getElementById(`clip-card-${cid}`)?.scrollIntoView({ behavior: 'smooth', block: 'start' });
        }}
      />

      {/* Interactive Clip Boundary & Batch Speed Studio */}
      <ClipEditor
        jobId={jobId}
        kind={results.kind}
        config={results.pipeline_config}
        clips={allClips}
        activeTopicFilter={topicFilter}
        onTopicFilterChange={setTopicFilter}
        onUpdated={(maybeData) => {
          if (maybeData?.clips) setResults(maybeData);
          else fetchResultsData();
        }}
      />

      {/* Clips List */}
      <h2 style={{ fontSize: '1.65rem', fontWeight: 800, marginBottom: '1.15rem' }}>
        Platform-Ready Highlight Clips ({filteredClips.length})
      </h2>
      {filteredClips.length === 0 ? (
        <div className="brutal-card" style={{ marginBottom: '2rem', color: 'var(--text-muted)', fontWeight: 600 }}>
          No highlight clips matched the selected topic filter or audio stream.
        </div>
      ) : (
        filteredClips.map((clip) => (
          <ClipCard
            key={clip.id}
            jobId={jobId}
            kind={results.kind}
            clip={clip}
            platformsMeta={platformsMap}
            onRefresh={fetchResultsData}
          />
        ))
      )}

      {/* Extras Panel */}
      <ExtrasPanel extras={results.extras} />

      {/* Collapsible Timestamped Transcript */}
      {Array.isArray(results.transcript) && results.transcript.length > 0 && (
        <div className="brutal-card">
          <button
            type="button"
            onClick={() => setShowTranscript((s) => !s)}
            style={{
              width: '100%',
              display: 'flex',
              justifyContent: 'space-between',
              alignItems: 'center',
              background: 'none',
              border: 'none',
              cursor: 'pointer',
              color: 'var(--text)',
              fontFamily: 'var(--font-heading)',
              fontWeight: 800,
              fontSize: '1.15rem',
            }}
          >
            <span>Timestamped Transcript ({results.transcript.length} segments)</span>
            {showTranscript ? <ChevronUp size={20} /> : <ChevronDown size={20} />}
          </button>

          {showTranscript && (
            <div style={{ marginTop: '1rem', maxHeight: '360px', overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '0.5rem' }}>
              {results.transcript.map((seg, i) => (
                <div
                  key={i}
                  style={{
                    padding: '0.5rem 0.75rem',
                    borderRadius: '8px',
                    backgroundColor: 'var(--surface)',
                    border: '1.5px solid var(--border)',
                    fontSize: '0.88rem',
                  }}
                >
                  <span style={{ fontFamily: 'monospace', fontWeight: 800, color: 'var(--color-caramel)', marginRight: '0.5rem' }}>
                    [{fmtDuration(seg.start)}]
                  </span>
                  <span>{seg.text}</span>
                </div>
              ))}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
