import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react'
import {
  fetchForeshadowingGaps,
  updateFactKnowledgeLayers,
  type FactItem,
  type ForeshadowingGapResponse,
} from '../api/stories'

interface ForeshadowingGapsPanelProps {
  storyId: string
}

const PAGE_SIZE = 8

export function ForeshadowingGapsPanel({ storyId }: ForeshadowingGapsPanelProps) {
  const [data, setData] = useState<ForeshadowingGapResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [searchQuery, setSearchQuery] = useState('')
  const [chapterFilter, setChapterFilter] = useState('all')
  const [characterFilter, setCharacterFilter] = useState('all')
  const [visibleCount, setVisibleCount] = useState(PAGE_SIZE)

  const [editingFact, setEditingFact] = useState<FactItem | null>(null)
  const [worldTruth, setWorldTruth] = useState('')
  const [charKnows, setCharKnows] = useState('')
  const [readerSees, setReaderSees] = useState('')
  const [readerChapter, setReaderChapter] = useState('')
  const [saving, setSaving] = useState(false)

  const reload = useCallback(async () => {
    if (!storyId) return
    setLoading(true)
    setError(null)
    try {
      const res = await fetchForeshadowingGaps(storyId)
      setData(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được danh sách ba lớp biết.')
    } finally {
      setLoading(false)
    }
  }, [storyId])

  useEffect(() => {
    void reload()
  }, [reload])

  useEffect(() => {
    setVisibleCount(PAGE_SIZE)
  }, [searchQuery, chapterFilter, characterFilter, storyId])

  useEffect(() => {
    if (!editingFact) return
    const handleKeyDown = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') {
        setEditingFact(null)
      }
    }
    window.addEventListener('keydown', handleKeyDown)
    return () => window.removeEventListener('keydown', handleKeyDown)
  }, [editingFact])

  const chapters = useMemo(() => {
    if (!data) return []
    const set = new Set<number>()
    for (const item of data.items) {
      set.add(item.start_chapter)
    }
    return Array.from(set).sort((a, b) => a - b)
  }, [data])

  const characters = useMemo(() => {
    if (!data) return []
    const set = new Set<string>()
    for (const item of data.items) {
      if (item.subject.trim()) set.add(item.subject.trim())
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'vi'))
  }, [data])

  const filteredItems = useMemo(() => {
    if (!data) return []
    const q = searchQuery.trim().toLowerCase()
    return data.items.filter((item) => {
      if (chapterFilter !== 'all' && String(item.start_chapter) !== chapterFilter) {
        return false
      }
      if (characterFilter !== 'all' && item.subject.trim() !== characterFilter) {
        return false
      }
      if (!q) return true
      const haystack = [
        item.subject,
        item.relation,
        item.object,
        item.world_truth ?? '',
        item.character_knowledge_note ?? '',
        item.reader_seen_note ?? '',
      ]
        .join(' ')
        .toLowerCase()
      return haystack.includes(q)
    })
  }, [data, searchQuery, chapterFilter, characterFilter])

  const visibleItems = useMemo(() => filteredItems.slice(0, visibleCount), [filteredItems, visibleCount])

  function startEdit(item: FactItem) {
    setEditingFact(item)
    setWorldTruth(item.world_truth || `${item.subject} ${item.relation} ${item.object}`.trim())
    setCharKnows(item.character_knowledge_note || '')
    setReaderSees(item.reader_seen_note || '')
    setReaderChapter(item.reader_seen_chapter ? String(item.reader_seen_chapter) : '')
  }

  async function handleSaveLayers(e: FormEvent) {
    e.preventDefault()
    if (!editingFact) return
    setSaving(true)
    setError(null)
    try {
      const parsedChap = readerChapter.trim() ? Math.max(1, Math.trunc(Number(readerChapter))) : null
      await updateFactKnowledgeLayers(storyId, editingFact.id, {
        world_truth: worldTruth,
        character_knowledge_note: charKnows,
        reader_seen_note: readerSees,
        reader_seen_chapter: Number.isFinite(parsedChap) ? parsedChap : null,
      })
      setEditingFact(null)
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không lưu được ba lớp biết.')
    } finally {
      setSaving(false)
    }
  }

  return (
    <section className="panel-card" aria-label="Ba lớp biết và phục bút đang treo">
      <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
        <div>
          <h2>Ba lớp biết &amp; Phục bút đang treo</h2>
          <p className="panel-desc">
            So sánh sự thật trong thế giới, điều nhân vật biết và điều độc giả đã được thấy (kèm mốc chương). Khoảng lệch giữa các lớp là phục bút đang treo.
          </p>
        </div>
        <button type="button" className="secondary-btn" onClick={() => void reload()} disabled={loading}>
          {loading ? 'Đang tải...' : 'Làm mới'}
        </button>
      </div>

      {loading && <p>Đang kiểm tra khoảng lệch ba lớp biết...</p>}
      {error && <div className="error-banner">{error}</div>}

      {data && data.items.length > 0 && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(180px, 1.6fr) minmax(130px, 0.8fr) minmax(150px, 1fr)',
            gap: '0.5rem',
            marginBottom: '0.85rem',
          }}
        >
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm theo nhân vật, sự kiện, ghi chú..."
            aria-label="Tìm kiếm trong ba lớp biết"
          />
          <select value={chapterFilter} onChange={(e) => setChapterFilter(e.target.value)} aria-label="Lọc theo chương">
            <option value="all">Tất cả chương</option>
            {chapters.map((ch) => (
              <option key={ch} value={String(ch)}>
                Chương {ch}
              </option>
            ))}
          </select>
          <select value={characterFilter} onChange={(e) => setCharacterFilter(e.target.value)} aria-label="Lọc theo nhân vật">
            <option value="all">Tất cả nhân vật</option>
            {characters.map((ch) => (
              <option key={ch} value={ch}>
                {ch}
              </option>
            ))}
          </select>
        </div>
      )}

      {data && data.total_gaps === 0 ? (
        <p className="muted-text">Chưa có phục bút nào bị lệch giữa sự thật thế giới, nhân vật biết và độc giả thấy.</p>
      ) : data && filteredItems.length === 0 ? (
        <p className="muted-text">Không có dữ kiện nào khớp với bộ lọc hiện tại.</p>
      ) : (
        data && (
          <>
            <ul className="clue-list">
              {visibleItems.map((item) => (
                <li key={item.id} className="clue-item">
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
                    <strong>
                      {item.subject} — {item.relation} {item.object} (Chương {item.start_chapter})
                    </strong>
                    <button type="button" className="secondary-btn" onClick={() => startEdit(item)}>
                      Cập nhật 3 lớp biết
                    </button>
                  </div>
                  <div style={{ display: 'flex', flexDirection: 'column', gap: '0.25rem', marginTop: '0.4rem', fontSize: '0.92rem' }}>
                    <div>
                      <span className="badge-tag">Sự thật thế giới</span> {item.world_truth || '—'}
                    </div>
                    <div>
                      <span className="badge-tag">Nhân vật biết</span> {item.character_knowledge_note || 'Chưa ghi'}
                    </div>
                    <div>
                      <span className="badge-tag">Độc giả thấy</span>{' '}
                      {item.reader_seen_note || 'Chưa lộ'}{' '}
                      <span className="muted-text">
                        ({item.reader_seen_chapter ? `tại Chương ${item.reader_seen_chapter}` : 'chưa rõ mốc'})
                      </span>
                    </div>
                  </div>
                </li>
              ))}
            </ul>

            {filteredItems.length > PAGE_SIZE && (
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginTop: '0.75rem' }}>
                {visibleCount < filteredItems.length && (
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => setVisibleCount((c) => c + PAGE_SIZE)}
                  >
                    Xem thêm ({filteredItems.length - visibleCount} mục)
                  </button>
                )}
                {visibleCount > PAGE_SIZE && (
                  <button type="button" className="secondary-btn" onClick={() => setVisibleCount(PAGE_SIZE)}>
                    Thu gọn
                  </button>
                )}
              </div>
            )}
          </>
        )
      )}

      {editingFact && (
        <div
          role="dialog"
          aria-modal="true"
          aria-labelledby="three-layers-modal-title"
          onClick={() => setEditingFact(null)}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(15, 23, 42, 0.58)',
            zIndex: 140,
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'center',
            padding: '16px',
          }}
        >
          <div
            className="panel-card"
            onClick={(e) => e.stopPropagation()}
            style={{
              width: '100%',
              maxWidth: '540px',
              maxHeight: '90vh',
              overflowY: 'auto',
              margin: 0,
              boxShadow: '0 20px 50px rgba(15, 23, 42, 0.35)',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '0.5rem' }}>
              <h3 id="three-layers-modal-title" style={{ margin: 0 }}>
                Cập nhật 3 lớp biết
              </h3>
              <button type="button" className="secondary-btn" onClick={() => setEditingFact(null)}>
                Đóng
              </button>
            </div>
            <p style={{ margin: '0 0 0.75rem' }}>
              <strong>
                {editingFact.subject} {editingFact.relation} {editingFact.object}
              </strong>
            </p>
            <form onSubmit={(e) => void handleSaveLayers(e)} style={{ display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
              <input
                type="text"
                placeholder="1. Sự thật trong thế giới"
                value={worldTruth}
                onChange={(e) => setWorldTruth(e.target.value)}
              />
              <input
                type="text"
                placeholder="2. Nhân vật biết gì"
                value={charKnows}
                onChange={(e) => setCharKnows(e.target.value)}
              />
              <input
                type="text"
                placeholder="3. Độc giả đã được thấy gì"
                value={readerSees}
                onChange={(e) => setReaderSees(e.target.value)}
              />
              <input
                type="number"
                min={1}
                placeholder="Mốc chương độc giả được thấy (để trống nếu chưa lộ)"
                value={readerChapter}
                onChange={(e) => setReaderChapter(e.target.value)}
              />
              <div style={{ display: 'flex', gap: '0.5rem', marginTop: '0.25rem' }}>
                <button type="submit" className="primary-button" disabled={saving}>
                  {saving ? 'Đang lưu...' : 'Lưu 3 lớp biết'}
                </button>
                <button type="button" className="secondary-btn" onClick={() => setEditingFact(null)}>
                  Hủy
                </button>
              </div>
            </form>
          </div>
        </div>
      )}
    </section>
  )
}
