import { NavLink, Route, Routes } from 'react-router-dom'
import { useMeta } from './lib/hooks'
import Gallery from './pages/Gallery'
import Generator from './pages/Generator'
import ImageView from './pages/ImageView'

export default function App() {
  const meta = useMeta()
  return (
    <div className="app">
      <header className="topbar">
        <NavLink to="/" className="brand">
          <span className="brand-mark" aria-hidden>
            <span style={{ width: 16, background: '#ff00ff' }} />
            <span style={{ width: 11, background: '#00ffff', marginLeft: 5 }} />
            <span style={{ width: 14, background: '#ffff00' }} />
          </span>
          Glitch Doctor
        </NavLink>
        <nav>
          <NavLink to="/" end>Coleções</NavLink>
          <NavLink to="/gerador">Gerador</NavLink>
        </nav>
        <div className="spacer" />
        {meta.data && (
          <span className="version">
            análise {meta.data.analysis_version} · gerador {meta.data.generator_version}
          </span>
        )}
        {meta.isError && <span className="error small">API indisponível</span>}
      </header>
      <main>
        <Routes>
          <Route path="/" element={<Gallery />} />
          <Route path="/imagens/:id" element={<ImageView />} />
          <Route path="/gerador" element={<Generator />} />
          <Route path="*" element={<p className="muted">Página não encontrada.</p>} />
        </Routes>
      </main>
    </div>
  )
}
