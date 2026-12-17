import { useCallback, useEffect, useRef, useState, type FormEvent, type MouseEvent } from 'react'
import { formatChapterTitle, type ChapterDetailResponse, type CharacterSummary } from '../api/stories'
import { LinkedParagraphText } from './LinkedParagraphText'

interface FullscreenReaderProps {
  storyTitle: string
  chapter: ChapterDetailResponse
  highlightedParagraphId: string | null
  theme: 'light' | 'dark'
  hasOpenDrawer?: boolean
  characters?: CharacterSummary[]
  onToggleTheme: (event: MouseEvent<HTMLButtonElement>) => void
  onNavigateChapter: (chapterId: string) => void
  onSelectEntity: (entityId: string) => void
  onClose: () => void
  onCreateClue?: (paragraphId: string, content: string, quoteText: string) => Promise<void>
  onAddKnowledge?: (
    characterId: string,
    paragraphId: string,
    content: string,
    quoteText: string,
  ) => Promise<void>
}

interface TextSelectionState {
  paragraphId: string
  quoteText: string
  top: number
  left: number
}

function readStoredNumber(key: string, fallback: number): number {
  try {
    const raw = localStorage.getItem(key)
    const parsed = raw ? Number(raw) : Number.NaN
    return Number.isFinite(parsed) ? parsed : fallback
  } catch {
    return fallback
  }
}

export function FullscreenReader({
  storyTitle,
  chapter,
  highlightedParagraphId,
  theme,
  hasOpenDrawer = false,
  characters = [],
  onToggleTheme,
  onNavigateChapter,
  onSelectEntity,
  onClose,
  onCreateClue,
  onAddKnowledge,
}: FullscreenReaderProps) {
  const [fontSizePx, setFontSizePx] = useState<number>(() => readStoredNumber('ssb:readerFontPx', 20))
  const [lineHeight, setLineHeight] = useState<number>(() => readStoredNumber('ssb:readerLineHeight', 1.9))
  const [progress, setProgress] = useState(0)
  const [selectionBar, setSelectionBar] = useState<TextSelectionState | null>(null)
  const [markModal, setMarkModal] = useState<{
    kind: 'clue' | 'knowledge'
    paragraphId: string
    quoteText: string
  } | null>(null)
  const [markInput, setMarkInput] = useState('')
  const [markCharId, setMarkCharId] = useState(() => characters[0]?.id ?? '')
  const [savingMark, setSavingMark] = useState(false)
  const [markError, setMarkError] = useState<string | null>(null)
  const scrollRef = useRef<HTMLDivElement | null>(null)
  const articleRef = useRef<HTMLElement | null>(null)

  const inspectSelection = useCallback(() => {
    const sel = window.getSelection()
    if (!sel || sel.isCollapsed || sel.rangeCount === 0) {
      setSelectionBar(null)
      return
    }
    const text = sel.toString().trim()
    if (text.length < 2) {
      setSelectionBar(null)
      return
    }
    const range = sel.getRangeAt(0)
    const common = range.commonAncestorContainer
    const el = common instanceof Element ? common : common.parentElement
    const paraEl = el?.closest<HTMLElement>('[data-paragraph-id]')
    if (!paraEl || !articleRef.current?.contains(paraEl)) {
      setSelectionBar(null)
      return
    }
    const paragraphId = paraEl.dataset.paragraphId || ''
    if (!paragraphId) {
      setSelectionBar(null)
      return
    }
    const rect = range.getBoundingClientRect()
    const top = Math.max(64, rect.top - 48)
    const left = Math.min(window.innerWidth - 260, Math.max(16, rect.left + rect.width / 2 - 130))
    setSelectionBar({ paragraphId, quoteText: text, top, left })
  }, [])

  useEffect(() => {
    setSelectionBar(null)
    setMarkModal(null)
  }, [chapter.id])

  useEffect(() => {
    if (!markCharId && characters[0]?.id) {
      setMarkCharId(characters[0].id)
    }
  }, [characters, markCharId])

  useEffect(() => {
    try {
      localStorage.setItem('ssb:readerFontPx', String(fontSizePx))
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }, [fontSizePx])

  useEffect(() => {
    try {
      localStorage.setItem('ssb:readerLineHeight', String(lineHeight))
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }, [lineHeight])

  // Phím tắt Esc, mũi tên trái/phải
  useEffect(() => {
    function handleKeyDown(e: KeyboardEvent) {
      const target = e.target as HTMLElement | null
      if (
        target &&
        (target.tagName === 'INPUT' ||
          target.tagName === 'TEXTAREA' ||
          target.tagName === 'SELECT' ||
          target.isContentEditable)
      ) {
        return
      }
      if (e.key === 'Escape') {
        if (markModal) {
          e.preventDefault()
          setMarkModal(null)
          return
        }
        if (hasOpenDrawer) {
          return
        }
        e.preventDefault()
        onClose()
      } else if (e.key === 'ArrowLeft' && chapter.prev_chapter_id) {
        e.preventDefault()
        onNavigateChapter(chapter.prev_chapter_id)
      } else if (e.key === 'ArrowRight' && chapter.next_chapter_id) {
        e.preventDefault()
        onNavigateChapter(chapter.next_chapter_id)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [chapter.prev_chapter_id, chapter.next_chapter_id, hasOpenDrawer, markModal, onClose, onNavigateChapter])

  // Cuộn tới đoạn được đánh dấu hoặc khôi phục vị trí đọc gần nhất
  useEffect(() => {
    const el = scrollRef.current
    if (!el) return
    if (highlightedParagraphId) {
      window.setTimeout(() => {
        document.getElementById(`fs-para-${highlightedParagraphId}`)?.scrollIntoView({
          behavior: 'smooth',
          block: 'center',
        })
      }, 40)
      return
    }
    const saved = readStoredNumber(`ssb:scroll:${chapter.id}`, 0)
    el.scrollTop = saved
  }, [chapter.id, highlightedParagraphId])

  function handleScroll() {
    const el = scrollRef.current
    if (!el) return
    const maxScroll = Math.max(1, el.scrollHeight - el.clientHeight)
    const pct = Math.min(100, Math.max(0, Math.round((el.scrollTop / maxScroll) * 100)))
    setProgress(pct)
    try {
      localStorage.setItem(`ssb:scroll:${chapter.id}`, String(Math.round(el.scrollTop)))
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }

  async function handleSubmitMark(e: FormEvent) {
    e.preventDefault()
    if (!markModal || !markInput.trim()) return
    setSavingMark(true)
    setMarkError(null)
    try {
      if (markModal.kind === 'clue' && onCreateClue) {
        await onCreateClue(markModal.paragraphId, markInput.trim(), markModal.quoteText)
      } else if (markModal.kind === 'knowledge' && onAddKnowledge && markCharId) {
        await onAddKnowledge(markCharId, markModal.paragraphId, markInput.trim(), markModal.quoteText)
      }
      setMarkModal(null)
      setMarkInput('')
      window.getSelection()?.removeAllRanges()
      setSelectionBar(null)
    } catch (err) {
      setMarkError(err instanceof Error ? err.message : 'Không lưu được đánh dấu.')
    } finally {
      setSavingMark(false)
    }
  }

  return (
    <div className="fs-reader-overlay" role="dialog" aria-modal="true" aria-label={`Đọc ${formatChapterTitle(chapter.number, chapter.title)}`}>
      <header className="fs-reader-toolbar">
        <div className="fs-reader-title">
          <span className="fs-story-name">{storyTitle}</span>
          <strong>
            {formatChapterTitle(chapter.number, chapter.title)}
          </strong>
        </div>

        <div className="fs-reader-controls">
          <button
            type="button"
            className="secondary-button"
            disabled={!chapter.prev_chapter_id}
            onClick={() => chapter.prev_chapter_id && onNavigateChapter(chapter.prev_chapter_id)}
          >
            ← Trước
          </button>
          <button
            type="button"
            className="secondary-button"
            disabled={!chapter.next_chapter_id}
            onClick={() => chapter.next_chapter_id && onNavigateChapter(chapter.next_chapter_id)}
          >
            Sau →
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={() => setFontSizePx((s) => Math.max(16, s - 2))}
            aria-label="Giảm cỡ chữ"
          >
            A-
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={() => setFontSizePx((s) => Math.min(28, s + 2))}
            aria-label="Tăng cỡ chữ"
          >
            A+
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={() => setLineHeight((lh) => (lh > 1.9 ? 1.75 : 2.1))}
          >
            {lineHeight > 1.9 ? 'Giãn: Thoáng' : 'Giãn: Vừa'}
          </button>
          <button type="button" className="secondary-button" onClick={onToggleTheme}>
            {theme === 'dark' ? 'Chế độ sáng' : 'Chế độ tối'}
          </button>
          <button type="button" className="primary-button" onClick={onClose}>
            Đóng (Esc)
          </button>
        </div>
      </header>

      <div className="fs-progress-track" aria-hidden="true">
        <div className="fs-progress-fill" style={{ width: `${progress}%` }} />
      </div>

      <div ref={scrollRef} className="fs-reader-scroll" onScroll={handleScroll}>
        <article
          ref={articleRef}
          className="fs-reader-article"
          style={{ fontSize: `${fontSizePx}px`, lineHeight: String(lineHeight) }}
          onMouseUp={inspectSelection}
          onKeyUp={inspectSelection}
        >
          <h1 className="fs-chapter-heading">{formatChapterTitle(chapter.number, chapter.title)}</h1>
          {chapter.paragraphs.length === 0 ? (
            <p className="muted-text">Chương này chưa có đoạn văn nào.</p>
          ) : (
            chapter.paragraphs.map((para) => {
              const isTarget = para.id === highlightedParagraphId
              return (
                <div
                  key={para.id}
                  id={`fs-para-${para.id}`}
                  data-paragraph-id={para.id}
                  className={isTarget ? 'fs-para paragraph-highlight' : 'fs-para'}
                >
                  <p className="fs-para-text">
                    <span className="para-num">[{para.position}]</span>{' '}
                    <LinkedParagraphText
                      text={para.content}
                      entityLinks={chapter.entity_links ?? []}
                      onSelectEntity={onSelectEntity}
                    />
                  </p>
                </div>
              )
            })
          )}

          <div className="fs-bottom-nav">
            <button
              type="button"
              className="secondary-button"
              disabled={!chapter.prev_chapter_id}
              onClick={() => chapter.prev_chapter_id && onNavigateChapter(chapter.prev_chapter_id)}
            >
              ← Chương trước
            </button>
            <span className="muted-text">Tiến độ: {progress}%</span>
            <button
              type="button"
              className="primary-button"
              disabled={!chapter.next_chapter_id}
              onClick={() => chapter.next_chapter_id && onNavigateChapter(chapter.next_chapter_id)}
            >
              Chương sau →
            </button>
          </div>
        </article>
      </div>

      {selectionBar && !markModal && (
        <div
          className="fs-selection-toolbar"
          style={{ top: `${selectionBar.top}px`, left: `${selectionBar.left}px` }}
          role="toolbar"
          aria-label="Đánh dấu đoạn đang bôi đen"
        >
          <button
            type="button"
            className="primary-button compact-button"
            onClick={() => {
              setMarkError(null)
              setMarkInput('')
              setMarkModal({
                kind: 'clue',
                paragraphId: selectionBar.paragraphId,
                quoteText: selectionBar.quoteText,
              })
            }}
          >
            Đánh dấu manh mối
          </button>
          {characters.length > 0 && (
            <button
              type="button"
              className="secondary-button compact-button"
              onClick={() => {
                setMarkError(null)
                setMarkInput('')
                setMarkModal({
                  kind: 'knowledge',
                  paragraphId: selectionBar.paragraphId,
                  quoteText: selectionBar.quoteText,
                })
              }}
            >
              Ghi điều nhân vật biết
            </button>
          )}
        </div>
      )}

      {markModal && (
        <div className="fs-mark-dialog" role="region" aria-label="Lưu đánh dấu">
          <form onSubmit={handleSubmitMark} className="clue-mark-form" style={{ margin: 0 }}>
            <strong>
              {markModal.kind === 'clue' ? 'Đánh dấu manh mối từ đoạn bôi đen' : 'Ghi điều nhân vật biết'}
            </strong>
            <span className="clue-quote">“{markModal.quoteText}”</span>
            {markModal.kind === 'knowledge' && (
              <select
                className="story-select"
                aria-label="Chọn nhân vật"
                value={markCharId}
                onChange={(e) => setMarkCharId(e.target.value)}
              >
                {characters.map((ch) => (
                  <option key={ch.id} value={ch.id}>
                    {ch.primary_name}
                  </option>
                ))}
              </select>
            )}
            <input
              type="text"
              className="search-input"
              value={markInput}
              onChange={(e) => setMarkInput(e.target.value)}
              placeholder={
                markModal.kind === 'clue'
                  ? 'Nội dung manh mối cần theo dõi...'
                  : 'Điều nhân vật vừa biết...'
              }
              autoFocus
            />
            {markError && <span className="error-text">{markError}</span>}
            <div className="button-group">
              <button
                type="submit"
                className="primary-button compact-button"
                disabled={savingMark || !markInput.trim()}
              >
                {savingMark ? 'Đang lưu...' : 'Lưu'}
              </button>
              <button
                type="button"
                className="secondary-button compact-button"
                onClick={() => setMarkModal(null)}
              >
                Hủy
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  )
}
