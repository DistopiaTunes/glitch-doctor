import * as Plot from '@observablehq/plot'
import { useEffect, useRef, useState } from 'react'

/**
 * Monta um gráfico do Observable Plot na largura real do contêiner (ResizeObserver),
 * para o texto não encolher quando o gráfico está num cartão estreito.
 */
export default function PlotChart({ options, ariaLabel }: { options: Plot.PlotOptions; ariaLabel: string }) {
  const ref = useRef<HTMLDivElement>(null)
  const [width, setWidth] = useState(0)

  useEffect(() => {
    const el = ref.current
    if (!el) return
    const ro = new ResizeObserver(([entry]) => setWidth(Math.floor(entry.contentRect.width)))
    ro.observe(el)
    return () => ro.disconnect()
  }, [])

  useEffect(() => {
    const el = ref.current
    if (!el || width === 0) return
    const chart = Plot.plot({
      style: { background: 'transparent', color: '#9c9c9c', fontSize: '11px', overflow: 'visible' },
      ...options,
      width: options.width ? Math.min(options.width, width) : width,
    })
    el.replaceChildren(chart)
    return () => chart.remove()
  }, [options, width])

  return <div ref={ref} className="plot" role="img" aria-label={ariaLabel} />
}

export const SERIES = '#338ced' // série única, slot 1 (modo escuro)
export const GRID = '#2e2e2e'

/** Histograma angular (12 faixas de 15°) como barras finas. */
export function angleBars(values: number[], label: string): Plot.PlotOptions {
  const data = values.map((v, i) => ({ angle: i * 15, label: `${i * 15}–${i * 15 + 15}°`, v }))
  return {
    width: 720,
    height: 170,
    marginLeft: 40,
    marginBottom: 32,
    x: { label: `${label} (°, 0 = horizontal)`, tickFormat: (d: number) => `${d}`, padding: 0.25 },
    y: { label: 'fração', grid: true, tickFormat: '.0%', ticks: 4 },
    marks: [
      Plot.ruleY([0], { stroke: GRID }),
      Plot.barY(data, { x: 'angle', y: 'v', fill: SERIES, rx: 2, insetLeft: 1, insetRight: 1 }),
      Plot.tip(data, Plot.pointerX({ x: 'angle', y: 'v', title: (d) => `${d.label}: ${(d.v * 100).toFixed(1)}%` })),
    ],
  }
}
