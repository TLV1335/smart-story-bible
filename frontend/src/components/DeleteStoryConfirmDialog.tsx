import { useEffect, useRef } from 'react'
import type { StorySummary } from '../api/stories'

interface DeleteStoryConfirmDialogProps {
  story: StorySummary | null
  chapterCount: number
  deleting: boolean
  errorMessage: string | null
  onCancel: () => void
  onConfirm: () => void
}

export function DeleteStoryConfirmDialog({
  story,
  chapterCount,
  deleting,
  errorMessage,
  onCancel,
  onConfirm,
}: DeleteStoryConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null)

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (story) {
      if (!dialog.open) {
        dialog.showModal()
      }
    } else if (dialog.open) {
      dialog.close()
    }
  }, [story])

  return (
    <dialog
      ref={dialogRef}
      className="confirm-delete-dialog"
      aria-labelledby="delete-story-dialog-title"
      onCancel={(e) => {
        e.preventDefault()
        if (!deleting) {
          onCancel()
        }
      }}
    >
      {story && (
        <div className="confirm-delete-panel">
          <h1 id="delete-story-dialog-title" className="confirm-delete-title">
            Xác nhận xóa truyện
          </h1>
          <p className="confirm-delete-desc">
            Bạn sắp xóa vĩnh viễn truyện dưới đây khỏi kho trên máy nhà. Thao tác này không thể hoàn tác.
          </p>

          <div className="confirm-delete-summary">
            <div className="confirm-delete-row">
              <span>Tên truyện sẽ xóa:</span>
              <strong>{story.title}</strong>
            </div>
            <div className="confirm-delete-row">
              <span>Số chương sẽ bị xóa:</span>
              <strong>{chapterCount} chương</strong>
            </div>
          </div>

          <p className="confirm-delete-note">
            Toàn bộ chương, đoạn văn, nhân vật, dữ kiện và manh mối của truyện này sẽ bị xóa sạch. Các truyện khác trong kho vẫn được giữ nguyên.
          </p>

          {errorMessage && (
            <div className="status-banner status-error" role="alert" style={{ marginBottom: '0.75rem' }}>
              {errorMessage}
            </div>
          )}

          <div className="confirm-delete-actions">
            <button
              type="button"
              className="secondary-button"
              autoFocus
              disabled={deleting}
              onClick={onCancel}
            >
              Hủy
            </button>
            <button
              type="button"
              className="danger-button"
              disabled={deleting}
              onClick={onConfirm}
            >
              {deleting ? 'Đang xóa truyện...' : 'Xác nhận xóa truyện'}
            </button>
          </div>
        </div>
      )}
    </dialog>
  )
}
