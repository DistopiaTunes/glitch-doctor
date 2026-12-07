import { useQuery } from '@tanstack/react-query'
import { useEffect, useMemo, useState } from 'react'
import { Link, useLocation, useSearchParams } from 'react-router-dom'
import GlPreview from '../components/GlPreview'
import { PREVIEW_UNSUPPORTED } from '../lib/preview'
import JobProgress from '../components/JobProgress'
import ParamForm, { numericFields, opDef } from '../components/ParamForm'
import SweepResults from '../components/SweepResults'
import { api, type GeneratorParams, type Meta, type Operation, type SweepPoint } from '../lib/api'
import { useJob, useMeta } from '../lib/hooks'

interface Step {
  key: number
  enabled: boolean
  op: Operation
}

let nextKey = 1
const toSteps = (ops: Operation[]): Step[] => ops.map((op) => ({ key: nextKey++, enabled: true, op }))

function defaultPipeline(meta: Meta): Operation[] {
  return [
    { ...meta.operation_defaults.scanlines, density: 0.25 },
    { ...meta.operation_defaults.channel_shift },
  ]
}

function linspace(a: number, b: number, steps: number, integer: boolean): number[] {
  const out = Array.from({ length: steps }, (_, i) => a + ((b - a) * i) / (steps - 1))
  const vals = integer ? out.map(Math.round) : out.map((v) => Number(v.toFixed(4)))
  return [...new Set(vals)]
}

function SweepPanel({ meta, sourceId, params }: { meta: Meta; sourceId: number; params: GeneratorParams }) {
  const [opIndex, setOpIndex] = useState(0)
  const [field, setField] = useState('')
  const [from, setFrom] = useState(0)
  const [to, setTo] = useState(1)
  const [steps, setSteps] = useState(6)
  const [jobId, setJobId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const job = useJob(jobId)

  const op = params.operations[opIndex]
  const fields = useMemo(() => (op ? numericFields(opDef(meta, op.op)) : []), [meta, op])
  const fieldProp = fields.find(([k]) => k === field)?.[1]
  const isInt = field === 'seed' || fieldProp?.type === 'integer'

  // Ajusta campo e limites quando a operação escolhida muda.
  useEffect(() => {
    if (!fields.length) return
    if (!fields.some(([k]) => k === field) && field !== 'seed') {
      const [k, p] = fields[0]
      setField(k)
      setFrom(p.minimum!)
      setTo(p.maximum!)
    }
  }, [fields, field])

  const pickField = (k: string) => {
    setField(k)
    if (k === 'seed') {
      setFrom(0)
      setTo(steps - 1)
      return
    }
    const p = fields.find(([f]) => f === k)?.[1]
    if (p) {
      setFrom(p.minimum!)
      setTo(p.maximum!)
    }
  }

  const values = linspace(from, to, Math.max(2, steps), isInt)
  const run = async () => {
    setError(null)
    try {
      const j = await api.sweep({ source_image_id: sourceId, params, op_index: opIndex, field, values })
      setJobId(j.id)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const result = job.data?.status === 'done' ? (job.data.result as { points: SweepPoint[]; field: string }) : null

  if (!params.operations.length) return <p className="muted small">Adicione operações para fazer uma varredura.</p>
  return (
    <div className="stack">
      <p className="small muted" style={{ margin: 0 }}>
        Fixe tudo e varie um único parâmetro: cada passo é gerado pela versão canônica e analisado (ESCOPO, Q4).
      </p>
      <div className="row">
        <label className="field">
          <span>Operação</span>
          <select value={opIndex} onChange={(e) => setOpIndex(Number(e.target.value))}>
            {params.operations.map((o, i) => (
              <option key={i} value={i}>{i + 1}. {opDef(meta, o.op)?.title ?? o.op}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Parâmetro</span>
          <select value={field} onChange={(e) => pickField(e.target.value)}>
            {fields.map(([k, p]) => <option key={k} value={k}>{p.title ?? k}</option>)}
            <option value="seed">seed (variabilidade)</option>
          </select>
        </label>
        <label className="field"><span>De</span><input type="number" value={from} onChange={(e) => setFrom(Number(e.target.value))} style={{ width: 80 }} /></label>
        <label className="field"><span>Até</span><input type="number" value={to} onChange={(e) => setTo(Number(e.target.value))} style={{ width: 80 }} /></label>
        <label className="field"><span>Passos</span><input type="number" min={2} max={50} value={steps} onChange={(e) => setSteps(Math.min(50, Math.max(2, Number(e.target.value))))} style={{ width: 64 }} /></label>
      </div>
      <div className="small muted mono">valores: {values.join(', ')}</div>
      <div className="row">
        <button className="primary" onClick={run} disabled={!field || (job.data != null && job.data.status !== 'done' && job.data.status !== 'error')}>
          Rodar varredura ({values.length} imagens)
        </button>
        {error && <span className="error small">{error}</span>}
      </div>
      {jobId && job.data?.status !== 'done' && <JobProgress job={job.data} />}
      {result && <SweepResults points={result.points} field={result.field} metrics={meta.metrics} />}
    </div>
  )
}

export default function Generator() {
  const meta = useMeta()
  const location = useLocation()
  const [search, setSearch] = useSearchParams()
  const images = useQuery({ queryKey: ['images', null, ''], queryFn: () => api.images() })
  const sourceId = search.get('origem') ? Number(search.get('origem')) : images.data?.[0]?.id ?? null

  const [steps, setSteps] = useState<Step[] | null>(null)
  const [seed, setSeed] = useState(0)
  const [maxSide, setMaxSide] = useState(1024)
  const [addOp, setAddOp] = useState('block_shift')
  const [jobId, setJobId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [jsonText, setJsonText] = useState('')
  const job = useJob(jobId)

  // Estado inicial: parâmetros vindos de "Reabrir no gerador" ou o pipeline padrão.
  useEffect(() => {
    if (!meta.data || steps) return
    const incoming = (location.state as { params?: GeneratorParams } | null)?.params
    if (incoming) {
      setSteps(toSteps(incoming.operations))
      setSeed(incoming.seed)
      setMaxSide(incoming.max_side)
    } else setSteps(toSteps(defaultPipeline(meta.data)))
  }, [meta.data, steps, location.state])

  const params: GeneratorParams = useMemo(
    () => ({ seed, max_side: maxSide, operations: (steps ?? []).filter((s) => s.enabled).map((s) => s.op) }),
    [seed, maxSide, steps],
  )

  if (!meta.data || !steps) return <p className="muted">Carregando…</p>
  const m = meta.data
  const source = images.data?.find((i) => i.id === sourceId)

  const update = (key: number, patch: Partial<Step>) => setSteps(steps.map((s) => (s.key === key ? { ...s, ...patch } : s)))
  const move = (i: number, d: number) => {
    const next = [...steps]
    const [s] = next.splice(i, 1)
    next.splice(i + d, 0, s)
    setSteps(next)
  }

  const runGenerate = async () => {
    if (sourceId == null) return
    setError(null)
    try {
      setJobId((await api.generate(sourceId, params)).id)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  const applyJson = () => {
    try {
      const p = JSON.parse(jsonText) as GeneratorParams
      if (!Array.isArray(p.operations)) throw new Error('JSON sem "operations"')
      setSteps(toSteps(p.operations))
      setSeed(p.seed ?? 0)
      setMaxSide(p.max_side ?? 1024)
      setError(null)
    } catch (e) {
      setError(`JSON inválido: ${(e as Error).message}`)
    }
  }

  const result = job.data?.status === 'done' ? (job.data.result as { image_id: number; notes: string[]; reused: boolean }) : null

  if (images.data && images.data.length === 0)
    return (
      <p className="muted">
        O gerador precisa de uma imagem de origem. <Link to="/">Envie imagens</Link> primeiro.
      </p>
    )

  return (
    <div className="gen-layout">
      <aside className="stack">
        <div className="panel stack">
          <h3>Origem</h3>
          <div className="source-strip">
            {images.data?.map((img) => (
              <img
                key={img.id}
                src={img.thumb_url}
                alt={img.title}
                title={img.title}
                className={img.id === sourceId ? 'sel' : ''}
                onClick={() => setSearch({ origem: String(img.id) })}
              />
            ))}
          </div>
          <div className="row">
            <label className="field" style={{ flex: 1 }}>
              <span>Seed</span>
              <div className="row" style={{ flexWrap: 'nowrap', gap: '0.3rem' }}>
                <input type="number" min={0} value={seed} onChange={(e) => setSeed(Math.max(0, Number(e.target.value)))} style={{ flex: 1 }} />
                <button onClick={() => setSeed(Math.floor(Math.random() * 100000))} title="Seed aleatória" aria-label="Seed aleatória">⚄</button>
              </div>
            </label>
            <label className="field" style={{ width: 110 }}>
              <span>Lado máx. (px)</span>
              <input type="number" min={64} max={4096} step={64} value={maxSide} onChange={(e) => setMaxSide(Number(e.target.value))} />
            </label>
          </div>
        </div>

        <div className="panel stack">
          <h3>Operações (em ordem)</h3>
          {steps.map((s, i) => {
            const def = opDef(m, s.op.op)
            return (
              <div key={s.key} className={`op-card${s.enabled ? '' : ' disabled'}`}>
                <header>
                  <input type="checkbox" checked={s.enabled} onChange={(e) => update(s.key, { enabled: e.target.checked })} aria-label="Ativar operação" />
                  <strong>
                    {def?.title ?? s.op.op}
                    {def?.['x-process-category'] === 'operacional' && <span className="badge operacional" style={{ marginLeft: 6 }}>operacional</span>}
                    {PREVIEW_UNSUPPORTED.includes(s.op.op) && <span className="badge" style={{ marginLeft: 6 }}>só canônico</span>}
                  </strong>
                  <button className="ghost" disabled={i === 0} onClick={() => move(i, -1)} aria-label="Mover para cima">↑</button>
                  <button className="ghost" disabled={i === steps.length - 1} onClick={() => move(i, 1)} aria-label="Mover para baixo">↓</button>
                  <button className="ghost" onClick={() => setSteps(steps.filter((x) => x.key !== s.key))} aria-label="Remover">✕</button>
                </header>
                {def && <ParamForm def={def} value={s.op} onChange={(op) => update(s.key, { op })} />}
              </div>
            )
          })}
          <div className="row" style={{ flexWrap: 'nowrap' }}>
            <select value={addOp} onChange={(e) => setAddOp(e.target.value)} style={{ flex: 1 }}>
              {Object.keys(m.operation_defaults).map((k) => <option key={k} value={k}>{opDef(m, k)?.title ?? k}</option>)}
            </select>
            <button onClick={() => setSteps([...steps, ...toSteps([{ ...m.operation_defaults[addOp] }])])}>Adicionar</button>
          </div>
          <details>
            <summary>Parâmetros em JSON (copiar / colar)</summary>
            <div className="stack" style={{ marginTop: '0.5rem' }}>
              <textarea rows={8} className="mono" value={jsonText || JSON.stringify(params, null, 2)} onChange={(e) => setJsonText(e.target.value)} />
              <div className="row">
                <button onClick={() => navigator.clipboard.writeText(JSON.stringify(params, null, 2))}>Copiar</button>
                <button onClick={applyJson} disabled={!jsonText}>Aplicar JSON</button>
                <button className="ghost" onClick={() => setJsonText('')}>Restaurar</button>
              </div>
            </div>
          </details>
        </div>
      </aside>

      <section className="stack">
        <div className="panel stack">
          <div className="row">
            <h2 style={{ margin: 0, flex: 1 }}>Preview {source && <span className="muted small">· origem: {source.title || `#${source.id}`}</span>}</h2>
            <button className="primary" onClick={runGenerate} disabled={sourceId == null || !params.operations.length}>
              Gerar (canônico)
            </button>
          </div>
          {error && <div className="error small">{error}</div>}
          <div className="grid-2">
            {source ? <GlPreview src={source.file_url} params={params} /> : <div className="muted">Escolha uma imagem de origem.</div>}
            <div className="stack">
              {jobId && job.data?.status !== 'done' && <JobProgress job={job.data} />}
              {result ? (
                <>
                  <Link to={`/imagens/${result.image_id}`} className="preview-wrap" title="Abrir ficha da imagem gerada">
                    <img src={`/api/images/${result.image_id}/file`} alt="Resultado canônico" />
                    <span className="preview-note">canônico (Python) · #{result.image_id}{result.reused ? ' · já existia' : ''}</span>
                  </Link>
                  {result.notes.length > 0 && <div className="small muted">{result.notes.join('; ')}</div>}
                </>
              ) : (
                !jobId && <p className="small muted">“Gerar” produz a imagem oficial (reprodutível, com parâmetros e seed registrados) e a analisa.</p>
              )}
            </div>
          </div>
        </div>

        <div className="panel stack">
          <h2>Varredura de parâmetro</h2>
          {sourceId != null && <SweepPanel meta={m} sourceId={sourceId} params={params} />}
        </div>
      </section>
    </div>
  )
}
