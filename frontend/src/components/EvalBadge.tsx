import type { EvalScore } from '@/lib/types'

interface Props {
  score: EvalScore
}

function tier(overall: number) {
  if (overall >= 8) return { label: `${overall.toFixed(1)} / 10`, cls: 'bg-emerald-50 text-emerald-700 border-emerald-100' }
  if (overall >= 6) return { label: `${overall.toFixed(1)} / 10`, cls: 'bg-amber-50 text-amber-700 border-amber-100' }
  return              { label: `${overall.toFixed(1)} / 10`, cls: 'bg-rose-50 text-rose-700 border-rose-100' }
}

export function EvalBadge({ score }: Props) {
  const { label, cls } = tier(score.overall)

  return (
    <div className="group relative inline-block">
      <span
        className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-0.5 text-xs font-medium cursor-default select-none ${cls}`}
      >
        {/* Star icon */}
        <svg className="h-3.5 w-3.5 flex-shrink-0" viewBox="0 0 16 16" fill="currentColor">
          <path d="M8 1.5l1.75 3.55 3.92.57-2.84 2.77.67 3.9L8 10.35 4.5 12.29l.67-3.9L2.33 5.62l3.92-.57L8 1.5z" />
        </svg>
        {label}
      </span>

      {/* Tooltip with dimension breakdown */}
      <div
        className="pointer-events-none absolute bottom-full left-1/2 -translate-x-1/2 mb-2 z-20
                   w-60 rounded-xl border border-edge bg-white p-3 shadow-lift
                   opacity-0 scale-95 group-hover:opacity-100 group-hover:scale-100
                   transition-all duration-150 origin-bottom"
      >
        <p className="text-xs font-medium text-ink mb-2">Score breakdown</p>
        <table className="w-full text-xs">
          <tbody>
            {([
              ['Clarity',        score.clarity],
              ['Specificity',    score.specificity],
              ['Persuasion',     score.persuasion],
              ['Voice match',    score.voice_match],
              ['Hook strength',  score.hook_strength],
              ['CTA strength',   score.cta_strength],
              ['Human feel',     score.human_feel],
            ] as [string, { score: number; reason: string }][]).map(([dim, d]) => (
              <tr key={dim}>
                <td className="text-ink-muted py-0.5 pr-2">{dim}</td>
                <td className="text-right font-medium text-ink tabular-nums">{d.score.toFixed(1)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        {score.notes && (
          <p className="mt-2 text-xs text-ink-muted leading-relaxed border-t border-edge pt-2">
            {score.notes}
          </p>
        )}
      </div>
    </div>
  )
}
