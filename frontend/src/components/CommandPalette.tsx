import { useEffect, useMemo, useRef, useState } from 'react'
import type {
  ChapterSummaryItem,
  CharacterSummary,
  ClueItem,
  FactItem,
} from '../api/stories'

export interface CommandPaletteProps {
  open: boolean
  onClose: () => void
  chapters: ChapterSummaryItem[]
  characters: CharacterSummary[]
  facts: FactItem[]
  clues: ClueItem[]
  onSelectChapter: (chapterId: string) => void
  onSelectCharacter: (characterId: string) => void
  onSelectSource: (chapterId: string, paragraphId: string | null) => void
}

type ResultKind = 'fact' | 'character' | 'clue' | 'chapter'

interface PaletteItem {
  id: string
  kind: ResultKind
  title: string
  subtitle: string
  previewBody: string
  quoteText?: string
  badge: string
  chapterNumber?: number | null
  onSelect: () => void
}

function norm(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .trim()
}

export function CommandPalette({
  open,
  onClose,
  chapters,
  characters,
  facts,
  clues,
  onSelectChapter,
  onSelectCharacter,
  onSelectSource,
}: Readonly<CommandPaletteProps>) {
  const [query, setQuery] = useState('')
  const [activeIndex, setActiveIndex] = useState(0)
  const inputRef = useRef<HTMLInputElement | null>(null)

  useEffect(() => {
    if (!open) return
    setQuery('')
    setActiveIndex(0)
    const id = window.setTimeout(() => inputRef.current?.focus(), 20)
    return () => window.clearTimeout(id)
  }, [open])

  const results = useMemo<PaletteItem[]>(() => {
    const raw = query.trim()
    let mode: 'all' | 'char' | 'tang' | 'chapter' = 'all'
    let term = raw
    let tangFilter = ''
    let chapFilter: number | null = null

    if (raw.startsWith('@')) {
      mode = 'char'
      term = raw.slice(1).trim()
    } else if (raw.startsWith('#')) {
      mode = 'tang'
      const parts = raw.slice(1).trim().split(/\s+/)
      tangFilter = (parts[0] ?? '').toUpperCase()
      term = parts.slice(1).join(' ').trim()
    } else if (raw.toLowerCase().startsWith('c:')) {
      mode = 'chapter'
      const rest = raw.slice(2).trim()
      const numMatch = rest.match(/^(\d+)(.*)$/)
      if (numMatch) {
        chapFilter = Number(numMatch[1])
        term = numMatch[2].trim()
      } else {
        term = rest
      }
    }

    const q = norm(term)
    const items: PaletteItem[] = []

    if (mode === 'all' || mode === 'char') {
      for (const ch of characters) {
        const hay = norm(`${ch.primary_name} ${ch.aliases.join(' ')} ${ch.identity_summary ?? ''}`)
        if (q && !hay.includes(q)) continue
        items.push({
          id: `char-${ch.id}`,
          kind: 'character',
          title: ch.primary_name,
          subtitle: ch.aliases.length > 0 ? `Biệt danh: ${ch.aliases.join(', ')}` : 'Hồ sơ nhân vật',
          previewBody: ch.identity_summary?.trim() || `${ch.total_mentions} lần nhắc trong truyện.`,
          badge: 'Nhân vật',
          onSelect: () => {
            onSelectCharacter(ch.id)
            onClose()
          },
        })
      }
    }

    if (mode === 'all' || mode === 'tang' || mode === 'chapter') {
      for (const f of facts) {
        if (f.review_status === 'rejected') continue
        if (mode === 'tang' && tangFilter && (f.tang || '').toUpperCase() !== tangFilter) continue
        if (mode === 'chapter' && chapFilter !== null && f.chapter_number !== chapFilter) continue
        const short = f.short_title?.trim() || `${f.subject} — ${f.relation}`
        const hay = norm(`${short} ${f.subject} ${f.relation} ${f.object} ${f.quote_text}`)
        if (q && !hay.includes(q)) continue
        items.push({
          id: `fact-${f.id}`,
          kind: 'fact',
          title: short,
          subtitle: `Ch.${f.chapter_number}${f.tang ? ` · Tầng ${f.tang}` : ''}`,
          previewBody: `${f.subject} — ${f.relation}${f.object ? ` — ${f.object}` : ''}${
            f.truoc || f.sau ? `\nTrước: ${f.truoc ?? '—'} → Sau: ${f.sau ?? '—'}` : ''
          }`,
          quoteText: f.quote_text,
          badge: f.tang ? `Tầng ${f.tang}` : 'Dữ kiện',
          chapterNumber: f.chapter_number,
          onSelect: () => {
            onSelectSource(f.chapter_id, f.paragraph_id)
            onClose()
          },
        })
      }
    }

    if (mode === 'all' || mode === 'tang' || mode === 'chapter') {
      for (const clue of clues) {
        if (mode === 'tang' && tangFilter && (clue.tang || '').toUpperCase() !== tangFilter) continue
        if (mode === 'chapter' && chapFilter !== null && clue.planted_chapter !== chapFilter) continue
        const hay = norm(`${clue.content} ${clue.quote_text}`)
        if (q && !hay.includes(q)) continue
        items.push({
          id: `clue-${clue.id}`,
          kind: 'clue',
          title: clue.content,
          subtitle: `Manh mối${clue.planted_chapter ? ` · Ch.${clue.planted_chapter}` : ''} · ${
            clue.status === 'resolved' ? 'Đã trả' : 'Đang mở'
          }`,
          previewBody: clue.content,
          quoteText: clue.quote_text,
          badge: 'Manh mối',
          chapterNumber: clue.planted_chapter,
          onSelect: () => {
            if (clue.chapter_id) {
              onSelectSource(clue.chapter_id, clue.paragraph_id)
            }
            onClose()
          },
        })
      }
    }

    if (mode === 'all' || mode === 'chapter') {
      for (const chap of chapters) {
        if (mode === 'chapter' && chapFilter !== null && chap.number !== chapFilter) continue
        const hay = norm(`chuong ${chap.number} ${chap.title}`)
        if (q && !hay.includes(q)) continue
        items.push({
          id: `chap-${chap.id}`,
          kind: 'chapter',
          title: `Chương ${chap.number}: ${chap.title}`,
          subtitle: `${chap.paragraph_count} đoạn`,
          previewBody: `Mở dữ kiện và tóm tắt Chương ${chap.number}: ${chap.title}.`,
          badge: `Ch.${chap.number}`,
          chapterNumber: chap.number,
          onSelect: () => {
            onSelectChapter(chap.id)
            onClose()
          },
        })
      }
    }

    return items.slice(0, 30)
  }, [query, characters, facts, clues, chapters, onSelectCharacter, onSelectSource, onSelectChapter, onClose])

  useEffect(() => {
    setActiveIndex(0)
  }, [query])

  useEffect(() => {
    if (!open) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        event.preventDefault()
        onClose()
      } else if (event.key === 'ArrowDown') {
        event.preventDefault()
        setActiveIndex((prev) => (results.length > 0 ? (prev + 1) % results.length : 0))
      } else if (event.key === 'ArrowUp') {
        event.preventDefault()
        setActiveIndex((prev) =>
          results.length > 0 ? (prev - 1 + results.length) % results.length : 0,
        )
      } else if (event.key === 'Enter' && results[activeIndex]) {
        event.preventDefault()
        results[activeIndex].onSelect()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [open, results, activeIndex, onClose])

  if (!open) return null

  const activeItem = results[activeIndex] ?? null

  return (
    <div
      className="cmdk-backdrop"
      role="dialog"
      aria-modal="true"
      aria-label="Tìm nhanh toàn truyện"
      onMouseDown={(e) => {
        if (e.target === e.currentTarget) onClose()
      }}
    >
      <div className="cmdk-modal">
        <div className="cmdk-input-row">
          <input
            ref={inputRef}
            type="search"
            className="cmdk-input"
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Tìm dữ kiện, nhân vật, manh mối… (dùng @ nhân vật, #C tầng, c:2 chương)"
            aria-label="Ô tìm nhanh toàn truyện"
          />
          <kbd className="cmdk-kbd">Esc</kbd>
        </div>

        <div className="cmdk-hints">
          <button type="button" className="vfb-chip" onClick={() => setQuery('@')}>@ Nhân vật</button>
          <button type="button" className="vfb-chip" onClick={() => setQuery('#B ')}>#B Biến động</button>
          <button type="button" className="vfb-chip" onClick={() => setQuery('#C ')}>#C Hố mở</button>
          <button type="button" className="vfb-chip" onClick={() => setQuery('c:1 ')}>c:1 Chương</button>
        </div>

        <div className="cmdk-body">
          <ul className="cmdk-list" role="listbox" aria-label="Kết quả tìm nhanh">
            {results.length === 0 ? (
              <li className="cmdk-empty">Không có kết quả khớp “{query}”.</li>
            ) : (
              results.map((item, idx) => (
                <li key={item.id}>
                  <button
                    type="button"
                    role="option"
                    aria-selected={idx === activeIndex}
                    className={idx === activeIndex ? 'cmdk-item active' : 'cmdk-item'}
                    onMouseEnter={() => setActiveIndex(idx)}
                    onClick={() => item.onSelect()}
                  >
                    <span className="cmdk-item-title">{item.title}</span>
                    <span className="cmdk-item-meta">
                      <span className="cmdk-badge">{item.badge}</span>
                      <span>{item.subtitle}</span>
                    </span>
                  </button>
                </li>
              ))
            )}
          </ul>

          <div className="cmdk-preview">
            {activeItem ? (
              <>
                <div className="cmdk-preview-head">
                  <span className="cmdk-badge">{activeItem.badge}</span>
                  <strong>{activeItem.title}</strong>
                </div>
                <p className="cmdk-preview-body">{activeItem.previewBody}</p>
                {activeItem.quoteText?.trim() && (
                  <blockquote className="cmdk-preview-quote">“{activeItem.quoteText}”</blockquote>
                )}
                <button
                  type="button"
                  className="primary-button compact-button"
                  onClick={() => activeItem.onSelect()}
                >
                  Mở ngay (Enter)
                </button>
              </>
            ) : (
              <p className="panel-desc">Chọn một mục bên trái để xem trước câu gốc và chi tiết.</p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
