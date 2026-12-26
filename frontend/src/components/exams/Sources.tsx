import { ArrowUpRight } from 'lucide-react'
import type { Source } from '@/api/exams'
export function Sources({ links, date }: { links: Source[]; date: string }) {
  return (
    <footer className="exam-links row wrap">
      {links.map((l) => (
        <a key={l.url} href={l.url} target="_blank" rel="noopener noreferrer">
          {l.label}
          <ArrowUpRight size={14} />
        </a>
      ))}
      <small>核对于 {date}</small>
    </footer>
  )
}
