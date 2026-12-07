import { useQuery, useQueryClient } from '@tanstack/react-query'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import UploadPanel from '../components/UploadPanel'
import { api } from '../lib/api'
import { CATEGORY_LABEL, fmt, useMeta } from '../lib/hooks'

export default function Gallery() {
  const qc = useQueryClient()
  const meta = useMeta()
  const [params, setParams] = useSearchParams()
  const collectionId = params.get('colecao') ? Number(params.get('colecao')) : null
  const category = params.get('categoria') ?? ''
  const [newName, setNewName] = useState('')
  const [showUpload, setShowUpload] = useState(false)

  const collections = useQuery({ queryKey: ['collections'], queryFn: api.collections })
  const images = useQuery({
    queryKey: ['images', collectionId, category],
    queryFn: () => api.images({ collection_id: collectionId ?? undefined, category: category || undefined }),
    // enquanto alguma imagem ainda não tem análise, atualiza periodicamente
    refetchInterval: (q) => (q.state.data?.some((i) => i.analysis_id == null) ? 2000 : false),
  })

  const setFilter = (key: string, value: string | null) => {
    const next = new URLSearchParams(params)
    if (value == null || value === '') next.delete(key)
    else next.set(key, value)
    setParams(next)
  }

  const createCollection = async () => {
    if (!newName.trim()) return
    const c = await api.createCollection(newName.trim())
    setNewName('')
    await qc.invalidateQueries({ queryKey: ['collections'] })
    setFilter('colecao', String(c.id))
  }

  const current = collections.data?.find((c) => c.id === collectionId)

  return (
    <div className="gallery-layout">
      <aside className="sidebar panel stack">
        <h3>Coleções</h3>
        <div>
          <div className={`item${collectionId == null ? ' active' : ''}`} onClick={() => setFilter('colecao', null)}>
            <span>Todas</span>
          </div>
          {collections.data?.map((c) => (
            <div key={c.id} className={`item${c.id === collectionId ? ' active' : ''}`} onClick={() => setFilter('colecao', String(c.id))}>
              <span>{c.name}</span>
              <span className="small">{c.image_count}</span>
            </div>
          ))}
        </div>
        <div className="row" style={{ flexWrap: 'nowrap' }}>
          <input
            placeholder="Nova coleção"
            value={newName}
            onChange={(e) => setNewName(e.target.value)}
            onKeyDown={(e) => e.key === 'Enter' && createCollection()}
            style={{ flex: 1 }}
          />
          <button onClick={createCollection} disabled={!newName.trim()} aria-label="Criar coleção">+</button>
        </div>
        <h3 style={{ marginTop: '0.5rem' }}>Categoria</h3>
        <select value={category} onChange={(e) => setFilter('categoria', e.target.value)}>
          <option value="">todas</option>
          {meta.data?.process_categories.map((c) => (
            <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>
          ))}
        </select>
        <a className="small" href={`/api/export/metrics.csv${collectionId != null ? `?collection_id=${collectionId}` : ''}`}>
          Exportar métricas (CSV)
        </a>
      </aside>

      <section className="stack">
        <div className="row">
          <h1 style={{ margin: 0, flex: 1 }}>{current?.name ?? 'Todas as imagens'}</h1>
          <button className={showUpload ? '' : 'primary'} onClick={() => setShowUpload((v) => !v)}>
            {showUpload ? 'Fechar envio' : 'Enviar imagens'}
          </button>
        </div>
        {showUpload && meta.data && collections.data && (
          <UploadPanel
            key={collectionId ?? 'all'}
            collections={collections.data}
            defaultCollectionId={collectionId}
            categories={meta.data.process_categories}
          />
        )}
        {images.isLoading && <p className="muted">Carregando…</p>}
        {images.isError && <p className="error">Não foi possível carregar: {(images.error as Error).message}</p>}
        {images.data?.length === 0 && (
          <p className="muted">Nenhuma imagem aqui ainda. Use “Enviar imagens” para começar o acervo.</p>
        )}
        <div className="thumbs">
          {images.data?.map((img) => (
            <Link key={img.id} to={`/imagens/${img.id}`} className="thumb">
              <img src={img.thumb_url} alt={img.title} loading="lazy" />
              <div className="meta">
                <span className="title">{img.title || `#${img.id}`}</span>
                <span className="row small" style={{ gap: '0.4rem' }}>
                  <span className={`badge ${img.process_category}`}>{CATEGORY_LABEL[img.process_category]}</span>
                  {img.origin === 'generated' && <span className="badge">gerada</span>}
                  <span className="muted" title="Índice de vértices RGB (pixels); acaso = 0,445">
                    {img.metrics ? `vért. ${fmt(img.metrics.vertex_index, 2)}` : 'analisando…'}
                  </span>
                </span>
              </div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  )
}
