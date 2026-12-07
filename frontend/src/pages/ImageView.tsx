import { useQuery, useQueryClient } from '@tanstack/react-query'
import { lazy, Suspense, useMemo, useState } from 'react'
import { Link, useNavigate, useParams } from 'react-router-dom'
import JobProgress from '../components/JobProgress'
import OccupancyGrid from '../components/OccupancyGrid'
import PaletteBar from '../components/PaletteBar'
import PlotChart, { angleBars } from '../components/PlotChart'
import { api, type Analysis, type ImageDetail } from '../lib/api'
import { CATEGORY_LABEL, fmt, useJob, useMeta } from '../lib/hooks'

const RgbCube = lazy(() => import('../components/RgbCube')) // three.js só quando necessário

function Tile({ label, value, hint }: { label: string; value: string; hint?: string }) {
  return (
    <div className="tile">
      <div className="label">{label}</div>
      <div className="value">{value}</div>
      {hint && <div className="hint">{hint}</div>}
    </div>
  )
}

function Metadata({ img }: { img: ImageDetail }) {
  const qc = useQueryClient()
  const meta = useMeta()
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState(img)
  const save = async () => {
    await api.patchImage(img.id, {
      title: draft.title, author: draft.author, year: draft.year, license: draft.license,
      source_url: draft.source_url, rights_notes: draft.rights_notes,
      process_category: draft.process_category, is_reference_holdout: draft.is_reference_holdout,
    })
    setEditing(false)
    qc.invalidateQueries({ queryKey: ['image', img.id] })
    qc.invalidateQueries({ queryKey: ['images'] })
  }
  if (editing)
    return (
      <div className="stack">
        {(['title', 'author', 'license', 'source_url', 'rights_notes'] as const).map((k) => (
          <label key={k} className="field">
            <span>{{ title: 'Título', author: 'Autoria', license: 'Licença', source_url: 'Fonte', rights_notes: 'Notas de direitos' }[k]}</span>
            <input value={draft[k] ?? ''} onChange={(e) => setDraft({ ...draft, [k]: e.target.value })} />
          </label>
        ))}
        <label className="field">
          <span>Ano</span>
          <input type="number" value={draft.year ?? ''} onChange={(e) => setDraft({ ...draft, year: e.target.value ? Number(e.target.value) : null })} />
        </label>
        <label className="field">
          <span>Categoria de processo</span>
          <select value={draft.process_category} onChange={(e) => setDraft({ ...draft, process_category: e.target.value as ImageDetail['process_category'] })}>
            {meta.data?.process_categories.map((c) => <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>)}
          </select>
        </label>
        <label className="row small muted">
          <input type="checkbox" checked={draft.is_reference_holdout} onChange={(e) => setDraft({ ...draft, is_reference_holdout: e.target.checked })} />
          Conjunto de referência separado
        </label>
        <div className="row">
          <button className="primary" onClick={save}>Salvar</button>
          <button className="ghost" onClick={() => { setDraft(img); setEditing(false) }}>Cancelar</button>
        </div>
      </div>
    )
  return (
    <div className="stack">
      <dl className="kv">
        <dt>Autoria</dt><dd>{img.author}</dd>
        <dt>Ano</dt><dd>{img.year ?? '–'}</dd>
        <dt>Categoria</dt><dd><span className={`badge ${img.process_category}`}>{CATEGORY_LABEL[img.process_category]}</span></dd>
        <dt>Origem</dt><dd>{{ upload: 'enviada', generated: 'gerada', sweep: 'varredura' }[img.origin]}</dd>
        <dt>Licença</dt><dd>{img.license}</dd>
        {img.source_url && (<><dt>Fonte</dt><dd><a href={img.source_url} target="_blank" rel="noreferrer">{img.source_url}</a></dd></>)}
        {img.rights_notes && (<><dt>Direitos</dt><dd>{img.rights_notes}</dd></>)}
        <dt>Dimensões</dt><dd>{img.width} × {img.height} px</dd>
        <dt>SHA-256</dt><dd className="mono" title={img.sha256}>{img.sha256.slice(0, 16)}…</dd>
        {img.is_reference_holdout && (<><dt>Referência</dt><dd>conjunto separado</dd></>)}
      </dl>
      <div><button onClick={() => setEditing(true)}>Editar metadados</button></div>
    </div>
  )
}

function AnalysisSections({ a }: { a: Analysis }) {
  const f = a.features
  const m = a.metrics
  const pixels = useQuery({
    queryKey: ['pixels', a.id],
    queryFn: () => fetch(a.artifacts['pixels.json']).then((r) => r.json() as Promise<number[][]>),
    enabled: !!a.artifacts['pixels.json'],
    staleTime: Infinity,
  })
  const edgeOpts = useMemo(() => angleBars(f.structural.edge_orientation_hist, 'direção das bordas'), [f])
  const specOpts = useMemo(() => angleBars(f.statistical.spectral_angle_hist, 'ângulo espectral'), [f])
  const pv = f.chromatic.pixel_vertex
  const orient = (v: number) => (v > 0.15 ? 'horizontal' : v < -0.15 ? 'vertical' : 'sem direção dominante')

  return (
    <>
      <section className="panel stack">
        <h2>Cromática</h2>
        <div className="tiles">
          <Tile label="Índice de vértices RGB (pixels)" value={fmt(pv.proximity_index)} hint={`acaso = ${fmt(pv.baseline_uniform)}`} />
          <Tile label="Pixels próximos a vértices" value={`${fmt(pv.near_fraction * 100, 1)}%`} hint={`raio ${pv.near_radius}`} />
          <Tile label="Colorfulness" value={fmt(m.colorfulness, 1)} />
          <Tile label="Saturação média" value={fmt(m.saturation, 2)} />
        </div>
        <PaletteBar palette={f.chromatic.palette_rgb} title="K-means RGB (k=8)" />
        <PaletteBar palette={f.chromatic.palette_lab} title="K-means CIELAB (k=8)" />
        <div className="grid-2">
          {pixels.data ? (
            <Suspense fallback={<p className="muted">carregando cubo…</p>}>
              <RgbCube pixels={pixels.data} clusters={f.chromatic.palette_rgb.clusters} />
            </Suspense>
          ) : <p className="muted">carregando cubo…</p>}
          <div className="stack">
            <h3>Pixels por vértice mais próximo</h3>
            <table className="data">
              <thead><tr><th>Vértice</th><th>Mais próximo</th><th>Dentro do raio</th></tr></thead>
              <tbody>
                {Object.keys(pv.distribution).map((k) => (
                  <tr key={k}><td>{k}</td><td>{fmt(pv.distribution[k] * 100, 1)}%</td><td>{fmt(pv.near_distribution[k] * 100, 1)}%</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </section>

      <section className="panel stack">
        <h2>Espacial</h2>
        <div className="tiles">
          <Tile label="Orientação das faixas" value={fmt(m.band_orientation, 2)} hint={orient(m.band_orientation)} />
          <Tile label="Anisotropia de coerência" value={fmt(m.coherence_anisotropy, 2)} hint={orient(m.coherence_anisotropy * 5)} />
          <Tile label="Fragmentação" value={`${fmt(m.fragmentation * 100, 1)}%`} hint="pixels em fragmentos < 0,1%" />
          <Tile label="Componentes de cor" value={fmt(m.components, 1)} hint="por 10 mil pixels" />
        </div>
        <h3>Onde cada cor aparece (grade 8×8)</h3>
        <OccupancyGrid occupancy={f.spatial.occupancy} clusters={f.chromatic.palette_rgb.clusters} spread={f.spatial.cluster_spread} />
      </section>

      <section className="panel stack">
        <h2>Estrutural</h2>
        <div className="tiles">
          <Tile label="Orientação das bordas" value={fmt(m.edge_orientation, 2)} hint={orient(m.edge_orientation)} />
          <Tile label="Densidade de bordas" value={fmt(m.edge_density, 3)} />
          <Tile label="Grade de blocos 8×8" value={fmt(f.structural.blockiness_8, 2)} hint="1 = ausente" />
          <Tile label="Grade de blocos 16×16" value={fmt(f.structural.blockiness_16, 2)} hint="1 = ausente" />
          <Tile label="Repetição" value={fmt(m.repetition, 2)} hint={`desloc. (${f.structural.repetition_lag.join(', ')}) px`} />
          <Tile label="Desalinhamento RGB" value={`${fmt(m.channel_misalignment, 1)} px`} hint={`R (${f.structural.channel_shift_r.join(', ')}) · B (${f.structural.channel_shift_b.join(', ')})`} />
        </div>
        <PlotChart options={edgeOpts} ariaLabel="Histograma de direção das bordas" />
      </section>

      <section className="panel stack">
        <h2>Estatística e frequência</h2>
        <div className="tiles">
          <Tile label="Entropia de luminância" value={fmt(m.luminance_entropy, 3)} hint="0–1" />
          <Tile label="Entropia local média" value={fmt(m.local_entropy, 3)} />
          <Tile label="Entropia da paleta" value={fmt(m.palette_entropy, 3)} hint="1 = clusters equilibrados" />
          <Tile label="Alta frequência" value={`${fmt(m.high_freq * 100, 1)}%`} hint="da potência espectral" />
          <Tile label="Orientação espectral" value={fmt(m.spectral_orientation, 2)} hint={orient(m.spectral_orientation)} />
          <Tile label="Periodicidade" value={fmt(m.periodicity, 2)} hint="log10 pico / mediana" />
        </div>
        <PlotChart options={specOpts} ariaLabel="Distribuição angular da potência espectral" />
        <div className="artifacts">
          {[
            ['quantized.png', 'Recolorida pela paleta (o que o K-means vê)'],
            ['spectrum.png', 'Espectro de potência (FFT, log)'],
            ['entropy_map.png', 'Mapa de entropia local'],
          ].map(([name, cap]) =>
            a.artifacts[name] ? (
              <figure key={name}>
                <img src={a.artifacts[name]} alt={cap} />
                <figcaption>{cap}</figcaption>
              </figure>
            ) : null,
          )}
        </div>
      </section>
    </>
  )
}

export default function ImageView() {
  const id = Number(useParams().id)
  const nav = useNavigate()
  const qc = useQueryClient()
  const [jobId, setJobId] = useState<string | null>(null)
  const job = useJob(jobId)
  const img = useQuery({ queryKey: ['image', id], queryFn: () => api.image(id) })
  const analysis = useQuery({
    queryKey: ['analysis', id, job.data?.status],
    queryFn: () => api.analysis(id),
    retry: false,
    refetchInterval: (q) => (q.state.status === 'error' ? 2000 : false),
  })

  if (img.isLoading) return <p className="muted">Carregando…</p>
  if (img.isError || !img.data) return <p className="error">Imagem não encontrada.</p>
  const d = img.data

  const remove = async () => {
    if (!confirm(`Excluir “${d.title || '#' + d.id}” e suas análises? Esta ação não pode ser desfeita.`)) return
    await api.deleteImage(d.id)
    qc.invalidateQueries({ queryKey: ['images'] })
    qc.invalidateQueries({ queryKey: ['collections'] })
    nav('/')
  }

  return (
    <div className="stack" style={{ gap: '1rem' }}>
      <div className="row">
        <Link to={d.collection_id != null ? `/?colecao=${d.collection_id}` : '/'} className="small">← voltar</Link>
        <h1 style={{ margin: 0, flex: 1 }}>{d.title || `Imagem #${d.id}`}</h1>
        <Link className="btn" to={`/gerador?origem=${d.id}`}>Gerar a partir desta</Link>
        <button onClick={async () => setJobId((await api.reanalyze(d.id)).id)}>Reanalisar</button>
        <button className="danger" onClick={remove}>Excluir</button>
      </div>
      {jobId && job.data?.status !== 'done' && <JobProgress job={job.data} />}

      <div className="detail-head">
        <img className="main" src={d.file_url} alt={d.title} />
        <div className="stack">
          <div className="panel"><Metadata key={d.id + d.title + d.author} img={d} /></div>
          {d.generation && (
            <div className="panel stack">
              <h2>Geração</h2>
              <dl className="kv">
                <dt>Origem</dt>
                <dd>{d.generation.source_image_id != null ? <Link to={`/imagens/${d.generation.source_image_id}`}>#{d.generation.source_image_id}</Link> : 'excluída'}</dd>
                <dt>Seed</dt><dd>{d.generation.seed}</dd>
                <dt>Gerador</dt><dd>v{d.generation.generator_version}</dd>
                <dt>Operações</dt><dd>{d.generation.params.operations.map((o) => o.op).join(' → ')}</dd>
              </dl>
              {d.generation.notes.length > 0 && <div className="small muted">{d.generation.notes.join('; ')}</div>}
              <div className="row">
                {d.generation.source_image_id != null && (
                  <Link
                    className="btn"
                    to={`/gerador?origem=${d.generation.source_image_id}`}
                    state={{ params: d.generation.params }}
                  >
                    Reabrir no gerador
                  </Link>
                )}
                <button onClick={() => navigator.clipboard.writeText(JSON.stringify(d.generation!.params, null, 2))}>Copiar parâmetros</button>
              </div>
            </div>
          )}
          {d.derived_count > 0 && <div className="small muted">{d.derived_count} imagem(ns) gerada(s) a partir desta.</div>}
        </div>
      </div>

      {analysis.data ? (
        <AnalysisSections a={analysis.data} />
      ) : (
        <div className="panel muted">Análise em andamento… a página atualiza sozinha.</div>
      )}
      {analysis.data && (
        <p className="small muted">
          Análise #{analysis.data.id} · versão {analysis.data.analysis_version} · {new Date(analysis.data.created_at).toLocaleString('pt-BR')}
        </p>
      )}
    </div>
  )
}
