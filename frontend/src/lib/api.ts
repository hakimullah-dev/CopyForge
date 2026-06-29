import type {
  CopyOutput,
  CopyRequest,
  IncompleteBriefDetail,
  VoiceSummary,
} from './types'

// All calls go through Next.js route handlers so the API key stays server-side.

export type GenerateResult =
  | { ok: true; output: CopyOutput }
  | { ok: false; incomplete: true; detail: IncompleteBriefDetail }
  | { ok: false; incomplete: false; error: string }

export async function generateCopy(request: CopyRequest): Promise<GenerateResult> {
  const res = await fetch('/api/generate', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(request),
  })

  const data = await res.json()

  if (res.status === 422 && data?.detail?.type === 'incomplete_brief') {
    return { ok: false, incomplete: true, detail: data.detail as IncompleteBriefDetail }
  }

  if (!res.ok) {
    const message =
      typeof data?.detail === 'string'
        ? data.detail
        : 'Something went wrong. Check that the backend is running.'
    return { ok: false, incomplete: false, error: message }
  }

  return { ok: true, output: data as CopyOutput }
}

export async function listVoices(): Promise<VoiceSummary[]> {
  const res = await fetch('/api/voices', { cache: 'no-store' })
  if (!res.ok) throw new Error('Failed to load brand voices.')
  return res.json()
}

export async function createVoice(body: {
  name: string
  brand_name: string
  sample_copy: string
}): Promise<VoiceSummary> {
  const res = await fetch('/api/voices', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
  const data = await res.json()
  if (!res.ok) {
    const msg =
      typeof data?.detail === 'string' ? data.detail : 'Failed to create voice.'
    throw new Error(msg)
  }
  return data as VoiceSummary
}
