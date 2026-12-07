import type { Job } from '../lib/api'

export default function JobProgress({ job }: { job: Job | undefined }) {
  if (!job) return <div className="small muted">aguardando…</div>
  if (job.status === 'error')
    return (
      <div className="small error">
        Falhou: {job.message}
        {job.error && (
          <details>
            <summary>detalhes</summary>
            <pre style={{ whiteSpace: 'pre-wrap' }}>{job.error}</pre>
          </details>
        )}
      </div>
    )
  return (
    <div className="stack" style={{ gap: '0.3rem' }} role="status" aria-live="polite">
      <div className="progress" aria-hidden>
        <div style={{ width: `${Math.round(job.progress * 100)}%` }} />
      </div>
      <span className="small muted">
        {job.status === 'queued' ? 'na fila' : job.message} · {Math.round(job.progress * 100)}%
      </span>
    </div>
  )
}
