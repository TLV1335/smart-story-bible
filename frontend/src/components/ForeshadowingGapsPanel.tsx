import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  fetchForeshadowingGaps,
  updateFactKnowledgeLayers,
  type FactItem,
  type ForeshadowingGapResponse,
} from '../api/stories'

interface ForeshadowingGapsPanelProps {
  storyId: string
}

export function ForeshadowingGapsPanel({ storyId }: ForeshadowingGapsPanelProps) {
  const [data, setData] = useState<ForeshadowingGapResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)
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
      <h2>Ba lớp biết &amp; Phục bút đang treo</h2>
      <p className="panel-desc">
        So sánh sự thật trong thế giới, điều nhân vật biết và điều độc giả đã được thấy (kèm mốc chương). Khoảng lệch giữa các lớp là phục bút đang treo.
      </p>

      {loading && <p>Đang kiểm tra khoảng lệch ba lớp biết...</p>}
      {error && <div className="error-banner">{error}</div>}

      {data && data.total_gaps === 0 ? (
        <p className="muted-text">Chưa có phục bút nào bị lệch giữa sự thật thế giới, nhân vật biết và độc giả thấy.</p>
      ) : (
        data && (
          <ul className="clue-list">
            {data.items.map((item) => (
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
        )
      )}

      {editingFact && (
        <form onSubmit={handleSaveLayers} style={{ marginTop: '0.85rem', display: 'flex', flexDirection: 'column', gap: '0.55rem' }}>
          <strong>Chỉnh 3 lớp biết cho: {editingFact.subject} {editingFact.relation} {editingFact.object}</strong>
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
          <div style={{ display: 'flex', gap: '0.5rem' }}>
            <button type="submit" className="primary-button" disabled={saving}>
              {saving ? 'Đang lưu...' : 'Lưu 3 lớp biết'}
            </button>
            <button type="button" className="secondary-btn" onClick={() => setEditingFact(null)}>
              Hủy
            </button>
          </div>
        </form>
      )}
    </section>
  )
}
