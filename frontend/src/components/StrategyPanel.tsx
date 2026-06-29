'use client'

import { useState } from 'react'
import { FRAMEWORK_LABELS, type CopyBlueprint } from '@/lib/types'

interface Props {
  blueprint: CopyBlueprint
}

function ChevronIcon({ open }: { open: boolean }) {
  return (
    <svg
      className={`h-4 w-4 text-ink-muted transition-transform duration-200 ${open ? 'rotate-180' : ''}`}
      viewBox="0 0 16 16" fill="none"
    >
      <path d="M4 6l4 4 4-4" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

interface SectionProps {
  title: string
  children: React.ReactNode
  defaultOpen?: boolean
}

function Subsection({ title, children, defaultOpen = false }: SectionProps) {
  const [open, setOpen] = useState(defaultOpen)
  return (
    <div className="border-b border-edge last:border-b-0">
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-5 py-3.5 text-left"
      >
        <span className="text-xs font-medium tracking-wide uppercase text-ink-faint">{title}</span>
        <ChevronIcon open={open} />
      </button>
      {open && <div className="px-5 pb-4 text-sm text-ink leading-relaxed">{children}</div>}
    </div>
  )
}

export function StrategyPanel({ blueprint }: Props) {
  const [open, setOpen] = useState(false)

  return (
    <div className="mt-4 rounded-xl border border-edge bg-white overflow-hidden">
      {/* Toggle header */}
      <button
        type="button"
        onClick={() => setOpen((o) => !o)}
        className="flex w-full items-center justify-between px-5 py-4"
      >
        <div className="flex items-center gap-2.5">
          {/* Strategy icon */}
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-violet-50 border border-violet-100">
            <svg className="h-3.5 w-3.5 text-violet-600" viewBox="0 0 16 16" fill="none">
              <path d="M2 4h12M2 8h8M2 12h5" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" />
            </svg>
          </span>
          <span className="text-sm font-medium text-ink">Strategy</span>
          <span className="text-xs text-ink-faint">
            {FRAMEWORK_LABELS[blueprint.chosen_framework].split(' — ')[0]}
          </span>
        </div>
        <ChevronIcon open={open} />
      </button>

      {open && (
        <div className="border-t border-edge">
          <Subsection title="Framework" defaultOpen>
            <p className="text-violet-600 font-medium">
              {FRAMEWORK_LABELS[blueprint.chosen_framework]}
            </p>
            <p className="mt-2 text-ink-muted">{blueprint.rationale}</p>
          </Subsection>

          <Subsection title="Big idea">
            <p className="italic">&ldquo;{blueprint.big_idea}&rdquo;</p>
          </Subsection>

          <Subsection title="Emotional angle &amp; objection">
            <dl className="space-y-2">
              <div>
                <dt className="text-ink-faint text-xs mb-0.5">Emotional angle</dt>
                <dd>{blueprint.emotional_angle}</dd>
              </div>
              <div>
                <dt className="text-ink-faint text-xs mb-0.5">Objection to crush</dt>
                <dd>{blueprint.target_objection_to_crush}</dd>
              </div>
              <div>
                <dt className="text-ink-faint text-xs mb-0.5">CTA strategy</dt>
                <dd>{blueprint.cta_strategy}</dd>
              </div>
            </dl>
          </Subsection>

          {blueprint.section_plan.length > 0 && (
            <Subsection title="Section plan">
              <ol className="space-y-3">
                {blueprint.section_plan.map((item, i) => (
                  <li key={i} className="flex gap-3">
                    <span className="flex-shrink-0 flex h-5 w-5 items-center justify-center rounded-full bg-violet-50 border border-violet-100 text-xs font-medium text-violet-600">
                      {i + 1}
                    </span>
                    <div>
                      <p className="font-medium text-ink">{item.section}</p>
                      <p className="text-ink-muted text-xs mt-0.5">{item.intent}</p>
                    </div>
                  </li>
                ))}
              </ol>
            </Subsection>
          )}
        </div>
      )}
    </div>
  )
}
