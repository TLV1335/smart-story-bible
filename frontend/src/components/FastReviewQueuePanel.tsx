import { useEffect, useMemo, useState } from 'react'
import { AppConfirmDialog } from './AppConfirmDialog'
import {
  mergeCharacterAlias,
  updateFactInline,
  type CharacterSummary,
  type FactItem,
} from '../api/stories'

interface FastReviewQueuePanelProps {
  storyId: string
  reviewQueue: FactItem[]
  characters: CharacterSummary[]
  busyAction: string | null
  reviewNotes: Record<string, string>
  onChangeNote: (factId: string, note: string) => void
  onReviewFact: (factId: string, decision: 'approved' | 'rejected' | 'pending') => void
  onOpenChapter: (chapterId: string, paragraphId: string | null) => void
  onReloadStory: () => Promise<void>
}

export function FastReviewQueuePanel({
  storyId,
  reviewQueue,
  characters,
  busyAction,
  reviewNotes,
  onChangeNote,
  onReviewFact,
  onOpenChapter,
  onReloadStory,
}: FastReviewQueuePanelProps) {
  const [reviewFilter, setReviewFilter] = useState<'pending' | 'approved' | 'rejected'>('pending')
  const [certaintyFilter, setCertaintyFilter] = useState<'all' | 'uncertain' | 'inferred' | 'confirmed'>('all')
  const [focusedFactId, setFocusedFactId] = useState<string | null>(null)
  const [editingFactId, setEditingFactId] = useState<string | null>(null)
  const [editSubject, setEditSubject] = useState('')
  const [editRelation, setEditRelation] = useState('')
  const [editObject, setEditObject] = useState('')
  const [editCertainty, setEditCertainty] = useState('confirmed')
  const [editTang, setEditTang] = useState('')
  const [editClueContent, setEditClueContent] = useState('')
  const [mergeTargetByFact, setMergeTargetByFact] = useState<Record<string, string>>({})
  const [pendingMerge, setPendingMerge] = useState<{
    fact: FactItem
    targetId: string
    targetName: string
  } | null>(null)
  const [localBusy, setLocalBusy] = useState(false)
  const [notice, setNotice] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const filteredItems = useMemo(
    () =>
      reviewQueue.filter((f) => {
        if (f.review_status !== reviewFilter) return false
        if (certaintyFilter !== 'all' && f.certainty !== certaintyFilter) return false
        return true
      }),
    [reviewQueue, reviewFilter, certaintyFilter],
  )

  useEffect(() => {
    if (filteredItems.length === 0) {
      setFocusedFactId(null)
      return
    }
    if (!focusedFactId || !filteredItems.some((f) => f.id === focusedFactId)) {
      setFocusedFactId(filteredItems[0].id)
    }
  }, [filteredItems, focusedFactId])

  function startInlineEdit(fact: FactItem) {
    setEditingFactId(fact.id)
    setEditSubject(fact.subject)
    setEditRelation(fact.relation)
    setEditObject(fact.object)
    setEditCertainty(fact.certainty)
    setEditTang(fact.tang ?? '')
    setEditClueContent(fact.clue_content ?? '')
  }

  async function saveInlineEdit(factId: string) {
    setLocalBusy(true)
    setError(null)
    try {
      await updateFactInline(storyId, factId, {
        subject: editSubject,
        relation: editRelation,
        object: editObject,
        certainty: editCertainty,
        tang: editTang,
        clue_content: editClueContent,
      })
      setEditingFactId(null)
      setNotice('Đã sửa dữ kiện tại chỗ.')
      await onReloadStory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không sửa được dữ kiện.')
    } finally {
      setLocalBusy(false)
    }
  }

  function requestMergeConfirm(fact: FactItem) {
    const targetId = mergeTargetByFact[fact.id] ?? ''
    if (!targetId) {
      setError('Vui lòng chọn nhân vật đích trước khi gộp.')
      return
    }
    const target = characters.find((c) => c.id === targetId)
    setError(null)
    setPendingMerge({
      fact,
      targetId,
      targetName: target?.primary_name ?? targetId,
    })
  }

  async function confirmMergeAlias() {
    if (!pendingMerge) return
    const { fact, targetId } = pendingMerge
    setLocalBusy(true)
    setError(null)
    try {
      const res = await mergeCharacterAlias(storyId, fact.subject, targetId)
      setNotice(`Đã gộp "${res.merged_alias}" làm biệt danh của ${res.target_name}.`)
      setPendingMerge(null)
      await onReloadStory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không gộp được nhân vật/biệt danh.')
    } finally {
      setLocalBusy(false)
    }
  }

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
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
      if (!focusedFactId || filteredItems.length === 0) return
      const idx = filteredItems.findIndex((f) => f.id === focusedFactId)
      if (idx < 0) return
      const current = filteredItems[idx]

      if (e.key === 'j' || e.key === 'J' || e.key === 'ArrowDown') {
        if (idx + 1 < filteredItems.length) {
          e.preventDefault()
          setFocusedFactId(filteredItems[idx + 1].id)
        }
      } else if (e.key === 'k' || e.key === 'K' || e.key === 'ArrowUp') {
        if (idx > 0) {
          e.preventDefault()
          setFocusedFactId(filteredItems[idx - 1].id)
        }
      } else if ((e.key === 'a' || e.key === 'A') && current.review_status === 'pending') {
        e.preventDefault()
        onReviewFact(current.id, 'approved')
      } else if ((e.key === 'r' || e.key === 'R') && current.review_status === 'pending') {
        e.preventDefault()
        onReviewFact(current.id, 'rejected')
      } else if ((e.key === 'u' || e.key === 'U') && current.review_status !== 'pending') {
        e.preventDefault()
        onReviewFact(current.id, 'pending')
      } else if (e.key === 'e' || e.key === 'E') {
        e.preventDefault()
        startInlineEdit(current)
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [focusedFactId, filteredItems, onReviewFact])

  return (
    <section className="panel-card" aria-label="Hàng đợi duyệt dữ kiện nhanh">
      <div className="reader-header">
        <div>
          <h2>Hàng chờ duyệt dữ kiện ({filteredItems.length})</h2>
          <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
            Phím tắt khi chọn dòng: <strong>A</strong> = Duyệt · <strong>R</strong> = Bỏ · <strong>U</strong> = Hoàn tác về chờ duyệt · <strong>E</strong> = Sửa tại chỗ · <strong>J/K</strong> = Di chuyển.
          </p>
        </div>
        <div className="button-group" style={{ flexWrap: 'wrap' }}>
          <select
            aria-label="Lọc theo độ chắc chắn"
            value={certaintyFilter}
            onChange={(e) => setCertaintyFilter(e.target.value as 'all' | 'uncertain' | 'inferred' | 'confirmed')}
          >
            <option value="all">Tất cả độ chắc chắn</option>
            <option value="uncertain">Chưa chắc</option>
            <option value="inferred">Suy luận</option>
            <option value="confirmed">Chắc chắn</option>
          </select>
          <button
            type="button"
            className={reviewFilter === 'pending' ? 'primary-button' : 'secondary-button'}
            onClick={() => setReviewFilter('pending')}
          >
            Chờ duyệt ({reviewQueue.filter((f) => f.review_status === 'pending').length})
          </button>
          <button
            type="button"
            className={reviewFilter === 'approved' ? 'primary-button' : 'secondary-button'}
            onClick={() => setReviewFilter('approved')}
          >
            Đã duyệt ({reviewQueue.filter((f) => f.review_status === 'approved').length})
          </button>
          <button
            type="button"
            className={reviewFilter === 'rejected' ? 'primary-button' : 'secondary-button'}
            onClick={() => setReviewFilter('rejected')}
          >
            Đã bỏ ({reviewQueue.filter((f) => f.review_status === 'rejected').length})
          </button>
        </div>
      </div>

      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="success-banner">{notice}</div>}

      {filteredItems.length === 0 ? (
        <p className="panel-desc">
          {reviewFilter === 'pending' ? 'Không có dữ kiện nào đang chờ duyệt khớp bộ lọc.' : 'Chưa có mục nào ở trạng thái này.'}
        </p>
      ) : (
        <ul className="chapter-list">
          {filteredItems.map((fact) => {
            const isFocused = focusedFactId === fact.id
            const isEditing = editingFactId === fact.id
            return (
              <li
                key={fact.id}
                className={isFocused ? 'chapter-row paragraph-highlight' : 'chapter-row'}
                onClick={() => setFocusedFactId(fact.id)}
              >
                <div className="chapter-meta">
                  {isEditing ? (
                    <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginBottom: '0.35rem' }}>
                      <input type="text" value={editSubject} onChange={(e) => setEditSubject(e.target.value)} placeholder="Chủ thể" />
                      <input type="text" value={editRelation} onChange={(e) => setEditRelation(e.target.value)} placeholder="Quan hệ" />
                      <input type="text" value={editObject} onChange={(e) => setEditObject(e.target.value)} placeholder="Đối tượng" />
                      <select value={editCertainty} onChange={(e) => setEditCertainty(e.target.value)}>
                        <option value="confirmed">Chắc chắn</option>
                        <option value="inferred">Suy luận</option>
                        <option value="uncertain">Chưa chắc</option>
                      </select>
                      <select
                        aria-label="Chọn tầng dữ kiện"
                        value={editTang}
                        onChange={(e) => setEditTang(e.target.value)}
                      >
                        <option value="">Chưa gắn tầng</option>
                        <option value="A">Tầng A — Nền</option>
                        <option value="B">Tầng B — Biến động</option>
                        <option value="C">Tầng C — Câu hỏi mở</option>
                        <option value="D">Tầng D — Manh mối gieo</option>
                      </select>
                      <input
                        type="text"
                        value={editClueContent}
                        onChange={(e) => setEditClueContent(e.target.value)}
                        placeholder="Câu hỏi mở / manh mối (nếu có)"
                      />
                      <button type="button" className="primary-button" disabled={localBusy} onClick={() => void saveInlineEdit(fact.id)}>
                        Lưu
                      </button>
                      <button type="button" className="secondary-button" onClick={() => setEditingFactId(null)}>
                        Hủy
                      </button>
                    </div>
                  ) : (
                    <strong>
                      {fact.subject} — {fact.relation}
                      {fact.object ? ` — ${fact.object}` : ''}
                    </strong>
                  )}
                  <span className="chapter-sub">
                    Chương {fact.chapter_number}
                    {fact.paragraph_position !== null ? `, đoạn ${fact.paragraph_position}` : ''} · Mức chắc chắn:{' '}
                    {fact.certainty === 'confirmed' ? 'Chắc chắn' : fact.certainty === 'inferred' ? 'Suy luận' : 'Chưa chắc'}
                    {' · '}Loại:{' '}
                    {fact.evidence_type === 'dialogue'
                      ? 'Nhân vật nói'
                      : fact.evidence_type === 'action'
                        ? 'Hành động cho thấy'
                        : fact.evidence_type === 'ai_inferred'
                          ? 'AI suy luận'
                          : 'Truyện nói thẳng'}
                    {fact.fact_tier === 'detail'
                      ? ' · Chi tiết chương'
                      : fact.fact_tier === 'milestone'
                        ? ' · Mốc'
                        : fact.fact_tier === 'core'
                          ? ' · Cốt lõi'
                          : ' · Chưa rõ mức'}
                    {fact.is_tier_pinned ? ' (Đã ghim)' : ''}
                    {fact.review_note ? ` · Ghi chú: ${fact.review_note}` : ''}
                  </span>
                  {fact.evidence_status === 'needs_review' && (
                    <span className="missing-quote-warning" role="alert">
                      ⚠ Câu gốc không còn trong chương sau khi nhập lại. Cần kiểm tra bằng chứng.
                    </span>
                  )}
                  {fact.quote_text?.trim() ? (
                    <span className="clue-quote">“{fact.quote_text}”</span>
                  ) : (
                    <span className="missing-quote-warning" role="alert">
                      ⚠ Thiếu câu gốc — dữ kiện này chưa có bằng chứng để đối chiếu.
                    </span>
                  )}
                </div>

                <div className="button-group" style={{ flexWrap: 'wrap' }}>
                  {fact.quote_text?.trim() && (
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={busyAction !== null || localBusy}
                      onClick={() => onOpenChapter(fact.chapter_id, fact.paragraph_id)}
                    >
                      Xem câu gốc
                    </button>
                  )}
                  <button
                    type="button"
                    className="secondary-button"
                    disabled={busyAction !== null || localBusy}
                    onClick={() => startInlineEdit(fact)}
                  >
                    Sửa tại chỗ
                  </button>
                  {characters.length > 0 && (
                    <div style={{ display: 'inline-flex', gap: '0.35rem', alignItems: 'center' }}>
                      <select
                        aria-label={`Chọn nhân vật gộp cho ${fact.subject}`}
                        value={mergeTargetByFact[fact.id] ?? ''}
                        onChange={(e) =>
                          setMergeTargetByFact((prev) => ({ ...prev, [fact.id]: e.target.value }))
                        }
                      >
                        <option value="">-- Chọn nhân vật đích --</option>
                        {characters.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.primary_name}
                          </option>
                        ))}
                      </select>
                      <button
                        type="button"
                        className="secondary-button"
                        disabled={busyAction !== null || localBusy || !mergeTargetByFact[fact.id]}
                        onClick={() => requestMergeConfirm(fact)}
                      >
                        Gộp làm biệt danh
                      </button>
                    </div>
                  )}
                  {fact.review_status === 'pending' && (
                    <>
                      <input
                        type="text"
                        className="search-input"
                        placeholder="Ghi chú duyệt..."
                        aria-label="Ghi chú duyệt dữ kiện"
                        value={reviewNotes[fact.id] ?? ''}
                        onChange={(e) => onChangeNote(fact.id, e.target.value)}
                      />
                      <button
                        type="button"
                        className="primary-button"
                        disabled={busyAction === `review-${fact.id}` || localBusy || fact.evidence_status !== 'valid'}
                        onClick={() => onReviewFact(fact.id, 'approved')}
                      >
                        Duyệt
                      </button>
                      <button
                        type="button"
                        className="secondary-button"
                        disabled={busyAction === `review-${fact.id}` || localBusy}
                        onClick={() => onReviewFact(fact.id, 'rejected')}
                      >
                        Bỏ qua
                      </button>
                    </>
                  )}
                  {fact.review_status !== 'pending' && (
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={busyAction === `review-${fact.id}` || localBusy}
                      onClick={() => onReviewFact(fact.id, 'pending')}
                    >
                      Hoàn tác về chờ duyệt
                    </button>
                  )}
                </div>
              </li>
            )
          })}
        </ul>
      )}
      <AppConfirmDialog
        open={pendingMerge !== null}
        title="Xác nhận gộp biệt danh nhân vật"
        message={
          pendingMerge
            ? `Bạn sắp gộp "${pendingMerge.fact.subject}" làm biệt danh của "${pendingMerge.targetName}". Hãy kiểm tra kỹ để tránh gộp nhầm hồ sơ.`
            : ''
        }
        confirmLabel="Xác nhận gộp"
        cancelLabel="Hủy"
        busy={localBusy}
        busyLabel="Đang gộp..."
        onCancel={() => {
          if (!localBusy) setPendingMerge(null)
        }}
        onConfirm={() => void confirmMergeAlias()}
      />
    </section>
  )
}
