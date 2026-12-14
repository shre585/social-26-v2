import React, { useEffect, useState } from 'react';
import { Link, useLocation } from 'react-router-dom';
import { Home as HomeIcon, LayoutGrid, Moon, Sun, Zap } from 'lucide-react';

export default function Navbar() {
  const location = useLocation();
  const [dark, setDark] = useState(() => localStorage.getItem('social26_theme') === 'dark');

  useEffect(() => {
    document.documentElement.setAttribute('data-theme', dark ? 'dark' : 'light');
    localStorage.setItem('social26_theme', dark ? 'dark' : 'light');
  }, [dark]);

  return (
    <header
      style={{
        position: 'sticky',
        top: 0,
        zIndex: 50,
        backgroundColor: 'var(--bg)',
        borderBottom: 'var(--border-width) solid var(--border)',
        padding: '0.85rem 1.5rem',
      }}
    >
      <div
        style={{
          maxWidth: '1240px',
          margin: '0 auto',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
          gap: '1rem',
          flexWrap: 'wrap',
        }}
      >
        <Link
          to="/"
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '0.6rem',
            textDecoration: 'none',
            color: 'var(--text)',
          }}
        >
          <span
            style={{
              width: '36px',
              height: '36px',
              borderRadius: '10px',
              backgroundColor: 'var(--color-caramel)',
              border: '2px solid var(--border)',
              boxShadow: '2px 2px 0 var(--border)',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              color: '#FFFBF3',
            }}
          >
            <Zap size={20} fill="#FFFBF3" />
          </span>
          <span style={{ fontFamily: 'var(--font-heading)', fontWeight: 800, fontSize: '1.35rem' }}>
            social-26
          </span>
          <span className="brutal-badge" style={{ fontSize: '0.72rem', padding: '0.15rem 0.5rem' }}>
            V2.0
          </span>
        </Link>

        <nav style={{ display: 'flex', alignItems: 'center', gap: '0.65rem', flexWrap: 'wrap' }}>
          <Link
            to="/"
            className={`brutal-btn ${location.pathname === '/' ? '' : 'brutal-btn-secondary'}`}
            style={{ padding: '0.45rem 0.9rem', fontSize: '0.88rem' }}
          >
            <HomeIcon size={16} />
            <span>Create</span>
          </Link>

          <Link
            to="/dashboard"
            className={`brutal-btn ${location.pathname === '/dashboard' ? '' : 'brutal-btn-secondary'}`}
            style={{ padding: '0.45rem 0.9rem', fontSize: '0.88rem' }}
          >
            <LayoutGrid size={16} />
            <span>Dashboard</span>
          </Link>

          <button
            type="button"
            onClick={() => setDark((d) => !d)}
            className="brutal-btn brutal-btn-secondary"
            style={{ padding: '0.45rem 0.85rem', fontSize: '0.88rem' }}
            aria-label="Toggle color theme"
          >
            {dark ? <Sun size={16} /> : <Moon size={16} />}
            <span>{dark ? 'Light' : 'Dark'}</span>
          </button>
        </nav>
      </div>
    </header>
  );
}
