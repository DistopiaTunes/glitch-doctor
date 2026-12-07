import type { Cluster } from '../lib/api'

/**
 * Onde cada cor da paleta aparece: uma grade 8×8 por cluster. Escala sequencial de um
 * único matiz (a própria cor do cluster), de transparente (0%) a opaca (100% da célula).
 */
export default function OccupancyGrid({
  occupancy,
  clusters,
  spread,
}: {
  occupancy: number[][][]
  clusters: Cluster[]
  spread: number[]
}) {
  return (
    <div className="occupancy">
      {occupancy.map((grid, k) => {
        const c = clusters[k]
        if (!c) return null
        return (
          <figure key={k} style={{ margin: 0 }}>
            <div className="occ-grid" style={{ gridTemplateColumns: `repeat(${grid.length}, 1fr)` }}>
              {grid.flatMap((row, y) =>
                row.map((v, x) => (
                  <div
                    key={`${y}-${x}`}
                    className="occ-cell"
                    title={`${c.hex}: ${(v * 100).toFixed(0)}% da célula (${x + 1}, ${y + 1})`}
                    style={{ background: c.hex, opacity: 0.06 + 0.94 * v }}
                  />
                )),
              )}
            </div>
            <figcaption className="small muted" style={{ marginTop: 3 }}>
              <span className="mono">{c.hex}</span> · espalh. {spread[k]?.toFixed(2)}
            </figcaption>
          </figure>
        )
      })}
    </div>
  )
}
