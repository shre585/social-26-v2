import React, { useEffect, useState } from 'react';
import { Download, Edit3, FileText, Loader2, Save, X } from 'lucide-react';
import { resolveApiUrl, updateClipContent } from '../services/api';
import CopyButton from './CopyButton';

export default function ResultCard({
  jobId,
  clipId,
  platformId,
  platformData,
  platformMeta,
  srtUrl,
  onSaved,
}) {
  const content = platformData?.content || {};
  const media = platformData?.media || null;
  const [editing, setEditing] = useState(false);
  const [title, setTitle] = useState(content.title || '');
  const [caption, setCaption] = useState(content.caption || '');
  const [hashtagsRaw, setHashtagsRaw] = useState((content.hashtags || []).join(' '));
  const [saving, setSaving] = useState(false);
  const [err, setErr] = useState('');

  useEffect(() => {
    setTitle(content.title || '');
    setCaption(content.caption || '');
    setHashtagsRaw((content.hashtags || []).join(' '));
    setEditing(false);
    setErr('');
  }, [platformId, content.title, content.caption, content.hashtags]);

  const fullText =
    content.text ||
    [title, caption, (content.hashtags || []).join(' ')].filter(Boolean).join('\n\n');

  const charLimit = platformMeta?.caption_limit || platformMeta?.post_limit || 2200;
  const currentLength = fullText.length;

  const handleSave = async () => {
    setSaving(true);
    setErr('');
    try {
      const tags = hashtagsRaw
        .split(/[\s,]+/)
        .map((t) => t.trim())
        .filter(Boolean);
      const res = await updateClipContent(jobId, clipId, platformId, {
        title,
        caption,
        hashtags: tags,
      });
      setEditing(false);
      if (onSaved) onSaved(res.content);
    } catch (e) {
      setErr(e.message || 'Failed to save changes.');
    } finally {
      setSaving(false);
    }
  };

  return (
    <div
      style={{
        border: '2px solid var(--border)',
        borderRadius: '14px',
        padding: '1.15rem',
        backgroundColor: 'var(--color-foam)',
      }}
    >
      <div
        style={{
          display: 'flex',
          justifyContent: 'space-between',
          alignItems: 'center',
          flexWrap: 'wrap',
          gap: '0.6rem',
          marginBottom: '0.85rem',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}>
          <span style={{ fontSize: '1.2rem' }}>{platformMeta?.emoji || '✨'}</span>
          <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem' }}>
            {platformMeta?.label || platformId}
          </span>
          <span
            className="brutal-badge"
            style={{
              fontSize: '0.72rem',
              backgroundColor: currentLength > charLimit ? 'var(--color-blush)' : 'var(--color-latte)',
              color: '#1D110B',
            }}
          >
            {currentLength} / {charLimit} chars
          </span>
        </div>

        <div style={{ display: 'flex', gap: '0.45rem', flexWrap: 'wrap' }}>
          <CopyButton text={fullText} label="Copy Post" />
          <button
            type="button"
            onClick={() => setEditing((e) => !e)}
            className="brutal-btn brutal-btn-secondary"
            style={{ padding: '0.45rem 0.75rem', fontSize: '0.82rem' }}
          >
            {editing ? <X size={14} /> : <Edit3 size={14} />}
            <span>{editing ? 'Cancel' : 'Edit'}</span>
          </button>
          {media?.download && (
            <a
              href={resolveApiUrl(media.download)}
              className="brutal-btn"
              style={{ padding: '0.45rem 0.85rem', fontSize: '0.82rem' }}
              download
            >
              <Download size={14} />
              <span>Download Clip</span>
            </a>
          )}
          {srtUrl && (
            <a
              href={resolveApiUrl(srtUrl)}
              className="brutal-btn brutal-btn-secondary"
              style={{ padding: '0.45rem 0.75rem', fontSize: '0.82rem' }}
              download
            >
              <FileText size={14} />
              <span>.SRT</span>
            </a>
          )}
        </div>
      </div>

      {editing ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
          <div>
            <label style={{ display: 'block', fontWeight: 700, fontSize: '0.8rem', marginBottom: '0.25rem' }}>
              Headline / Hook Title
            </label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              className="brutal-input"
            />
          </div>
          <div>
            <label style={{ display: 'block', fontWeight: 700, fontSize: '0.8rem', marginBottom: '0.25rem' }}>
              Body Caption
            </label>
            <textarea
              rows={4}
              value={caption}
              onChange={(e) => setCaption(e.target.value)}
              className="brutal-input"
              style={{ resize: 'vertical' }}
            />
          </div>
          <div>
            <label style={{ display: 'block', fontWeight: 700, fontSize: '0.8rem', marginBottom: '0.25rem' }}>
              Hashtags
            </label>
            <input
              type="text"
              value={hashtagsRaw}
              onChange={(e) => setHashtagsRaw(e.target.value)}
              className="brutal-input"
            />
          </div>
          {err && (
            <div style={{ color: 'var(--color-berry)', fontWeight: 700, fontSize: '0.82rem' }}>{err}</div>
          )}
          <div>
            <button type="button" onClick={handleSave} disabled={saving} className="brutal-btn">
              {saving ? <Loader2 size={15} className="spin" /> : <Save size={15} />}
              <span>{saving ? 'Saving...' : 'Save Changes'}</span>
            </button>
          </div>
        </div>
      ) : (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.6rem' }}>
          {content.title && (
            <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.05rem', color: 'var(--text)' }}>
              {content.title}
            </div>
          )}
          <div style={{ whiteSpace: 'pre-wrap', fontSize: '0.94rem', color: 'var(--text)', lineHeight: 1.55 }}>
            {content.caption || fullText}
          </div>
          {Array.isArray(content.hashtags) && content.hashtags.length > 0 && (
            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.35rem', marginTop: '0.25rem' }}>
              {content.hashtags.map((tag, i) => (
                <span key={i} className="brutal-badge" style={{ fontSize: '0.74rem', backgroundColor: 'var(--color-latte)' }}>
                  {tag.startsWith('#') ? tag : `#${tag}`}
                </span>
              ))}
            </div>
          )}
          {platformMeta?.tip && (
            <div style={{ marginTop: '0.35rem', fontSize: '0.8rem', color: 'var(--text-muted)', fontStyle: 'italic' }}>
              💡 Tip: {platformMeta.tip}
            </div>
          )}
        </div>
      )}
    </div>
  );
}
