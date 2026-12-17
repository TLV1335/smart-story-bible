import { useEffect, useId, useRef, type MouseEvent, type ReactNode } from 'react'

interface AppConfirmDialogProps {
  open: boolean
  title: string
  message: string
  confirmLabel: string
  cancelLabel?: string
  busy?: boolean
  busyLabel?: string
  danger?: boolean
  details?: ReactNode
  onCancel: () => void
  onConfirm: () => void
}

export function AppConfirmDialog({
  open,
  title,
  message,
  confirmLabel,
  cancelLabel = 'Hủy',
  busy = false,
  busyLabel,
  danger = false,
  details,
  onCancel,
  onConfirm,
}: AppConfirmDialogProps) {
  const dialogRef = useRef<HTMLDialogElement | null>(null)
  const cancelButtonRef = useRef<HTMLButtonElement | null>(null)
  const titleId = useId()
  const messageId = useId()

  useEffect(() => {
    const dialog = dialogRef.current
    if (!dialog) return
    if (open) {
      if (!dialog.open) dialog.showModal()
      cancelButtonRef.current?.focus()
    } else if (dialog.open) {
      dialog.close()
    }
  }, [open])

  if (!open) return null

  function handleBackdropClick(event: MouseEvent<HTMLDialogElement>) {
    if (!busy && event.target === dialogRef.current) {
      onCancel()
    }
  }

  return (
    <dialog
      ref={dialogRef}
      className="app-confirm-dialog"
      aria-labelledby={titleId}
      aria-describedby={messageId}
      onCancel={(event) => {
        event.preventDefault()
        if (!busy) onCancel()
      }}
      onClick={handleBackdropClick}
    >
      <div className="app-confirm-panel">
        <h2 id={titleId} className="app-confirm-title">
          {title}
        </h2>
        <p id={messageId} className="app-confirm-message">
          {message}
        </p>
        {details && <div className="app-confirm-details">{details}</div>}
        <div className="app-confirm-actions">
          <button
            ref={cancelButtonRef}
            type="button"
            className="secondary-button"
            disabled={busy}
            onClick={onCancel}
          >
            {cancelLabel}
          </button>
          <button
            type="button"
            className={danger ? 'danger-button' : 'primary-button'}
            disabled={busy}
            onClick={onConfirm}
          >
            {busy && busyLabel ? busyLabel : confirmLabel}
          </button>
        </div>
      </div>
    </dialog>
  )
}
