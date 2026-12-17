import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  createStorySnapshot,
  diffStorySnapshot,
  fetchStorySnapshots,
  getStoryExportUrl,
  rollbackStorySnapshot,
  type StorySnapshotDiffResponse,
  type StorySnapshotItem,
} from '../api/stories'
import { AppConfirmDialog } from './AppConfirmDialog'

interface ExportAndVersionsPanelProps {
  storyId: string
  onRolledBack: () => Promise<void>
}

export function ExportAndVersionsPanel({ storyId, onRolledBack }: ExportAndVersionsPanelProps) {
  const [snapshots, setSnapshots] = useState<StorySnapshotItem[]>([])
  const [labelInput, setLabelInput] = useState('')
  const [activeDiff, setActiveDiff] = useState<StorySnapshotDiffResponse | null>(null)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)
  const [pendingRollback, setPendingRollback] = useState<StorySnapshotItem | null>(null)

  const reload = useCallback(async () => {
    if (!storyId) return
    try {
      setSnapshots(await fetchStorySnapshots(storyId))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được lịch sử phiên bản.')
    }
  }, [storyId])

  useEffect(() => {
    void reload()
  }, [reload])

  async function handleCreateSnapshot(e: FormEvent) {
    e.preventDefault()
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      await createStorySnapshot(storyId, labelInput.trim() || 'Bản chụp trước sửa lớn')
      setLabelInput('')
      setNotice('Đã chụp phiên bản mới thành công.')
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không chụp được phiên bản.')
    } finally {
      setBusy(false)
    }
  }

  async function handleViewDiff(snapId: string) {
    setError(null)
    try {
      setActiveDiff(await diffStorySnapshot(storyId, snapId))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không so sánh được khác biệt.')
    }
  }

  async function handleRollback(snap: StorySnapshotItem) {
    setPendingRollback(null)
    setBusy(true)
    setError(null)
    setNotice(null)
    try {
      const res = await rollbackStorySnapshot(storyId, snap.id)
      setNotice(
        `Đã quay lui về "${snap.label}" (${res.restored_chapters} chương, ${res.restored_facts} dữ kiện, ${res.restored_clues} manh mối).`,
      )
      setActiveDiff(null)
      await reload()
      await onRolledBack()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không quay lui được phiên bản.')
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="panel-card" aria-label="Xuất dữ liệu và lịch sử phiên bản">
      <div className="reader-header">
        <div>
          <h2>Xuất truyện &amp; Lịch sử phiên bản</h2>
          <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
            Xuất toàn văn + sổ tay ra Markdown hoặc Word (.docx), chụp phiên bản trước khi sửa lớn, xem khác biệt và quay lui.
          </p>
        </div>
        <div className="button-group">
          <a className="secondary-btn" href={getStoryExportUrl(storyId, 'md')} download>
            Xuất Markdown (.md)
          </a>
          <a className="primary-button" href={getStoryExportUrl(storyId, 'docx')} download>
            Xuất Word (.docx)
          </a>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="success-banner">{notice}</div>}

      <form onSubmit={handleCreateSnapshot} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.75rem' }}>
        <input
          type="text"
          className="search-input"
          placeholder="Tên mốc phiên bản (vd: Trước khi sửa Chương 10)..."
          value={labelInput}
          onChange={(e) => setLabelInput(e.target.value)}
        />
        <button type="submit" className="secondary-btn" disabled={busy}>
          Chụp phiên bản ngay
        </button>
      </form>

      {activeDiff && (
        <div className="unknown-zone" style={{ marginBottom: '0.75rem' }}>
          <strong>So sánh với hiện tại:</strong>{' '}
          Thêm {activeDiff.chapters_added.length} chương ({activeDiff.chapters_added.join(', ') || 'không'}) ·{' '}
          Xóa {activeDiff.chapters_removed.length} chương ·{' '}
          Sửa {activeDiff.chapters_changed.length} chương ·{' '}
          Chênh lệch {activeDiff.facts_diff_count} dữ kiện, {activeDiff.clues_diff_count} manh mối.
        </div>
      )}

      {snapshots.length === 0 ? (
        <p className="muted-text">Chưa có bản chụp phiên bản nào cho truyện này.</p>
      ) : (
        <ul className="clue-list">
          {snapshots.map((snap) => (
            <li
              key={snap.id}
              className="clue-item"
              style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem', flexWrap: 'wrap' }}
            >
              <div>
                <strong>{snap.label}</strong>{' '}
                <span className="muted-text" style={{ fontSize: '0.85rem' }}>
                  ({snap.created_at})
                </span>
              </div>
              <div className="button-group">
                <button type="button" className="secondary-btn" disabled={busy} onClick={() => void handleViewDiff(snap.id)}>
                  Xem khác biệt
                </button>
                <button type="button" className="secondary-btn" disabled={busy} onClick={() => setPendingRollback(snap)}>
                  Quay lui
                </button>
              </div>
            </li>
          ))}
        </ul>
      )}
      <AppConfirmDialog
        open={pendingRollback !== null}
        title="Xác nhận quay lui phiên bản"
        message={
          pendingRollback
            ? `Quay lui toàn bộ truyện về phiên bản "${pendingRollback.label}"? Hệ thống sẽ tự chụp bản hiện tại trước.`
            : ''
        }
        confirmLabel="Xác nhận quay lui"
        busy={busy}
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
