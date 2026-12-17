import { useCallback, useEffect, useState } from 'react'
import { AppConfirmDialog } from './AppConfirmDialog'
import { fetchImportBatches, rollbackImportBatch, type ImportBatchItem } from '../api/stories'

interface ImportBatchesPanelProps {
  storyId: string
  onRolledBack?: () => void
}

export function ImportBatchesPanel({ storyId, onRolledBack }: ImportBatchesPanelProps) {
  const [batches, setBatches] = useState<ImportBatchItem[]>([])
  const [loading, setLoading] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [pendingRollback, setPendingRollback] = useState<ImportBatchItem | null>(null)

  const reload = useCallback(async () => {
    if (!storyId) return
    setLoading(true)
    setError(null)
    try {
      const res = await fetchImportBatches(storyId)
      setBatches(res.batches)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được nhật ký lô nhập.')
    } finally {
      setLoading(false)
    }
  }, [storyId])

  useEffect(() => {
    void reload()
  }, [reload])

  async function handleRollback(batch: ImportBatchItem) {
    setPendingRollback(null)
    setBusyId(batch.id)
    setError(null)
    setNotice(null)
    try {
      const res = await rollbackImportBatch(storyId, batch.id)
      setNotice(`Đã quay lui ${res.reverted_count} mục trong lô ${batch.source_chapter_range}.`)
      await reload()
      onRolledBack?.()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không quay lui được lô nhập.')
    } finally {
      setBusyId(null)
    }
  }

  return (
    <section className="panel-card" aria-label="Nhật ký nhập theo lô và quay lui">
      <div className="section-header" style={{ marginBottom: '0.5rem' }}>
        <div>
          <h2>Nhật ký ghi theo lô &amp; Quay lui</h2>
          <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
            Mỗi lần nạp chương hoặc dữ kiện được ghi thành một lô giao dịch. Có thể quay lui cả lô nếu phát hiện nhầm lẫn.
          </p>
        </div>
        <button type="button" className="secondary-btn" onClick={() => void reload()} disabled={loading}>
          Làm mới
        </button>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="success-banner">{notice}</div>}

      {batches.length === 0 ? (
        <p className="muted-text">Chưa có lô nhập nào được ghi nhận cho truyện này.</p>
      ) : (
        <ul className="clue-list">
          {batches.slice(0, 10).map((b) => (
            <li
              key={b.id}
              className="clue-item"
              style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}
            >
              <div>
                <strong>
                  {b.batch_kind === 'chapters' ? 'Nạp chương' : 'Nạp dữ kiện'} · {b.source_chapter_range}
                </strong>{' '}
                <span className="badge-tag">{b.item_count} mục</span>{' '}
                <span className="badge-tag">{b.status === 'rolled_back' ? 'Đã quay lui' : 'Đã ghi'}</span>
                <div className="muted-text" style={{ fontSize: '0.85rem', marginTop: '0.2rem' }}>
                  Người ghi: {b.actor} · Lúc: {b.created_at}
                  {b.rolled_back_at ? ` · Quay lui lúc: ${b.rolled_back_at}` : ''}
                </div>
              </div>
              {b.status === 'committed' && (
                <button
                  type="button"
                  className="secondary-btn"
                  disabled={busyId !== null}
                  onClick={() => setPendingRollback(b)}
                >
                  {busyId === b.id ? 'Đang quay lui...' : 'Quay lui cả lô'}
                </button>
              )}
            </li>
          ))}
        </ul>
      )}
      <AppConfirmDialog
        open={pendingRollback !== null}
        title="Xác nhận quay lui lô nhập"
        message={
          pendingRollback
            ? `Quay lui cả lô ${pendingRollback.batch_kind === 'chapters' ? 'chương' : 'dữ kiện'} (${pendingRollback.source_chapter_range}, ${pendingRollback.item_count} mục)?`
            : ''
        }
        confirmLabel="Xác nhận quay lui"
        busy={busyId !== null}
        busyLabel="Đang quay lui..."
        danger
        onCancel={() => setPendingRollback(null)}
        onConfirm={() => {
          if (pendingRollback) void handleRollback(pendingRollback)
        }}
      />
    </section>
  )
}
