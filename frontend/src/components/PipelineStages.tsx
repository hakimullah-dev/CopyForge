'use client'

import { useEffect, useState } from 'react'

const STAGES = [
  { id: 'brief',    label: 'Extracting brief',    ms: 0    },
  { id: 'strategy', label: 'Planning strategy',   ms: 3500 },
  { id: 'write',    label: 'Writing first draft',  ms: 7000 },
  { id: 'polish',   label: 'Polishing copy',       ms: 11500 },
]

function CheckIcon() {
  return (
    <svg className="h-4 w-4 text-emerald-700" viewBox="0 0 16 16" fill="none">
      <path d="M3 8l3.5 3.5L13 4" stroke="currentColor" strokeWidth="1.75" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function Dots() {
  return (
    <span className="flex items-center gap-0.5 ml-2">
      <span className="dot-1 inline-block h-1.5 w-1.5 rounded-full bg-violet-600" />
      <span className="dot-2 inline-block h-1.5 w-1.5 rounded-full bg-violet-600" />
      <span className="dot-3 inline-block h-1.5 w-1.5 rounded-full bg-violet-600" />
    </span>
  )
}

export function PipelineStages() {
  const [active, setActive] = useState(0)

  useEffect(() => {
    const timers = STAGES.slice(1).map((stage, i) =>
      setTimeout(() => setActive(i + 1), stage.ms)
    )
    return () => timers.forEach(clearTimeout)
  }, [])

  return (
    <div className="card p-6 space-y-0 max-w-sm mx-auto">
      <p className="text-xs font-medium tracking-wide uppercase text-ink-faint mb-5">
        Pipeline running
      </p>
      <ol className="space-y-4">
        {STAGES.map((stage, i) => {
          const done    = i < active
          const current = i === active
          const waiting = i > active

          return (
            <li key={stage.id} className="flex items-center gap-3">
              {/* Indicator */}
              <span
                className={[
                  'flex h-5 w-5 flex-shrink-0 items-center justify-center rounded-full border',
                  done    ? 'border-emerald-700 bg-emerald-50' : '',
                  current ? 'border-violet-600 bg-violet-50'   : '',
                  waiting ? 'border-edge bg-white'             : '',
                ].join(' ')}
              >
                {done && <CheckIcon />}
                {current && (
                  <span className="h-2 w-2 rounded-full bg-violet-600 animate-pulse" />
                )}
              </span>

              {/* Label */}
              <span
                className={[
                  'text-sm leading-none',
                  done    ? 'text-ink-muted line-through decoration-ink-faint' : '',
                  current ? 'text-ink font-medium'  : '',
                  waiting ? 'text-ink-faint' : '',
                ].join(' ')}
              >
                {stage.label}
              </span>

              {current && <Dots />}
            </li>
          )
        })}
      </ol>
    </div>
  )
}
