import type { Alignment, BatchDetail, BuildStatus, DNA, Home, Short, BackupStatusV2, BackupConnectionV2 } from './types'

const root = '/api/dataset'
async function response<T>(path: string, init?: RequestInit): Promise<T> {
  const result = await fetch(`${root}${path}`, init)
  if (!result.ok) {
    let detail = await result.text()
    try { detail = JSON.parse(detail).detail || detail } catch { /* plain error */ }
    throw new Error(String(detail))
  }
  return result.json() as Promise<T>
}
const json = (body: unknown): RequestInit => ({ method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) })
const id = (value: string) => encodeURIComponent(value)
export const dataset = {
  home: () => response<Home>('/home'),
  batch: (batchId: string) => response<BatchDetail>(`/batches/${id(batchId)}`),
  short: (shortId: string) => response<Short>(`/shorts/${id(shortId)}`),
  alignment: (shortId: string) => response<Alignment>(`/shorts/${id(shortId)}/alignment`),
  dna: (shortId: string) => response<DNA>(`/shorts/${id(shortId)}/dna`),
  reviewQueue: () => response<{ shorts: Short[] }>('/review-queue'),
  create: (body: unknown) => response<{ batch_id: string; source_id: string; status: string }>('/collections', json(body)),
  uploadSource: (batchId: string, file: File) => {
    const form = new FormData(); form.append('file', file)
    return response<{ status: string; bytes: number }>(`/collections/${id(batchId)}/source-upload`, { method: 'POST', body: form })
  },
  uploadShorts: (batchId: string, items: unknown[], files: File[]) => {
    const form = new FormData(); form.append('items', JSON.stringify(items))
    files.forEach(file => form.append('files', file, file.name))
    return response<{ accepted: number; items: Array<{ short_id?: string; status: string; error?: string }> }>(`/collections/${id(batchId)}/shorts/bulk`, { method: 'POST', body: form })
  },
  startBuild: (batchId: string, options: { generate_asr: boolean; local_visual: boolean; vocal_isolation: boolean }) => response<{ phase: string }>(`/batches/${id(batchId)}/build`, json(options)),
  buildStatus: (batchId: string) => response<BuildStatus>(`/batches/${id(batchId)}/status`),
  review: (body: unknown) => response('/reviews', json(body)),
  preference: (body: unknown) => response('/preferences', json(body)),
  backup: (body: { action?: 'prepare' | 'upload'; backend?: 'azure' | 'local'; backup_id?: string } = {}) => response('/backup', json(body)),
  backupStatus: () => response<BackupStatusV2>('/backup/status'),
  backupConnection: () => response<BackupConnectionV2>('/backup/connection'),
  verifyBackupRestore: () => response('/backup/verify', { method: 'POST' }),
}
