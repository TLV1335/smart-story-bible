import { useEffect, useRef } from 'react'
import type { ChapterDetailResponse } from '../api/stories'

interface SourceQuoteDialogProps {
  detail: ChapterDetailResponse | null
  highlightParagraphId: string | null
  onClose: () => void
  onOpenDedicatedReader: (chapterId: string, paragraphId: string | null) => void
}

export function SourceQuoteDialog({
  detail,
  highlightParagraphId,
  onClose,
  onOpenDedicatedReader,
}: SourceQuoteDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null)
  const bodyRef = useRef<HTMLDivElement | null>(null)
  const pressedOutsideRef = useRef(false)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (detail) {
      if (!dialog.open) {
        dialog.showModal()
      }
      window.requestAnimationFrame(() => {
        const container = bodyRef.current
        if (!container) return
        if (highlightParagraphId) {
          const targetEl = document.getElementById(`popup-para-${highlightParagraphId}`)
          if (targetEl) {
            container.scrollTop = Math.max(0, targetEl.offsetTop - container.clientHeight / 3)
            return
          }
        }
        container.scrollTop = 0
      })
    } else if (dialog.open) {
      dialog.close()
    }
  }, [detail, highlightParagraphId])

  function isPointerOutside(clientX: number, clientY: number, el: HTMLDialogElement): boolean {
    const r = el.getBoundingClientRect()
    return clientX < r.left || clientX > r.right || clientY < r.top || clientY > r.bottom
  }

  return (
    <dialog
      ref={dialogRef}
      className="source-side-dialog"
      aria-labelledby="source-popup-title"
      onCancel={(e) => {
        e.preventDefault()
        onClose()
      }}
      onPointerDown={(e) => {
        const dialog = dialogRef.current
        pressedOutsideRef.current = dialog ? isPointerOutside(e.clientX, e.clientY, dialog) : false
      }}
      onPointerUp={(e) => {
        const dialog = dialogRef.current
        if (pressedOutsideRef.current && dialog && isPointerOutside(e.clientX, e.clientY, dialog)) {
          onClose()
        }
        pressedOutsideRef.current = false
      }}
    >
      {detail && (
        <div className="source-side-panel">
          <header className="source-side-header">
            <div>
              <span className="muted-text">Chương {detail.number}</span>
              <h2 id="source-popup-title" style={{ margin: '0.15rem 0 0', fontSize: '1.1rem' }}>
                {detail.title}
              </h2>
            </div>
            <div className="button-group">
              <button
                type="button"
                className="secondary-button compact-button"
                onClick={() => onOpenDedicatedReader(detail.id, highlightParagraphId)}
              >
                Mở trang đọc
              </button>
              <button
                type="button"
                className="primary-button compact-button"
                autoFocus
                onClick={onClose}
              >
                Đóng (Esc)
              </button>
            </div>
          </header>

          <div ref={bodyRef} className="source-side-body">
            {detail.paragraphs.length === 0 ? (
              <p className="panel-desc">Chương này chưa có đoạn văn nào.</p>
            ) : (
              detail.paragraphs.map((para) => {
                const isTarget = para.id === highlightParagraphId
                return (
                  <p
                    key={para.id}
                    id={`popup-para-${para.id}`}
                    className={isTarget ? 'source-popup-para paragraph-highlight' : 'source-popup-para'}
                  >
                    <span className="para-num">[{para.position}]</span> {para.content}
                  </p>
                )
              })
            )}
          </div>
        </div>
      )}
    </dialog>
  )
}
