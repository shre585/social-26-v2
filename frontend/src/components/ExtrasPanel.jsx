import React, { useState } from 'react';
import {
  BookOpen,
  CheckCircle2,
  FileText,
  Flame,
  HelpCircle,
  Linkedin,
  ListChecks,
  Mail,
  PlayCircle,
  Search,
  Twitter,
  XCircle,
} from 'lucide-react';
import CopyButton from './CopyButton';

export default function ExtrasPanel({ extras }) {
  if (!extras) return null;

  const {
    blog,
    x_thread,
    linkedin_post,
    seo,
    youtube_chapters,
    study_quiz,
    key_takeaways,
    viral_hook_matrix,
    newsletter_edition,
  } = extras;

  const defaultTab = study_quiz?.length
    ? 'quiz'
    : key_takeaways?.length
      ? 'takeaways'
      : viral_hook_matrix?.length
        ? 'hooks'
        : blog
          ? 'blog'
          : 'thread';

  const [activeTab, setActiveTab] = useState(defaultTab);
  const [selectedAnswers, setSelectedAnswers] = useState({});

  const tabs = [
    ...(study_quiz?.length ? [{ id: 'quiz', label: 'Study Quiz', icon: HelpCircle }] : []),
    ...(key_takeaways?.length ? [{ id: 'takeaways', label: 'Key Takeaways', icon: ListChecks }] : []),
    ...(viral_hook_matrix?.length ? [{ id: 'hooks', label: 'Viral Hooks', icon: Flame }] : []),
    ...(newsletter_edition ? [{ id: 'newsletter', label: 'Newsletter', icon: Mail }] : []),
    ...(blog ? [{ id: 'blog', label: 'Blog Article', icon: FileText }] : []),
    ...(x_thread?.length ? [{ id: 'thread', label: 'X Thread', icon: Twitter }] : []),
    ...(linkedin_post ? [{ id: 'linkedin', label: 'LinkedIn', icon: Linkedin }] : []),
    ...(seo ? [{ id: 'seo', label: 'SEO Metadata', icon: Search }] : []),
    ...(youtube_chapters?.length ? [{ id: 'chapters', label: 'YT Chapters', icon: PlayCircle }] : []),
  ];

  const quizScore = (study_quiz || []).reduce(
    (acc, q, idx) => acc + (selectedAnswers[idx] === q.correct_index ? 1 : 0),
    0
  );

  return (
    <section className="brutal-card" style={{ marginBottom: '2rem' }}>
      <div style={{ display: 'flex', alignItems: 'center', gap: '0.6rem', marginBottom: '1rem' }}>
        <BookOpen size={22} color="var(--color-caramel)" />
        <h2 style={{ fontSize: '1.35rem', fontWeight: 800 }}>Standout Multi-Format Extras</h2>
      </div>

      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', marginBottom: '1.25rem' }}>
        {tabs.map((t) => {
          const Icon = t.icon;
          const active = activeTab === t.id;
          return (
            <button
              key={t.id}
              type="button"
              onClick={() => setActiveTab(t.id)}
              className={`brutal-btn ${active ? '' : 'brutal-btn-secondary'}`}
              style={{ padding: '0.42rem 0.85rem', fontSize: '0.84rem' }}
            >
              <Icon size={15} />
              <span>{t.label}</span>
            </button>
          );
        })}
      </div>

      {/* Study Quiz */}
      {activeTab === 'quiz' && study_quiz && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '1rem', flexWrap: 'wrap', gap: '0.5rem' }}>
            <span className="brutal-badge" style={{ backgroundColor: 'var(--color-matcha)', color: '#1D110B' }}>
              Score: {quizScore} / {study_quiz.length}
            </span>
            <button
              type="button"
              onClick={() => setSelectedAnswers({})}
              className="brutal-btn brutal-btn-secondary"
              style={{ padding: '0.35rem 0.75rem', fontSize: '0.8rem' }}
            >
              Reset Quiz
            </button>
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
            {study_quiz.map((q, qIdx) => {
              const picked = selectedAnswers[qIdx];
              const answered = picked !== undefined;
              return (
                <div
                  key={qIdx}
                  style={{
                    border: '2px solid var(--border)',
                    borderRadius: '14px',
                    padding: '1.1rem',
                    backgroundColor: 'var(--surface)',
                  }}
                >
                  <div style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1rem', marginBottom: '0.75rem' }}>
                    {qIdx + 1}. {q.question}
                  </div>
                  <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(220px, 1fr))', gap: '0.5rem' }}>
                    {(q.options || []).map((opt, oIdx) => {
                      const isCorrect = oIdx === q.correct_index;
                      const isPicked = picked === oIdx;
                      let bg = 'var(--bg)';
                      let fg = 'var(--text)';
                      if (answered && isCorrect) {
                        bg = 'var(--color-matcha)';
                        fg = '#1D110B';
                      } else if (answered && isPicked && !isCorrect) {
                        bg = 'var(--color-blush)';
                        fg = '#1D110B';
                      }
                      return (
                        <button
                          key={oIdx}
                          type="button"
                          onClick={() => setSelectedAnswers((prev) => ({ ...prev, [qIdx]: oIdx }))}
                          style={{
                            textAlign: 'left',
                            padding: '0.65rem 0.85rem',
                            borderRadius: '10px',
                            border: '2px solid var(--border)',
                            backgroundColor: bg,
                            color: fg,
                            fontWeight: 600,
                            fontSize: '0.88rem',
                            cursor: 'pointer',
                            display: 'flex',
                            alignItems: 'center',
                            gap: '0.45rem',
                          }}
                        >
                          {answered && isCorrect && <CheckCircle2 size={15} />}
                          {answered && isPicked && !isCorrect && <XCircle size={15} />}
                          <span>{opt}</span>
                        </button>
                      );
                    })}
                  </div>
                  {answered && q.explanation && (
                    <div style={{ marginTop: '0.75rem', fontSize: '0.85rem', color: 'var(--text-muted)', fontWeight: 600 }}>
                      💡 {q.explanation}
                    </div>
                  )}
                </div>
              );
            })}
          </div>
        </div>
      )}

      {/* Key Takeaways */}
      {activeTab === 'takeaways' && key_takeaways && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.85rem' }}>
            <CopyButton text={key_takeaways.map((t, i) => `${i + 1}. ${t}`).join('\n')} label="Copy Cheat Sheet" />
          </div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: '0.9rem' }}>
            {key_takeaways.map((t, idx) => (
              <div
                key={idx}
                style={{
                  border: '2px solid var(--border)',
                  borderRadius: '12px',
                  padding: '1.1rem',
                  backgroundColor: 'var(--surface)',
                  display: 'flex',
                  gap: '0.75rem',
                  alignItems: 'flex-start',
                }}
              >
                <span className="brutal-badge" style={{ backgroundColor: 'var(--color-caramel)', color: '#FFFBF3' }}>
                  {idx + 1}
                </span>
                <p style={{ fontWeight: 600, fontSize: '0.92rem' }}>{t}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Viral Hook Matrix */}
      {activeTab === 'hooks' && viral_hook_matrix && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.85rem' }}>
            <CopyButton
              text={viral_hook_matrix.map((h) => `[${h.style} - ${h.platform}] ${h.hook}`).join('\n\n')}
              label="Copy All Hooks"
            />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {viral_hook_matrix.map((h, idx) => (
              <div
                key={idx}
                style={{
                  border: '2px solid var(--border)',
                  borderRadius: '12px',
                  padding: '1rem',
                  backgroundColor: 'var(--surface)',
                  display: 'flex',
                  justifyContent: 'space-between',
                  alignItems: 'center',
                  flexWrap: 'wrap',
                  gap: '0.75rem',
                }}
              >
                <div>
                  <div style={{ display: 'flex', gap: '0.45rem', marginBottom: '0.3rem', alignItems: 'center' }}>
                    <span className="brutal-badge" style={{ fontSize: '0.72rem' }}>{h.style}</span>
                    <span style={{ fontSize: '0.78rem', fontWeight: 700, color: 'var(--text-muted)' }}>
                      Target: {h.platform}
                    </span>
                  </div>
                  <div style={{ fontWeight: 700, fontSize: '0.98rem' }}>&ldquo;{h.hook}&rdquo;</div>
                </div>
                <CopyButton text={h.hook} label="Copy Hook" />
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Newsletter */}
      {activeTab === 'newsletter' && newsletter_edition && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.75rem' }}>
            <CopyButton text={newsletter_edition} label="Copy Newsletter" />
          </div>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1.25rem', backgroundColor: 'var(--surface)', whiteSpace: 'pre-wrap' }}>
            {newsletter_edition}
          </div>
        </div>
      )}

      {/* Blog */}
      {activeTab === 'blog' && blog && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.75rem' }}>
            <CopyButton text={blog} label="Copy Markdown" />
          </div>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1.25rem', backgroundColor: 'var(--surface)', whiteSpace: 'pre-wrap', maxHeight: '420px', overflowY: 'auto' }}>
            {blog}
          </div>
        </div>
      )}

      {/* X Thread */}
      {activeTab === 'thread' && x_thread && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.85rem' }}>
            <CopyButton text={x_thread.join('\n\n---\n\n')} label="Copy Full Thread" />
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '0.75rem' }}>
            {x_thread.map((tweet, idx) => (
              <div key={idx} style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1rem', backgroundColor: 'var(--surface)' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '0.45rem', alignItems: 'center' }}>
                  <span className="brutal-badge" style={{ fontSize: '0.74rem' }}>Tweet {idx + 1}</span>
                  <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem' }}>
                    <span style={{ fontSize: '0.75rem', fontWeight: 700, color: tweet.length > 275 ? 'var(--color-berry)' : 'var(--text-muted)' }}>
                      {tweet.length} / 275
                    </span>
                    <CopyButton text={tweet} label="Copy" />
                  </div>
                </div>
                <p style={{ whiteSpace: 'pre-wrap', fontSize: '0.94rem' }}>{tweet}</p>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* LinkedIn */}
      {activeTab === 'linkedin' && linkedin_post && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.75rem' }}>
            <CopyButton text={linkedin_post} label="Copy LinkedIn Post" />
          </div>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1.25rem', backgroundColor: 'var(--surface)', whiteSpace: 'pre-wrap' }}>
            {linkedin_post}
          </div>
        </div>
      )}

      {/* SEO */}
      {activeTab === 'seo' && seo && (
        <div style={{ display: 'flex', flexDirection: 'column', gap: '0.85rem' }}>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1rem', backgroundColor: 'var(--surface)' }}>
            <div style={{ fontWeight: 800, fontSize: '0.8rem', textTransform: 'uppercase', marginBottom: '0.25rem' }}>SEO Title</div>
            <div style={{ fontWeight: 700, fontSize: '1.05rem', marginBottom: '0.5rem' }}>{seo.title}</div>
            <CopyButton text={seo.title || ''} label="Copy Title" />
          </div>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1rem', backgroundColor: 'var(--surface)' }}>
            <div style={{ fontWeight: 800, fontSize: '0.8rem', textTransform: 'uppercase', marginBottom: '0.25rem' }}>Meta Description</div>
            <p style={{ fontSize: '0.92rem', color: 'var(--text-muted)', marginBottom: '0.5rem' }}>{seo.meta_description}</p>
            <CopyButton text={seo.meta_description || ''} label="Copy Description" />
          </div>
        </div>
      )}

      {/* YT Chapters */}
      {activeTab === 'chapters' && youtube_chapters && (
        <div>
          <div style={{ display: 'flex', justifyContent: 'flex-end', marginBottom: '0.75rem' }}>
            <CopyButton text={youtube_chapters.join('\n')} label="Copy Chapters" />
          </div>
          <div style={{ border: '2px solid var(--border)', borderRadius: '12px', padding: '1.15rem', backgroundColor: 'var(--surface)', fontFamily: 'monospace', whiteSpace: 'pre-wrap' }}>
            {youtube_chapters.join('\n')}
          </div>
        </div>
      )}
    </section>
  );
}
