'use client'

import { useState } from 'react'
import type { CopyOutput } from '@/lib/types'
import { EvalBadge } from './EvalBadge'
import { StrategyPanel } from './StrategyPanel'

interface Props {
  output: CopyOutput
  onReset: () => void
}

function ClipboardIcon() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none">
      <rect x="5" y="2" width="8" height="11" rx="1.5" stroke="currentColor" strokeWidth="1.25" />
      <path d="M3 4.5H2a1 1 0 00-1 1V14a1 1 0 001 1h8a1 1 0 001-1v-1" stroke="currentColor" strokeWidth="1.25" strokeLinecap="round" />
    </svg>
  )
}

function CheckIcon() {
  return (
    <svg className="h-4 w-4" viewBox="0 0 16 16" fill="none">
      <path d="M2.5 8l4 4 7-7" stroke="currentColor" strokeWidth="1.5" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  )
}

function copyToClipboard(text: string) {
  if (navigator.clipboard) return navigator.clipboard.writeText(text)
  // Fallback
  const el = document.createElement('textarea')
  el.value = text
  document.body.appendChild(el)
  el.select()
  document.execCommand('copy')
  document.body.removeChild(el)
  return Promise.resolve()
}

function renderCopy(text: string) {
  // Convert the copy text into paragraphs, preserving [Section Label] markers
  // as visual dividers so the output is easy to scan.
  const lines = text.split('\n')
  const elements: React.ReactNode[] = []
  let paraBuffer: string[] = []

  function flushPara() {
    const content = paraBuffer.join(' ').trim()
    if (content) {
      elements.push(
        <p key={elements.length} className="mt-0 mb-0">
          {content}
        </p>
      )
    }
    paraBuffer = []
  }

  lines.forEach((line) => {
    const sectionMatch = line.match(/^\[(.+?)\]$/)
    if (sectionMatch) {
      flushPara()
      elements.push(
        <p
          key={elements.length}
          className="mt-6 mb-1 text-xs font-medium tracking-widest uppercase text-ink-faint"
        >
          {sectionMatch[1]}
        </p>
      )
    } else if (line.trim() === '') {
      flushPara()
    } else {
      paraBuffer.push(line)
    }
  })
  flushPara()

  return elements
}

export function CopyResult({ output, onReset }: Props) {
  const [copied, setCopied] = useState(false)

  async function handleCopy() {
    await copyToClipboard(output.final_content)
    setCopied(true)
    setTimeout(() => setCopied(false), 2000)
  }

  return (
    <div className="fade-up space-y-4">
      {/* Top bar */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <h2 className="text-base font-semibold text-ink">
            {output.brief.product_name || 'Your copy'}
          </h2>
          {output.eval_score && <EvalBadge score={output.eval_score} />}
        </div>

        <div className="flex items-center gap-2">
          {/* Word count */}
          <span className="text-xs text-ink-faint tabular-nums">
            {output.final_content.split(/\s+/).filter(Boolean).length} words
          </span>

          {/* Copy button */}
          <button
            onClick={handleCopy}
            className={`btn-secondary text-xs gap-1.5 ${copied ? 'text-emerald-700 border-emerald-100 bg-emerald-50' : ''}`}
          >
            {copied ? <CheckIcon /> : <ClipboardIcon />}
            {copied ? 'Copied!' : 'Copy'}
          </button>
        </div>
      </div>

      {/* Copy content — paper card with serif reading experience */}
      <div className="card px-7 py-8 shadow-lift">
        <div className="copy-body space-y-0">
          {renderCopy(output.final_content)}
        </div>

        {/* Email / ad variants */}
        {output.versions.some((v) => v.variants.length > 0) && (
          <div className="mt-8 pt-6 border-t border-edge">
            <p className="label">Variants</p>
            <div className="space-y-3 mt-2">
              {output.versions
                .flatMap((v) => v.variants)
                .map((variant, i) => (
                  <div key={i} className="rounded-lg border border-edge bg-paper px-4 py-3 text-sm text-ink leading-relaxed">
                    {variant}
                  </div>
                ))}
            </div>
          </div>
        )}
      </div>

      {/* Brief metadata strip */}
      <div className="flex flex-wrap gap-x-6 gap-y-1 text-xs text-ink-faint px-1">
        <span>
          <span className="font-medium text-ink-muted">Framework:</span>{' '}
          {output.blueprint.chosen_framework.toUpperCase().replace('_', '-')}
        </span>
        <span>
          <span className="font-medium text-ink-muted">Type:</span>{' '}
          {output.brief.content_type.replace(/_/g, ' ')}
        </span>
        <span>
          <span className="font-medium text-ink-muted">Tone:</span>{' '}
          {output.brief.tone}
        </span>
        <span>
          <span className="font-medium text-ink-muted">Audience:</span>{' '}
          {output.brief.target_audience}
        </span>
      </div>

      {/* Strategy panel */}
      <StrategyPanel blueprint={output.blueprint} />

      <div className="text-right">
        <button onClick={onReset} className="btn-ghost text-xs">
          ← Generate something else
        </button>
      </div>
    </div>
  )
}
