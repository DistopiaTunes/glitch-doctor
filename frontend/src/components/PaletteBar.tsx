import type { Palette } from '../lib/api'

const ink = (rgb: [number, number, number]) =>
  0.299 * rgb[0] + 0.587 * rgb[1] + 0.114 * rgb[2] > 0.55 ? '#111' : '#fff'

/** Barra segmentada alta: as cores são os próprios dados (centróides do K-means). */
export default function PaletteBar({ palette, title }: { palette: Palette; title: string }) {
  return (
    <div>
      <div className="row small" style={{ justifyContent: 'space-between', marginBottom: 4 }}>
        <span>{title}</span>
        <span className="muted">proximidade aos vértices (centróides): {palette.vertex_proximity.toFixed(3)}</span>
      </div>
      <div className="palette-bar" role="img" aria-label={`Paleta ${title}`}>
        {palette.clusters.map((c) => (
          <div
            key={c.hex}
            className="seg"
            style={{ flex: c.proportion, background: c.hex, color: ink(c.rgb) }}
            title={`${c.hex} · ${(c.proportion * 100).toFixed(1)}% · vértice mais próximo: ${c.nearest_vertex} (d=${c.vertex_distance.toFixed(2)})`}
          >
            {c.proportion >= 0.07 ? `${Math.round(c.proportion * 100)}%` : ''}
          </div>
        ))}
      </div>
      <div className="palette-legend">
        {palette.clusters.map((c) => (
          <span key={c.hex}>
            <span className="sw" style={{ background: c.hex }} />
            <span className="mono">{c.hex}</span> {(c.proportion * 100).toFixed(1)}% → {c.nearest_vertex}
          </span>
        ))}
      </div>
    </div>
  )
}
