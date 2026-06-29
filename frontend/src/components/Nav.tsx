'use client'

import Link from 'next/link'
import { usePathname } from 'next/navigation'

const links = [
  { href: '/',        label: 'Generate' },
  { href: '/voices',  label: 'Brand Voices' },
]

export function Nav() {
  const path = usePathname()

  return (
    <header className="sticky top-0 z-30 border-b border-edge bg-white/80 backdrop-blur-sm">
      <div className="mx-auto flex max-w-6xl items-center justify-between px-6 py-3">
        {/* Wordmark */}
        <Link
          href="/"
          className="flex items-center gap-2 text-base font-semibold tracking-tight text-ink hover:opacity-80 transition-opacity"
        >
          <span className="flex h-6 w-6 items-center justify-center rounded-md bg-violet-600 text-white text-xs font-bold leading-none">
            CF
          </span>
          CopyForge
        </Link>

        {/* Nav links */}
        <nav className="flex items-center gap-1">
          {links.map(({ href, label }) => {
            const active = path === href
            return (
              <Link
                key={href}
                href={href}
                className={[
                  'rounded-md px-3 py-1.5 text-sm transition-colors duration-150',
                  active
                    ? 'bg-violet-50 text-violet-600 font-medium'
                    : 'text-ink-muted hover:text-ink hover:bg-paper',
                ].join(' ')}
              >
                {label}
              </Link>
            )
          })}
        </nav>
      </div>
    </header>
  )
}
