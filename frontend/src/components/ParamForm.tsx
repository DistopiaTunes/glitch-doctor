import type { JsonSchemaDef, JsonSchemaProp, Meta, Operation } from '../lib/api'

/** Definição do JSON Schema (Pydantic) correspondente a uma operação. */
export function opDef(meta: Meta, op: string): JsonSchemaDef | undefined {
  return Object.values(meta.generator_schema.$defs).find((d) => {
    const p = d.properties?.op
    return p && (p.const === op || p.enum?.[0] === op || p.default === op)
  })
}

export function numericFields(def: JsonSchemaDef | undefined): [string, JsonSchemaProp][] {
  if (!def) return []
  return Object.entries(def.properties).filter(
    ([k, p]) => k !== 'op' && (p.type === 'integer' || p.type === 'number') && p.minimum != null && p.maximum != null,
  )
}

function NumberParam({ name, prop, value, onChange }: { name: string; prop: JsonSchemaProp; value: number; onChange: (v: number) => void }) {
  const isInt = prop.type === 'integer'
  const step = isInt ? 1 : (prop.maximum! - prop.minimum!) / 100
  const clamp = (v: number) => Math.min(prop.maximum!, Math.max(prop.minimum!, isInt ? Math.round(v) : v))
  return (
    <div className="param">
      <span className="name">{prop.title ?? name}</span>
      <input type="range" min={prop.minimum} max={prop.maximum} step={step} value={value} onChange={(e) => onChange(clamp(Number(e.target.value)))} aria-label={prop.title ?? name} />
      <input type="number" min={prop.minimum} max={prop.maximum} step={step} value={isInt ? value : Number(value.toFixed(3))} onChange={(e) => onChange(clamp(Number(e.target.value)))} aria-label={`${prop.title ?? name} (valor)`} />
    </div>
  )
}

/** Controles gerados a partir do JSON Schema: título → rótulo, minimum/maximum → limites. */
export default function ParamForm({ def, value, onChange }: { def: JsonSchemaDef; value: Operation; onChange: (v: Operation) => void }) {
  const set = (k: string, v: unknown) => onChange({ ...value, [k]: v })
  return (
    <div>
      {Object.entries(def.properties).map(([k, p]) => {
        if (k === 'op') return null
        const v = value[k]
        if (p.enum)
          return (
            <label key={k} className="param">
              <span className="name">{p.title ?? k}</span>
              <select value={String(v)} onChange={(e) => set(k, e.target.value)} style={{ gridColumn: '1 / -1' }}>
                {p.enum.map((o) => <option key={String(o)} value={String(o)}>{String(o)}</option>)}
              </select>
            </label>
          )
        if (p.type === 'boolean')
          return (
            <label key={k} className="param" style={{ gridTemplateColumns: 'auto 1fr' }}>
              <input type="checkbox" checked={!!v} onChange={(e) => set(k, e.target.checked)} />
              <span>{p.title ?? k}</span>
            </label>
          )
        if ((p.type === 'integer' || p.type === 'number') && p.minimum != null && p.maximum != null)
          return <NumberParam key={k} name={k} prop={p} value={Number(v)} onChange={(n) => set(k, n)} />
        if (p.type === 'array')
          return (
            <label key={k} className="param">
              <span className="name">{p.title ?? k}</span>
              <input
                style={{ gridColumn: '1 / -1' }}
                placeholder="#ff00ff, #00ffff, …"
                value={(v as string[]).join(', ')}
                onChange={(e) => set(k, e.target.value.split(/[\s,]+/).filter((s) => /^#?[0-9a-f]{6}$/i.test(s)).map((s) => (s.startsWith('#') ? s : `#${s}`)))}
              />
            </label>
          )
        return null
      })}
    </div>
  )
}
