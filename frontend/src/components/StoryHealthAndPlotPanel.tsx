import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  addThreadEntry,
  createQuickNote,
  createStoryThread,
  deleteQuickNote,
  fetchChapterSummaryCard,
  fetchPlotGrid,
  fetchQuickNotes,
  fetchStoryHealthDashboard,
  fetchThreadReports,
  formatChapterTitle,
  updateClueDueChapter,
  type ChapterSummaryCardResponse,
  type PlotGridResponse,
  type QuickNoteItem,
  type StoryHealthDashboardResponse,
  type ThreadBriefReportItem,
} from '../api/stories'

interface StoryHealthAndPlotPanelProps {
  storyId: string
  activeChapterId: string | null
  onOpenChapter: (chapterId: string) => void
}

export function StoryHealthAndPlotPanel({
  storyId,
  activeChapterId,
  onOpenChapter,
}: StoryHealthAndPlotPanelProps) {
  const [health, setHealth] = useState<StoryHealthDashboardResponse | null>(null)
  const [grid, setGrid] = useState<PlotGridResponse | null>(null)
  const [threadReports, setThreadReports] = useState<ThreadBriefReportItem[]>([])
  const [notes, setNotes] = useState<QuickNoteItem[]>([])
  const [summaryCard, setSummaryCard] = useState<ChapterSummaryCardResponse | null>(null)
  const [newThreadName, setNewThreadName] = useState('')
  const [entryThreadId, setEntryThreadId] = useState('')
  const [entryChapter, setEntryChapter] = useState('1')
  const [entrySummary, setEntrySummary] = useState('')
  const [noteInput, setNoteInput] = useState('')
  const [postponeByClue, setPostponeByClue] = useState<Record<string, { due: string; reason: string }>>({})
  const [error, setError] = useState<string | null>(null)

  const reloadAll = useCallback(async () => {
    if (!storyId) return
    setError(null)
    try {
      const [h, g, n, rep] = await Promise.all([
        fetchStoryHealthDashboard(storyId),
        fetchPlotGrid(storyId),
        fetchQuickNotes(storyId),
        fetchThreadReports(storyId).catch(() => ({ story_id: storyId, reports: [] })),
      ])
      setHealth(h)
      setGrid(g)
      setNotes(n)
      setThreadReports(rep.reports)
      if (!entryThreadId && g.threads.length > 0) {
        setEntryThreadId(g.threads[0].id)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được bảng sức khỏe truyện.')
    }
  }, [storyId, entryThreadId])

  useEffect(() => {
    void reloadAll()
  }, [reloadAll])

  useEffect(() => {
    if (!storyId || !activeChapterId) {
      setSummaryCard(null)
      return
    }
    void fetchChapterSummaryCard(storyId, activeChapterId)
      .then((c) => setSummaryCard(c))
      .catch(() => setSummaryCard(null))
  }, [storyId, activeChapterId])

  async function handleCreateThread(e: FormEvent) {
    e.preventDefault()
    if (!newThreadName.trim()) return
    try {
      const created = await createStoryThread(storyId, newThreadName.trim(), '#1d4ed8')
      setNewThreadName('')
      setEntryThreadId(created.id)
      await reloadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tạo được tuyến truyện.')
    }
  }

  async function handleAddThreadEntry(e: FormEvent) {
    e.preventDefault()
    const targetThread = entryThreadId || grid?.threads[0]?.id
    if (!targetThread || !entrySummary.trim()) return
    try {
      await addThreadEntry(storyId, targetThread, Math.max(1, Number(entryChapter) || 1), entrySummary.trim())
      setEntrySummary('')
      await reloadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thêm được mốc tuyến truyện.')
    }
  }

  async function handlePostponeClue(clueId: string) {
    const form = postponeByClue[clueId]
    if (!form) return
    const nextDue = form.due.trim() ? Math.max(1, Number(form.due)) : null
    try {
      await updateClueDueChapter(storyId, clueId, nextDue, form.reason)
      await reloadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không cập nhật được hạn manh mối.')
    }
  }

  async function handleAddNote(e: FormEvent) {
    e.preventDefault()
    if (!noteInput.trim()) return
    try {
      await createQuickNote(storyId, noteInput.trim(), activeChapterId)
      setNoteInput('')
      await reloadAll()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không lưu được ghi chú nhanh.')
    }
  }

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {error && <div className="error-banner">{error}</div>}

      {/* #80 + #76: Bảng sức khỏe truyện & Manh mối quá hạn */}
      {health && (
        <section className="panel-card" aria-label="Bảng sức khỏe truyện">
          <h2>Bảng sức khỏe truyện (đến Chương {health.latest_chapter})</h2>
          <div className="stats-grid" style={{ marginBottom: '0.85rem' }}>
            <article className="stat-card">
              <span className="stat-label">Manh mối quá hạn</span>
              <strong className="stat-value">{health.overdue_clues.length}</strong>
            </article>
            <article className="stat-card">
              <span className="stat-label">Nhân vật vắng mặt lâu</span>
              <strong className="stat-value">{health.absent_main_characters.length}</strong>
            </article>
            <article className="stat-card">
              <span className="stat-label">Tuyến truyện nguội</span>
              <strong className="stat-value">{health.cold_threads.length}</strong>
            </article>
            <article className="stat-card">
              <span className="stat-label">Chờ duyệt / Mâu thuẫn</span>
              <strong className="stat-value">
                {health.pending_review_count} / {health.open_contradictions_count}
              </strong>
            </article>
          </div>

          {health.overdue_clues.length > 0 && (
            <div style={{ marginBottom: '0.75rem' }}>
              <h3 style={{ margin: '0 0 0.4rem', fontSize: '0.98rem' }}>Manh mối tới/quá hạn xử lý</h3>
              <ul className="clue-list">
                {health.overdue_clues.map((c) => {
                  const pForm = postponeByClue[c.id] ?? {
                    due: String((c.due_chapter ?? health.latest_chapter) + 5),
                    reason: c.postpone_reason ?? '',
                  }
                  return (
                    <li key={c.id} className="clue-item">
                      <strong>{c.content}</strong> (hạn Ch. {c.due_chapter})
                      <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.4rem', marginTop: '0.4rem' }}>
                        <input
                          type="number"
                          min={1}
                          style={{ width: 90 }}
                          value={pForm.due}
                          onChange={(e) =>
                            setPostponeByClue((prev) => ({
                              ...prev,
                              [c.id]: { ...pForm, due: e.target.value },
                            }))
                          }
                          aria-label="Hạn chương mới"
                        />
                        <input
                          type="text"
                          className="search-input"
                          placeholder="Lý do dời hạn..."
                          value={pForm.reason}
                          onChange={(e) =>
                            setPostponeByClue((prev) => ({
                              ...prev,
                              [c.id]: { ...pForm, reason: e.target.value },
                            }))
                          }
                        />
                        <button type="button" className="secondary-btn" onClick={() => void handlePostponeClue(c.id)}>
                          Dời hạn
                        </button>
                      </div>
                    </li>
                  )
                })}
              </ul>
            </div>
          )}

          {health.absent_main_characters.length > 0 && (
            <p className="muted-text" style={{ margin: '0.3rem 0' }}>
              <strong>Nhân vật chính lâu chưa xuất hiện:</strong>{' '}
              {health.absent_main_characters
                .map((ch) => `${ch.primary_name} (vắng ${ch.gap_chapters} chương)`)
                .join(', ')}
            </p>
          )}
        </section>
      )}

      {/* #75: Lưới tuyến truyện theo chương */}
      {grid && (
        <section className="panel-card" aria-label="Lưới tuyến truyện theo chương">
          <h2>Lưới tuyến truyện theo chương</h2>
          <form onSubmit={handleCreateThread} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.65rem' }}>
            <input
              type="text"
              className="search-input"
              placeholder="Tên tuyến truyện mới..."
              value={newThreadName}
              onChange={(e) => setNewThreadName(e.target.value)}
            />
            <button type="submit" className="secondary-btn">
              + Thêm tuyến
            </button>
          </form>

          {grid.threads.length > 0 && (
            <form onSubmit={handleAddThreadEntry} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.85rem' }}>
              <select value={entryThreadId || grid.threads[0].id} onChange={(e) => setEntryThreadId(e.target.value)}>
                {grid.threads.map((t) => (
                  <option key={t.id} value={t.id}>
                    {t.name}
                  </option>
                ))}
              </select>
              <input
                type="number"
                min={1}
                style={{ width: 85 }}
                value={entryChapter}
                onChange={(e) => setEntryChapter(e.target.value)}
                aria-label="Số chương của mốc tuyến"
              />
              <input
                type="text"
                className="search-input"
                placeholder="Diễn biến ngắn tại chương này..."
                value={entrySummary}
                onChange={(e) => setEntrySummary(e.target.value)}
              />
              <button type="submit" className="primary-button">
                Gắn vào lưới
              </button>
            </form>
          )}

          {grid.threads.length === 0 ? (
            <p className="muted-text">Chưa có tuyến truyện nào. Thêm tuyến đầu tiên để theo dõi các ô trống/tuyến nguội.</p>
          ) : (
            <div style={{ overflowX: 'auto' }}>
              <table style={{ width: '100%', borderCollapse: 'collapse', fontSize: '0.88rem' }}>
                <thead>
                  <tr>
                    <th style={{ textAlign: 'left', padding: '0.45rem', borderBottom: '1px solid #cbd5e1' }}>Tuyến</th>
                    {grid.chapters.slice(0, 12).map((c) => (
                      <th key={c.id} style={{ padding: '0.45rem', borderBottom: '1px solid #cbd5e1' }}>
                        Ch. {c.number}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {grid.threads.map((t) => (
                    <tr key={t.id}>
                      <td style={{ padding: '0.45rem', borderBottom: '1px solid #e2e8f0', fontWeight: 600 }}>
                        {t.name}{' '}
                        {t.is_cold && <span className="badge-tag">Nguội ({t.cold_gap} ch.)</span>}
                      </td>
                      {grid.chapters.slice(0, 12).map((c) => {
                        const hit = t.entries.find((e) => e.chapter_number === c.number)
                        return (
                          <td
                            key={c.id}
                            style={{ padding: '0.4rem', borderBottom: '1px solid #e2e8f0', textAlign: 'center' }}
                          >
                            {hit ? (
                              <button
                                type="button"
                                className="secondary-btn"
                                title={hit.summary}
                                onClick={() => onOpenChapter(c.id)}
                              >
                                ✓
                              </button>
                            ) : (
                              <span className="muted-text">—</span>
                            )}
                          </td>
                        )
                      })}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}

      {/* #82: Thẻ tóm tắt chương & Ghi chú nhanh */}
      <section className="panel-card" aria-label="Thẻ tóm tắt chương và ghi chú nhanh">
        <h2>Thẻ tóm tắt chương &amp; Ghi chú nhanh</h2>
        {summaryCard && (
          <div className="unknown-zone" style={{ marginBottom: '0.75rem' }}>
            <strong>
              Tóm tắt {formatChapterTitle(summaryCard.chapter_number, summaryCard.title)}
            </strong>
            {summaryCard.summary_lines.length === 0 ? (
              <p className="muted-text" style={{ margin: '0.3rem 0 0' }}>
                Chưa có dữ kiện đã duyệt trong chương này.
              </p>
            ) : (
              <ul style={{ margin: '0.35rem 0 0', paddingLeft: '1.2rem' }}>
                {summaryCard.summary_lines.map((line, i) => (
                  <li key={i}>{line}</li>
                ))}
              </ul>
            )}
          </div>
        )}

        <form onSubmit={handleAddNote} style={{ display: 'flex', gap: '0.5rem', flexWrap: 'wrap', marginBottom: '0.65rem' }}>
          <input
            type="text"
            className="search-input"
            placeholder="Dán ghi chú nhanh (tự gắn chương đang mở nếu có)..."
            value={noteInput}
            onChange={(e) => setNoteInput(e.target.value)}
          />
          <button type="submit" className="primary-button">
            Lưu ghi chú
          </button>
        </form>

        {notes.length > 0 && (
          <ul className="clue-list">
            {notes.map((n) => (
              <li
                key={n.id}
                className="clue-item"
                style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}
              >
                <span>
                  {n.chapter_number ? <span className="badge-tag">Ch. {n.chapter_number}</span> : null}{' '}
                  {n.content}
                </span>
                <button
                  type="button"
                  className="secondary-btn"
                  onClick={() => void deleteQuickNote(storyId, n.id).then(() => reloadAll())}
                >
                  Xóa
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      {threadReports.length > 0 && (
        <section className="panel-card">
          <h3>Báo cáo tuyến truyện · hồi · phe · địa điểm</h3>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(230px, 1fr))', gap: '0.75rem' }}>
            {threadReports.map((rep) => (
              <article key={`${rep.scope_kind}-${rep.scope_id}`} className="clue-item" style={{ margin: 0 }}>
                <strong>{rep.title}</strong>
                <p className="muted-text" style={{ margin: '0.25rem 0' }}>{rep.current_state}</p>
                {rep.recent_changes.length > 0 && (
                  <ul style={{ margin: '0.25rem 0 0', paddingLeft: '1rem', fontSize: '0.86rem' }}>
                    {rep.recent_changes.map((rc, i) => (
                      <li key={`rc-${i}`}>{rc}</li>
                    ))}
                  </ul>
                )}
                {rep.hanging_clues.length > 0 && (
                  <p className="muted-text" style={{ margin: '0.25rem 0 0', fontSize: '0.84rem' }}>
                    Đang treo: {rep.hanging_clues.join('; ')}
                  </p>
                )}
              </article>
            ))}
          </div>
        </section>
      )}
    </div>
  )
}
