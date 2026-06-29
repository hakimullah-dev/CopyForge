'use client'

import { useEffect, useState } from 'react'
import { generateCopy } from '@/lib/api'
import { listVoices } from '@/lib/api'
import {
  CONTENT_TYPE_LABELS,
  TONE_LABELS,
  type ContentType,
  type CopyOutput,
  type CopyRequest,
  type IncompleteBriefDetail,
  type Tone,
  type VoiceSummary,
} from '@/lib/types'
import { PipelineStages } from './PipelineStages'
import { CopyResult } from './CopyResult'
import { ClarifyingQuestions } from './ClarifyingQuestions'

type Phase =
  | { name: 'idle' }
  | { name: 'loading' }
  | { name: 'done'; output: CopyOutput }
  | { name: 'clarifying'; detail: IncompleteBriefDetail; originalRequest: CopyRequest }
  | { name: 'error'; message: string }

const CONTENT_TYPES = Object.entries(CONTENT_TYPE_LABELS) as [ContentType, string][]
const TONES = Object.entries(TONE_LABELS) as [Tone, string][]

export function GenerateForm() {
  // Form values
  const [rawInput, setRawInput]       = useState('')
  const [contentType, setContentType] = useState<ContentType>('landing_page')
  const [tone, setTone]               = useState<Tone | ''>('')
  const [voiceId, setVoiceId]         = useState('')
  const [voices, setVoices]           = useState<VoiceSummary[]>([])

  // State machine
  const [phase, setPhase] = useState<Phase>({ name: 'idle' })

  useEffect(() => {
    listVoices()
      .then(setVoices)
      .catch(() => {/* voices are optional — don't block the form */})
  }, [])

  async function submit(request: CopyRequest) {
    setPhase({ name: 'loading' })

    const result = await generateCopy(request)

    if (result.ok) {
      setPhase({ name: 'done', output: result.output })
    } else if (result.incomplete) {
      setPhase({ name: 'clarifying', detail: result.detail, originalRequest: request })
    } else {
      setPhase({ name: 'error', message: result.error })
    }
  }

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()
    if (!rawInput.trim()) return

    const request: CopyRequest = {
      raw_user_input: rawInput.trim(),
      content_type: contentType,
      ...(tone        && { tone }),
      ...(voiceId     && { brand_voice_id: voiceId }),
    }
    submit(request)
  }

  function reset() {
    setPhase({ name: 'idle' })
  }

  return (
    <div className="mx-auto max-w-6xl px-6 py-8 lg:py-12">
      <div className="lg:grid lg:grid-cols-[380px_1fr] lg:gap-10 xl:gap-14">

        {/* ── Form panel ───────────────────────────────────────────── */}
        <aside>
          <div className="card p-6">
            <h1 className="text-lg font-semibold text-ink mb-1">Generate copy</h1>
            <p className="text-sm text-ink-muted mb-6 leading-relaxed">
              Describe what you need in plain language. CopyForge handles the rest.
            </p>

            <form onSubmit={handleSubmit} className="space-y-4">
              {/* Raw input */}
              <div>
                <label className="label" htmlFor="raw-input">Your brief</label>
                <textarea
                  id="raw-input"
                  rows={6}
                  className="field resize-none"
                  placeholder="e.g. Write a landing page for a B2B SaaS tool that helps sales teams qualify leads faster. Target audience is VP of Sales at mid-market companies."
                  value={rawInput}
                  onChange={(e) => setRawInput(e.target.value)}
                  required
                  disabled={phase.name === 'loading'}
                />
              </div>

              {/* Content type */}
              <div>
                <label className="label" htmlFor="content-type">Content type</label>
                <select
                  id="content-type"
                  className="field"
                  value={contentType}
                  onChange={(e) => setContentType(e.target.value as ContentType)}
                  disabled={phase.name === 'loading'}
                >
                  {CONTENT_TYPES.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </div>

              {/* Tone */}
              <div>
                <label className="label" htmlFor="tone">
                  Tone <span className="normal-case font-normal text-ink-faint">(optional)</span>
                </label>
                <select
                  id="tone"
                  className="field"
                  value={tone}
                  onChange={(e) => setTone(e.target.value as Tone | '')}
                  disabled={phase.name === 'loading'}
                >
                  <option value="">Let the agent decide</option>
                  {TONES.map(([value, label]) => (
                    <option key={value} value={value}>{label}</option>
                  ))}
                </select>
              </div>

              {/* Brand voice */}
              {voices.length > 0 && (
                <div>
                  <label className="label" htmlFor="voice">
                    Brand voice <span className="normal-case font-normal text-ink-faint">(optional)</span>
                  </label>
                  <select
                    id="voice"
                    className="field"
                    value={voiceId}
                    onChange={(e) => setVoiceId(e.target.value)}
                    disabled={phase.name === 'loading'}
                  >
                    <option value="">None</option>
                    {voices.map((v) => (
                      <option key={v.id} value={v.id}>{v.name}</option>
                    ))}
                  </select>
                </div>
              )}

              <div className="pt-1">
                <button
                  type="submit"
                  className="btn-primary w-full justify-center"
                  disabled={phase.name === 'loading' || !rawInput.trim()}
                >
                  {phase.name === 'loading' ? 'Running pipeline…' : 'Generate'}
                </button>
              </div>
            </form>

            {/* Quick reset link */}
            {(phase.name === 'done' || phase.name === 'clarifying' || phase.name === 'error') && (
              <button onClick={reset} className="btn-ghost mt-4 w-full justify-center">
                ← Start over
              </button>
            )}
          </div>
        </aside>

        {/* ── Right panel ─────────────────────────────────────────── */}
        <section className="mt-6 lg:mt-0">
          {phase.name === 'idle' && <IdlePlaceholder />}

          {phase.name === 'loading' && (
            <div className="flex items-center justify-center min-h-[320px]">
              <PipelineStages />
            </div>
          )}

          {phase.name === 'error' && (
            <div className="card p-6 fade-up border-rose-100 bg-rose-50">
              <p className="text-sm font-medium text-rose-700">Pipeline error</p>
              <p className="mt-1 text-sm text-rose-700/80">{phase.message}</p>
            </div>
          )}

          {phase.name === 'clarifying' && (
            <ClarifyingQuestions
              detail={phase.detail}
              originalRequest={phase.originalRequest}
              onSubmit={submit}
              onReset={reset}
            />
          )}

          {phase.name === 'done' && (
            <CopyResult output={phase.output} onReset={reset} />
          )}
        </section>
      </div>
    </div>
  )
}

function IdlePlaceholder() {
  return (
    <div className="flex min-h-[320px] flex-col items-center justify-center text-center px-6">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-xl bg-violet-50 border border-violet-100">
        <svg className="h-6 w-6 text-violet-600" fill="none" viewBox="0 0 24 24" stroke="currentColor">
          <path strokeLinecap="round" strokeLinejoin="round" strokeWidth={1.5}
            d="M16.862 4.487l1.687-1.688a1.875 1.875 0 112.652 2.652L10.582 16.07a4.5 4.5 0 01-1.897 1.13L6 18l.8-2.685a4.5 4.5 0 011.13-1.897l8.932-8.931zm0 0L19.5 7.125M18 14v4.75A2.25 2.25 0 0115.75 21H5.25A2.25 2.25 0 013 18.75V8.25A2.25 2.25 0 015.25 6H10"
          />
        </svg>
      </div>
      <p className="text-sm font-medium text-ink">Your copy will appear here</p>
      <p className="mt-1 text-sm text-ink-faint max-w-xs">
        Fill in the brief on the left and click Generate to start the pipeline.
      </p>
    </div>
  )
}
