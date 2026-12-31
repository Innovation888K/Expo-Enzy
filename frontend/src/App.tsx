import { useEffect } from 'react'
import { Routes, Route, Link, NavLink, useLocation } from 'react-router-dom'

import Home from './pages/Home'
import About from './pages/About'
import DataPage from './pages/DataPage'
import StudiesPage from './pages/StudiesPage'
import StudyPage from './pages/StudyPage'
import ContrastsPage from './pages/ContrastsPage'
import ContrastPage from './pages/ContrastPage'
import EnzymesPage from './pages/EnzymesPage'
import EnzymePage from './pages/EnzymePage'
import AxisPage from './pages/AxisPage'
import CoreTargetsPage from './pages/CoreTargetsPage'
import DownloadPage from './pages/DownloadPage'
import LimitationsPage from './pages/LimitationsPage'
import AnalyzePage from './pages/AnalyzePage'
import LocalPage from './pages/LocalPage'

const NAV = [
  ['/enzymes', 'Enzymes'],
  ['/contrasts', 'Contrasts'],
  ['/core', 'Core targets'],
  ['/axes', 'Exposure axes'],
  ['/data', 'All data'],
  ['/analyze', 'Analyze'],
  ['/local', 'Local run'],
  ['/download', 'Download'],
  ['/about', 'About'],
]

function ScrollToTop() {
  const { pathname } = useLocation()
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'instant' as ScrollBehavior })
  }, [pathname])
  return null
}

function NotFound() {
  return (
    <div className="page wrap">
      <div className="empty">
        <h1 style={{ fontSize: 'var(--step-3)', marginBottom: 12 }}>This page does not exist</h1>
        <p>
          The address may be mistyped, or the record may not be in this release. Start from the{' '}
          <Link to="/">home page</Link> or search the <Link to="/enzymes">enzyme index</Link>.
        </p>
      </div>
    </div>
  )
}

export default function App() {
  return (
    <div className="shell">
      <ScrollToTop />
      <a className="skip" href="#main">
        Skip to content
      </a>
      <header className="mast">
        <div className="wrap mast-inner">
          <Link to="/" className="mast-mark">
            ExpoEnzy
          </Link>
          <nav className="mast-nav" aria-label="Primary">
            {NAV.map(([to, label]) => (
              <NavLink key={to} to={to} end={to === '/'}>
                {label}
              </NavLink>
            ))}
          </nav>
        </div>
      </header>

      <main id="main" style={{ flex: 1 }}>
        <Routes>
          <Route path="/" element={<Home />} />
          <Route path="/about" element={<About />} />
          <Route path="/data" element={<DataPage />} />
          <Route path="/studies" element={<StudiesPage />} />
          <Route path="/studies/:accession" element={<StudyPage />} />
          <Route path="/contrasts" element={<ContrastsPage />} />
          <Route path="/contrasts/:id" element={<ContrastPage />} />
          <Route path="/enzymes" element={<EnzymesPage />} />
          <Route path="/enzymes/:ec" element={<EnzymePage />} />
          <Route path="/axes" element={<AxisPage />} />
          <Route path="/axes/:name" element={<AxisPage />} />
          <Route path="/core" element={<CoreTargetsPage />} />
          <Route path="/download" element={<DownloadPage />} />
          <Route path="/limitations" element={<LimitationsPage />} />
          <Route path="/analyze" element={<AnalyzePage />} />
          <Route path="/local" element={<LocalPage />} />
          <Route path="*" element={<NotFound />} />
        </Routes>
      </main>

      <footer className="foot">
        <div className="wrap foot-grid">
          <div>
            <p>
              ExpoEnzy. Enzyme target scores from public metabolomics contrasts, produced
              by MetTD.
            </p>
            <p>
              Preprint in preparation. Not peer reviewed. Data released under{' '}
              <a href="https://creativecommons.org/licenses/by/4.0/">CC BY 4.0</a>.
            </p>
          </div>
          <div>
            <p>
              <Link to="/enzymes">Enzyme index</Link>
            </p>
            <p>
              <Link to="/contrasts">Contrast browser</Link>
            </p>
            <p>
              <Link to="/core">Core targets</Link>
            </p>
            <p>
              <Link to="/data">All data views</Link>
            </p>
          </div>
          <div>
            <p>
              <Link to="/analyze">Upload and analyse</Link>
            </p>
            <p>
              <Link to="/local">Run locally</Link>
            </p>
            <p>
              <Link to="/download">Download the data</Link>
            </p>
            <p>
              <Link to="/limitations">Limitations and negative results</Link>
            </p>
          </div>
        </div>
        <div className="wrap foot-baseline">
          <p>© 2026 ExpoEnzy. All rights reserved.</p>
        </div>
      </footer>
    </div>
  )
}
