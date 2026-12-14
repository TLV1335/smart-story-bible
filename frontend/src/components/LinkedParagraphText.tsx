import { useMemo } from 'react'
import type { ChapterEntityMatchItem } from '../api/stories'

interface LinkedParagraphTextProps {
  text: string
  entityLinks: ChapterEntityMatchItem[]
  onSelectEntity: (entityId: string) => void
}

function escapeRegex(value: string): string {
  return value.replace(/[.*+?^${}()|[\]\\]/g, '\\$&')
}

export function LinkedParagraphText({ text, entityLinks, onSelectEntity }: LinkedParagraphTextProps) {
  const { regex, termMap } = useMemo(() => {
    const map = new Map<string, { entityId: string; kind: string }>()
    const terms: string[] = []
    for (const item of entityLinks) {
      const candidates = [item.primary_name, ...item.aliases]
      for (const raw of candidates) {
        const clean = raw.trim()
        if (clean.length < 2) continue
        const key = clean.toLowerCase()
        if (!map.has(key)) {
          map.set(key, { entityId: item.entity_id, kind: item.kind })
          terms.push(clean)
        }
      }
    }
    if (terms.length === 0) {
      return { regex: null as RegExp | null, termMap: map }
    }
    terms.sort((a, b) => b.length - a.length)
    const pattern = terms.map(escapeRegex).join('|')
    return {
      regex: new RegExp(`(?<![\\p{L}\\p{N}_])(${pattern})(?![\\p{L}\\p{N}_])`, 'giu'),
      termMap: map,
    }
  }, [entityLinks])

  if (!regex) {
    return <>{text}</>
  }

  const parts: Array<{ key: string; value: string; entityId?: string; kind?: string }> = []
  let lastIdx = 0
  regex.lastIndex = 0
  let match = regex.exec(text)
  let seq = 0
  while (match !== null) {
    if (match.index > lastIdx) {
      parts.push({ key: `t-${seq++}`, value: text.slice(lastIdx, match.index) })
    }
    const matchedText = match[0]
    const hit = termMap.get(matchedText.toLowerCase())
    if (hit) {
      parts.push({
        key: `e-${seq++}`,
        value: matchedText,
        entityId: hit.entityId,
        kind: hit.kind,
      })
    } else {
      parts.push({ key: `t-${seq++}`, value: matchedText })
    }
    lastIdx = match.index + matchedText.length
    match = regex.exec(text)
  }
  if (lastIdx < text.length) {
    parts.push({ key: `t-${seq++}`, value: text.slice(lastIdx) })
  }

  return (
    <>
      {parts.map((part) =>
        part.entityId ? (
          <button
            key={part.key}
            type="button"
            className={`entity-inline-link kind-${part.kind ?? 'character'}`}
            onClick={() => onSelectEntity(part.entityId!)}
            title="Bấm để xem hồ sơ tại chương đang đọc"
          >
            {part.value}
          </button>
        ) : (
          <span key={part.key}>{part.value}</span>
        ),
      )}
    </>
  )
}
