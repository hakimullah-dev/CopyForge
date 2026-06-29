'use client'

import { useEffect, useRef, useState } from 'react'
import { createVoice, listVoices } from '@/lib/api'
import type { VoiceSummary } from '@/lib/types'

function SpinnerIcon() {
  return (
    <svg
      className="h-4 w-4 animate-spin text-violet-600"
      viewBox="0 0 24 24" fill="none"
    >
      <circle className="opacity-25" cx="12" cy="12" r="10" stroke="currentColor" strokeWidth="4" />
      <path className="opacity-75" fill="currentColor"
        d="M4 12a8 8 0 018-8v4a4 4 0 00-4 4H4z" />
    </svg>
  )
}

function VoiceCard({ voice }: { voice: VoiceSummary }) {
  const date = new Date(voice.created_at).toLocaleDateString(undefined, {
    year: 'numeric', month: 'short', day: 'numeric',
  })
  return (
    <div className="card px-5 py-4 flex items-center justify-between gap-4">
      <div className="flex items-center gap-3 min-w-0">
        <span className="flex h-8 w-8 flex-shrink-0 items-center justify-center rounded-lg bg-violet-50 border border-violet-100 text-sm font-semibold text-violet-600">
          {voice.name.charAt(0).toUpperCase()}
        </span>
        <div className="min-w-0">
          <p className="text-sm font-medium text-ink truncate">{voice.name}</p>
          <p className="text-xs text-ink-faint">Created {date}</p>
        </div>
      </div>
      <span className="text-xs font-mono text-ink-faint flex-shrink-0 hidden sm:block">
        {voice.id.split('-')[0]}…
      </span>
    </div>
  )
}

export function VoicesClient() {
  const [voices, setVoices]       = useState<VoiceSummary[]>([])
  const [loading, setLoading]     = useState(true)
  const [error, setError]         = useState('')

  // Create form
  const [name, setName]           = useState('')
  const [brandName, setBrandName] = useState('')
  const [sampleCopy, setSample]   = useState('')
  const [creating, setCreating]   = useState(false)
  const [createError, setCreateError] = useState('')
  const formRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    load()
  }, [])

  async function load() {
    setLoading(true)
    try {
      const data = await listVoices()
      setVoices(data)
    } catch (e) {
      setError(e instanceof Error ? e.message : 'Failed to load voices.')
    } finally {
      setLoading(false)
    }
  }

  async function handleCreate(e: React.FormEvent) {
    e.preventDefault()
    if (!name.trim() || !brandName.trim() || !sampleCopy.trim()) return

    setCreating(true)
    setCreateError('')
    try {
      const voice = await createVoice({
        name: name.trim(),
        brand_name: brandName.trim(),
        sample_copy: sampleCopy.trim(),
      })
      setVoices((prev) => [voice, ...prev])
      setName('')
      setBrandName('')
      setSample('')
    } catch (e) {
      setCreateError(e instanceof Error ? e.message : 'Could not create voice.')
    } finally {
      setCreating(false)
    }
  }

  return (
    <div className="mx-auto max-w-5xl px-6 py-8 lg:py-12">
      <div className="mb-8">
        <h1 className="text-2xl font-semibold text-ink tracking-tight">Brand voices</h1>
        <p className="mt-1.5 text-sm text-ink-muted max-w-xl">
          Paste representative copy from a brand and CopyForge will reverse-engineer its voice —
          personality, vocabulary, reading level, and sample sentences — so every piece it writes
          sounds unmistakably on-brand.
        </p>
      </div>

      <div className="lg:grid lg:grid-cols-[1fr_380px] lg:gap-10 xl:gap-14">
        {/* ── Voice list ─────────────────────────────────────────── */}
        <section>
          {loading ? (
            <div className="flex items-center gap-2 text-sm text-ink-muted py-8">
              <SpinnerIcon /> Loading voices…
            </div>
          ) : error ? (
            <div className="card p-5 border-rose-100 bg-rose-50">
              <p className="text-sm text-rose-700">{error}</p>
              <button onClick={load} className="btn-ghost mt-2 text-rose-700">Retry</button>
            </div>
          ) : voices.length === 0 ? (
            <div className="rounded-xl border-2 border-dashed border-edge flex flex-col items-center justify-center py-16 text-center px-8">
              <div className="mb-3 h-10 w-10 rounded-xl border border-edge flex items-center justify-center">
                <svg className="h-5 w-5 text-ink-faint" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                  <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
                    d="M19 11a7 7 0 01-7 7m0 0a7 7 0 01-7-7m7 7v4m0 0H8m4 0h4m-4-8a3 3 0 01-3-3V5a3 3 0 116 0v6a3 3 0 01-3 3z" />
                </svg>
              </div>
              <p className="text-sm font-medium text-ink">No brand voices yet</p>
              <p className="mt-1 text-xs text-ink-faint">Use the form to analyse your first brand.</p>
            </div>
          ) : (
            <div className="space-y-2">
              {voices.map((v) => <VoiceCard key={v.id} voice={v} />)}
            </div>
          )}
        </section>

        {/* ── Create form ─────────────────────────────────────────── */}
        <aside ref={formRef}>
          <div className="card p-6">
            <h2 className="text-base font-semibold text-ink mb-1">Analyse a new brand</h2>
            <p className="text-xs text-ink-muted mb-5 leading-relaxed">
              Paste 200+ words of on-brand copy (website, emails, ads). The AI will extract
              the voice profile automatically.
            </p>

            <form onSubmit={handleCreate} className="space-y-4">
              <div>
                <label className="label" htmlFor="voice-name">Voice name</label>
                <input
                  id="voice-name"
                  type="text"
                  className="field"
                  placeholder="e.g. Acme Corp — Formal"
                  value={name}
                  onChange={(e) => setName(e.target.value)}
                  disabled={creating}
                  required
                />
              </div>

              <div>
                <label className="label" htmlFor="brand-name">Brand name</label>
                <input
                  id="brand-name"
                  type="text"
                  className="field"
                  placeholder="e.g. Acme Corp"
                  value={brandName}
                  onChange={(e) => setBrandName(e.target.value)}
                  disabled={creating}
                  required
                />
              </div>

              <div>
                <label className="label" htmlFor="sample-copy">
                  Sample copy
                </label>
                <textarea
                  id="sample-copy"
                  rows={8}
                  className="field resize-none"
                  placeholder="Paste emails, landing page copy, social posts — anything that represents how this brand writes."
                  value={sampleCopy}
                  onChange={(e) => setSample(e.target.value)}
                  disabled={creating}
                  required
                />
                <p className="mt-1 text-xs text-ink-faint">
                  Minimum ~200 words for a reliable profile.
                </p>
              </div>

              {createError && (
                <p className="text-xs text-rose-700 bg-rose-50 rounded-lg border border-rose-100 px-3 py-2">
                  {createError}
                </p>
              )}

              <button
                type="submit"
                disabled={creating || !name.trim() || !brandName.trim() || !sampleCopy.trim()}
                className="btn-primary w-full justify-center"
              >
                {creating && <SpinnerIcon />}
                {creating ? 'Analysing…' : 'Analyse & save voice'}
              </button>
            </form>
          </div>
        </aside>
      </div>
    </div>
  )
}
