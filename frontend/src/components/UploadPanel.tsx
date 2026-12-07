import { useQueryClient } from '@tanstack/react-query'
import { useEffect, useRef, useState } from 'react'
import { api, type Category, type Collection } from '../lib/api'
import { CATEGORY_LABEL, useJob } from '../lib/hooks'
import JobProgress from './JobProgress'

interface Props {
  collections: Collection[]
  defaultCollectionId: number | null
  categories: Category[]
}

/** Envio com proveniência obrigatória (ESCOPO 7.1). */
export default function UploadPanel({ collections, defaultCollectionId, categories }: Props) {
  const qc = useQueryClient()
  const inputRef = useRef<HTMLInputElement>(null)
  const [files, setFiles] = useState<File[]>([])
  const [over, setOver] = useState(false)
  const [category, setCategory] = useState<string>('')
  const [author, setAuthor] = useState('')
  const [license, setLicense] = useState('')
  const [title, setTitle] = useState('')
  const [year, setYear] = useState('')
  const [sourceUrl, setSourceUrl] = useState('')
  const [rights, setRights] = useState('')
  const [holdout, setHoldout] = useState(false)
  const [collectionId, setCollectionId] = useState<string>(defaultCollectionId != null ? String(defaultCollectionId) : '')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [jobId, setJobId] = useState<string | null>(null)
  const job = useJob(jobId)

  const jobDone = job.data?.status === 'done'
  useEffect(() => {
    if (jobDone) {
      setJobId(null)
      qc.invalidateQueries({ queryKey: ['images'] })
    }
  }, [jobDone, qc])

  const submit = async () => {
    setError(null)
    setNotice(null)
    if (!files.length || !category) return
    const form = new FormData()
    files.forEach((f) => form.append('files', f))
    form.append('process_category', category)
    form.append('author', author.trim() || 'desconhecido')
    form.append('license', license.trim() || 'desconhecida')
    if (files.length === 1 && title.trim()) form.append('title', title.trim())
    if (year) form.append('year', year)
    if (sourceUrl) form.append('source_url', sourceUrl)
    if (rights) form.append('rights_notes', rights)
    if (collectionId) form.append('collection_id', collectionId)
    form.append('is_reference_holdout', String(holdout))
    setBusy(true)
    try {
      const res = await api.upload(form)
      setFiles([])
      setNotice(
        `${res.images.length} enviada(s)` + (res.existing.length ? `, ${res.existing.length} já existia(m) no acervo` : ''),
      )
      setJobId(res.job_id)
      qc.invalidateQueries({ queryKey: ['images'] })
      qc.invalidateQueries({ queryKey: ['collections'] })
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="panel stack">
      <h2>Enviar imagens</h2>
      <div
        className={`dropzone${over ? ' over' : ''}`}
        onClick={() => inputRef.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          setOver(true)
        }}
        onDragLeave={() => setOver(false)}
        onDrop={(e) => {
          e.preventDefault()
          setOver(false)
          setFiles([...e.dataTransfer.files].filter((f) => f.type.startsWith('image/')))
        }}
      >
        {files.length ? `${files.length} arquivo(s): ${files.map((f) => f.name).join(', ')}` : 'Arraste imagens aqui ou clique para escolher'}
        <input
          ref={inputRef}
          type="file"
          accept="image/*"
          multiple
          hidden
          onChange={(e) => setFiles([...(e.target.files ?? [])])}
        />
      </div>
      <div className="grid-2" style={{ gridTemplateColumns: 'repeat(auto-fit, minmax(180px, 1fr))' }}>
        <label className="field">
          <span className="req">Categoria de processo</span>
          <select value={category} onChange={(e) => setCategory(e.target.value)}>
            <option value="">escolha…</option>
            {categories.map((c) => (
              <option key={c} value={c}>{CATEGORY_LABEL[c]}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Coleção</span>
          <select value={collectionId} onChange={(e) => setCollectionId(e.target.value)}>
            <option value="">sem coleção</option>
            {collections.map((c) => (
              <option key={c.id} value={c.id}>{c.name}</option>
            ))}
          </select>
        </label>
        <label className="field">
          <span>Autoria</span>
          <input value={author} onChange={(e) => setAuthor(e.target.value)} placeholder="desconhecido" />
        </label>
        <label className="field">
          <span>Licença / direitos</span>
          <input value={license} onChange={(e) => setLicense(e.target.value)} placeholder="desconhecida" />
        </label>
        <label className="field">
          <span>Título {files.length > 1 && '(só para 1 arquivo)'}</span>
          <input value={title} onChange={(e) => setTitle(e.target.value)} disabled={files.length > 1} placeholder="nome do arquivo" />
        </label>
        <label className="field">
          <span>Ano</span>
          <input type="number" value={year} onChange={(e) => setYear(e.target.value)} />
        </label>
        <label className="field">
          <span>Fonte (URL)</span>
          <input value={sourceUrl} onChange={(e) => setSourceUrl(e.target.value)} />
        </label>
        <label className="field">
          <span>Notas de direitos</span>
          <input value={rights} onChange={(e) => setRights(e.target.value)} />
        </label>
      </div>
      <label className="row small muted">
        <input type="checkbox" checked={holdout} onChange={(e) => setHoldout(e.target.checked)} />
        Conjunto de referência separado (não usar para ajustar métricas)
      </label>
      <div className="row">
        <button className="primary" disabled={!files.length || !category || busy} onClick={submit}>
          {busy ? 'Enviando…' : 'Enviar e analisar'}
        </button>
        {!category && files.length > 0 && <span className="small muted">Escolha a categoria de processo.</span>}
        {notice && <span className="small muted">{notice}</span>}
        {error && <span className="small error">{error}</span>}
      </div>
      {jobId && <JobProgress job={job.data} />}
    </div>
  )
}
