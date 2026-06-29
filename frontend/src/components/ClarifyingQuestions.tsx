'use client'

import { useState } from 'react'
import type { IncompleteBriefDetail, CopyRequest } from '@/lib/types'

interface Props {
  detail: IncompleteBriefDetail
  originalRequest: CopyRequest
  onSubmit: (updatedRequest: CopyRequest) => void
  onReset: () => void
}

export function ClarifyingQuestions({ detail, originalRequest, onSubmit, onReset }: Props) {
  const [answers, setAnswers] = useState<string[]>(detail.questions.map(() => ''))

  function handleSubmit(e: React.FormEvent) {
    e.preventDefault()

    const qa = detail.questions
      .map((q, i) => `Q${i + 1}. ${q}\nA${i + 1}. ${answers[i] || '(no answer)'}`)
      .join('\n\n')

    const updatedInput =
      `${originalRequest.raw_user_input}\n\n---\nAnswers to clarifying questions:\n\n${qa}`

    onSubmit({ ...originalRequest, raw_user_input: updatedInput })
  }

  return (
    <div className="card p-6 fade-up space-y-5">
      <div>
        <h2 className="text-base font-semibold text-ink">A few things before we write</h2>
        <p className="mt-1 text-sm text-ink-muted">
          Answer these questions so CopyForge can write you something specific, not generic.
        </p>
      </div>

      <form onSubmit={handleSubmit} className="space-y-5">
        {detail.questions.map((question, i) => (
          <div key={i}>
            <label className="block text-sm font-medium text-ink mb-2">
              {i + 1}.&ensp;{question}
            </label>
            <textarea
              rows={2}
              className="field resize-none"
              placeholder="Your answer…"
              value={answers[i]}
              onChange={(e) => {
                const next = [...answers]
                next[i] = e.target.value
                setAnswers(next)
              }}
            />
          </div>
        ))}

        <div className="flex items-center gap-3 pt-1">
          <button type="submit" className="btn-primary">
            Generate copy
          </button>
          <button type="button" onClick={onReset} className="btn-ghost">
            Start over
          </button>
        </div>
      </form>
    </div>
  )
}
