import * as Plot from '@observablehq/plot'
import { useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import type { Metric, SweepPoint } from '../lib/api'
import { fmt } from '../lib/hooks'
import PlotChart, { SERIES } from './PlotChart'

/**
 * Resultado de varredura: uma série por gráfico (parâmetro × métrica), em múltiplos pequenos.
 * Nunca dois eixos y no mesmo gráfico; a tabela ao lado traz todos os valores.
 * O eixo y é autoajustado, então cada gráfico mostra a amplitude: variações minúsculas não
 * devem ser lidas como efeito.
 */
function Multiple({ rows, metric, field }: { rows: Record<string, number>[]; metric: Metric; field: string }) {
  const options = useMemo<Plot.PlotOptions>(() => {
    const ys = rows.map((r) => r[metric.key])
    const lo = Math.min(...ys)
    const hi = Math.max(...ys)
    // Série constante: abre o domínio para o eixo não degenerar (a linha fica no meio).
    const pad = hi - lo < 1e-9 ? Math.max(Math.abs(hi) * 0.1, 0.01) : 0
    return {
      height: 140,
      marginLeft: 48,
      marginBottom: 32,
      marginRight: 14,
      x: { label: field, grid: false, ticks: 5 },
      y: { label: null, grid: true, nice: true, ticks: 4, ...(pad ? { domain: [lo - pad, hi + pad] } : {}) },
      marks: [
        Plot.lineY(rows, { x: 'value', y: metric.key, stroke: SERIES, strokeWidth: 2, curve: 'linear' }),
        Plot.dot(rows, { x: 'value', y: metric.key, fill: SERIES, r: 4, stroke: '#222222', strokeWidth: 2 }),
        Plot.ruleX(rows, Plot.pointerX({ x: 'value', stroke: '#555' })),
        Plot.tip(rows, Plot.pointerX({ x: 'value', y: metric.key, title: (d) => `${field} = ${fmt(d.value)}\n${metric.label}: ${fmt(d[metric.key])}` })),
      ],
    }
  }, [rows, metric, field])
  const ys = rows.map((r) => r[metric.key])
  const range = Math.max(...ys) - Math.min(...ys)
  const ref = Math.max(Math.abs(Math.max(...ys)), Math.abs(Math.min(...ys)), 1e-12)
  return (
    <div className="multiple">
      <div className="title" title={[metric.explain, metric.read].filter(Boolean).join('\n\n')}>
        {metric.label}
      </div>
      <div className="sub">
        amplitude {fmt(range, 4)} ({fmt((range / ref) * 100, 1)}%){metric.description ? ` · ${metric.description}` : ''}
      </div>
      <PlotChart options={options} ariaLabel={`${metric.label} em função de ${field}`} />
    </div>
  )
}

export default function SweepResults({ points, field, metrics }: { points: SweepPoint[]; field: string; metrics: Metric[] }) {
  const [view, setView] = useState<'charts' | 'table'>('charts')
  const rows = useMemo<Record<string, number>[]>(() => points.map((p) => ({ ...p.metrics, value: p.value, image_id: p.image_id })), [points])
  return (
    <div className="stack">
      <div className="sweep-strip">
        {points.map((p) => (
          <Link key={p.image_id + '-' + p.value} to={`/imagens/${p.image_id}`} title="Abrir ficha">
            <img src={`/api/images/${p.image_id}/thumb`} alt={`${field} = ${p.value}`} />
            {field} = {fmt(p.value)}
          </Link>
        ))}
      </div>
      <div className="row">
        <button className={view === 'charts' ? 'primary' : ''} onClick={() => setView('charts')}>Gráficos</button>
        <button className={view === 'table' ? 'primary' : ''} onClick={() => setView('table')}>Tabela</button>
      </div>
      {view === 'charts' ? (
        <div className="multiples">
          {metrics.map((m) => <Multiple key={m.key} rows={rows} metric={m} field={field} />)}
        </div>
      ) : (
        <div style={{ overflowX: 'auto' }}>
          <table className="data">
            <thead>
              <tr><th>{field}</th>{metrics.map((m) => <th key={m.key}>{m.label}</th>)}</tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.image_id + '-' + r.value}>
                  <td>{fmt(r.value)}</td>
                  {metrics.map((m) => <td key={m.key}>{fmt(r[m.key])}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  )
}
