// Cliente da API do Glitch Doctor. Tipos espelham glitch_api/schemas.py.

export type Category = 'operacional' | 'manipulado' | 'sintetico' | 'desconhecido'

export interface Metric {
  key: string
  path: string
  label: string
  group: string
  description: string
  explain: string // o que mede, em linguagem simples (glossário)
  read: string // como ler os valores
}

export interface JsonSchemaProp {
  title?: string
  type?: string
  enum?: (string | number)[]
  const?: string
  default?: unknown
  minimum?: number
  maximum?: number
  items?: { type?: string }
}

export interface JsonSchemaDef {
  title?: string
  description?: string
  properties: Record<string, JsonSchemaProp>
  'x-process-category'?: string
}

export interface Meta {
  version: string
  analysis_version: string
  generator_version: string
  process_categories: Category[]
  metrics: Metric[]
  generator_schema: { $defs: Record<string, JsonSchemaDef> }
  operation_defaults: Record<string, Operation>
}

export interface Operation {
  op: string
  [field: string]: unknown
}

export interface GeneratorParams {
  seed: number
  max_side: number
  operations: Operation[]
}

export interface Collection {
  id: number
  name: string
  description: string
  created_at: string
  image_count: number
}

export interface ImageItem {
  id: number
  sha256: string
  width: number
  height: number
  collection_id: number | null
  title: string
  author: string
  year: number | null
  source_url: string
  license: string
  rights_notes: string
  process_category: Category
  origin: 'upload' | 'generated' | 'sweep'
  is_reference_holdout: boolean
  created_at: string
  file_url: string
  thumb_url: string
  analysis_id: number | null
  metrics: Record<string, number> | null
}

export interface ImageDetail extends ImageItem {
  generation: {
    source_image_id: number | null
    params: GeneratorParams
    seed: number
    generator_version: string
    notes: string[]
    created_at: string
  } | null
  derived_count: number
}

export interface Cluster {
  rgb: [number, number, number]
  rgb255: [number, number, number]
  hex: string
  lab: [number, number, number]
  proportion: number
  nearest_vertex: string
  vertex_distance: number
}

export interface Palette {
  color_space: 'rgb' | 'lab'
  k: number
  clusters: Cluster[]
  vertex_proximity: number
}

export interface Features {
  chromatic: {
    palette_rgb: Palette
    palette_lab: Palette
    pixel_vertex: {
      proximity_index: number
      baseline_uniform: number
      near_radius: number
      near_fraction: number
      distribution: Record<string, number>
      near_distribution: Record<string, number>
    }
    global_stats: { mean_saturation: number; mean_chroma: number; colorfulness: number }
  }
  spatial: {
    grid: number
    occupancy: number[][][]
    cluster_spread: number[]
    band_orientation: number
    coherence_anisotropy: number
    fragmented_fraction: number
    components_per_10k: number
  }
  structural: {
    edge_orientation_hist: number[]
    edge_orientation_index: number
    blockiness_8: number
    blockiness_16: number
    repetition_strength: number
    repetition_lag: [number, number]
    channel_shift_r: [number, number]
    channel_shift_b: [number, number]
    channel_misalignment: number
  }
  statistical: {
    luminance_entropy: number
    channel_entropy: number[]
    palette_entropy: number
    spectral_bands: Record<string, number>
    spectral_angle_hist: number[]
    spectral_orientation_index: number
    periodicity_peak: number
  }
  artifacts: string[]
}

export interface Analysis {
  id: number
  image_id: number
  analysis_version: string
  created_at: string
  metrics: Record<string, number>
  features: Features
  artifacts: Record<string, string>
}

export interface SweepPoint {
  value: number
  image_id: number
  analysis_id: number
  metrics: Record<string, number>
}

export interface Job {
  id: string
  kind: 'analyze' | 'generate' | 'sweep'
  status: 'queued' | 'running' | 'done' | 'error'
  progress: number
  message: string
  result: Record<string, unknown> | null
  error: string | null
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let detail = res.statusText
    try {
      const body = await res.json()
      detail = typeof body.detail === 'string' ? body.detail : JSON.stringify(body.detail)
    } catch {
      /* corpo não-JSON */
    }
    throw new ApiError(res.status, detail)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

const json = (body: unknown, method = 'POST'): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
})

export const api = {
  meta: () => request<Meta>('/api/meta'),
  collections: () => request<Collection[]>('/api/collections'),
  createCollection: (name: string, description = '') =>
    request<Collection>('/api/collections', json({ name, description })),
  images: (params: { collection_id?: number; category?: string } = {}) => {
    const q = new URLSearchParams()
    if (params.collection_id != null) q.set('collection_id', String(params.collection_id))
    if (params.category) q.set('category', params.category)
    return request<ImageItem[]>(`/api/images?${q}`)
  },
  image: (id: number) => request<ImageDetail>(`/api/images/${id}`),
  patchImage: (id: number, body: Partial<ImageItem>) => request<ImageItem>(`/api/images/${id}`, json(body, 'PATCH')),
  deleteImage: (id: number) => request<void>(`/api/images/${id}`, { method: 'DELETE' }),
  analysis: (imageId: number) => request<Analysis>(`/api/images/${imageId}/analysis`),
  reanalyze: (imageId: number) => request<Job>(`/api/images/${imageId}/analyze`, { method: 'POST' }),
  upload: (form: FormData) =>
    request<{ images: ImageItem[]; existing: number[]; job_id: string | null }>('/api/images', {
      method: 'POST',
      body: form,
    }),
  job: (id: string) => request<Job>(`/api/jobs/${id}`),
  generate: (source_image_id: number, params: GeneratorParams) =>
    request<Job>('/api/generate', json({ source_image_id, params })),
  sweep: (body: { source_image_id: number; params: GeneratorParams; op_index: number; field: string; values: number[] }) =>
    request<Job>('/api/sweep', json(body)),
}
