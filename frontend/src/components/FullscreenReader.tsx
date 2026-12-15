import { useEffect, useRef, useState, type MouseEvent } from 'react'
import type { ChapterDetailResponse } from '../api/stories'
import { LinkedParagraphText } from './LinkedParagraphText'

interface FullscreenReaderProps {
  storyTitle: string
  chapter: ChapterDetailResponse
  highlightedParagraphId: string | null
  theme: 'light' | 'dark'
  hasOpenDrawer?: boolean
  onToggleTheme: (event: MouseEvent<HTMLButtonElement>) => void
  onNavigateChapter: (chapterId: string) => void
  onSelectEntity: (entityId: string) => void
  onClose: () => void
  onMarkClue: (paragraphId: string, content: string) => void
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
  onToggleTheme,
  onNavigateChapter,
  onSelectEntity,
  onClose,
  onMarkClue,
}: FullscreenReaderProps) {
  const [fontSizePx, setFontSizePx] = useState<number>(() => readStoredNumber('ssb:readerFontPx', 20))
  const [lineHeight, setLineHeight] = useState<number>(() => readStoredNumber('ssb:readerLineHeight', 1.9))
  const [progress, setProgress] = useState(0)
  const [activeParaNote, setActiveParaNote] = useState<string | null>(null)
  const scrollRef = useRef<HTMLDivElement | null>(null)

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
  }, [chapter.prev_chapter_id, chapter.next_chapter_id, hasOpenDrawer, onClose, onNavigateChapter])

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

  return (
    <div className="fs-reader-overlay" role="dialog" aria-modal="true" aria-label={`Đọc ${chapter.title}`}>
      <header className="fs-reader-toolbar">
        <div className="fs-reader-title">
          <span className="fs-story-name">{storyTitle}</span>
          <strong>
            Chương {chapter.number}: {chapter.title}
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
          className="fs-reader-article"
          style={{ fontSize: `${fontSizePx}px`, lineHeight: String(lineHeight) }}
        >
          <h1 className="fs-chapter-heading">{chapter.title}</h1>
          {chapter.paragraphs.length === 0 ? (
            <p className="muted-text">Chương này chưa có đoạn văn nào.</p>
          ) : (
            chapter.paragraphs.map((para) => {
              const isTarget = para.id === highlightedParagraphId
              return (
                <div
                  key={para.id}
                  id={`fs-para-${para.id}`}
                  className={isTarget ? 'fs-para paragraph-highlight' : 'fs-para'}
                >
                  <p className="fs-para-text">
                    <span className="para-num">[{para.position}]</span>{' '}
                    <LinkedParagraphText
                      text={para.content}
                      entityLinks={chapter.entity_links ?? []}
                      onSelectEntity={onSelectEntity}
                    />
                    {para.has_clue && (
                      <button
                        type="button"
                        className="para-tag clue para-tag-btn"
                        onClick={() =>
                          setActiveParaNote((prev) => (prev === para.id ? null : para.id))
                        }
                      >
                        Manh mối
                      </button>
                    )}
                    {para.has_fact && (
                      <button
                        type="button"
                        className="para-tag fact para-tag-btn"
                        onClick={() =>
                          setActiveParaNote((prev) => (prev === para.id ? null : para.id))
                        }
                      >
                        Dữ kiện
                      </button>
                    )}
                  </p>
                  {activeParaNote === para.id && (
                    <div className="fs-para-popover">
                      <span>Đoạn {para.position} đã gắn dữ kiện/manh mối trong kho.</span>
                      <button
                        type="button"
                        className="secondary-button compact-button"
                        onClick={() => {
                          onClose()
                          onMarkClue(para.id, para.content)
                        }}
                      >
                        Đánh dấu thêm manh mối
                      </button>
                    </div>
                  )}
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
    </div>
  )
}
