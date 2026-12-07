import { useQuery } from '@tanstack/react-query'
import { api, type Job } from './api'

export function useMeta() {
  return useQuery({ queryKey: ['meta'], queryFn: api.meta, staleTime: Infinity })
}

/** Consulta um job a cada 800 ms até terminar. */
export function useJob(jobId: string | null | undefined) {
  return useQuery({
    queryKey: ['job', jobId],
    queryFn: () => api.job(jobId!),
    enabled: !!jobId,
    refetchInterval: (q) => {
      const s = (q.state.data as Job | undefined)?.status
      return s === 'done' || s === 'error' ? false : 800
    },
  })
}

export const CATEGORY_LABEL: Record<string, string> = {
  operacional: 'Operacional',
  manipulado: 'Manipulado',
  sintetico: 'Sintético',
  desconhecido: 'Desconhecido',
}

export function fmt(v: number | null | undefined, digits = 3): string {
  if (v == null || Number.isNaN(v)) return '–'
  return v.toLocaleString('pt-BR', { maximumFractionDigits: digits, minimumFractionDigits: 0 })
}
