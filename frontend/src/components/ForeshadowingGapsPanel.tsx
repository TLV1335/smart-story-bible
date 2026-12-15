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

interface SecretGroup {
  key: string
  primary: FactItem
  chapters: number[]
  characterRows: Array<{ name: string; status: string; note: string }>
}

const PAGE_SIZE = 8

function stripVietnameseAccents(value: string): string {
  return value
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
}

function classifyCharacterKnowledge(note: string | null | undefined): string {
  const clean = (note ?? '').trim().toLowerCase()
  if (!clean || clean.includes('chưa biết') || clean.includes('không biết') || clean.includes('chưa ghi')) {
    return 'Chưa biết'
  }
  if (clean.includes('hiểu sai') || clean.includes('nhầm') || clean.includes('tưởng')) {
    return 'Hiểu sai'
  }
  return 'Biết'
}

export function ForeshadowingGapsPanel({ storyId }: ForeshadowingGapsPanelProps) {
  const [data, setData] = useState<ForeshadowingGapResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [searchQuery, setSearchQuery] = useState('')
  const [chapterFilter, setChapterFilter] = useState('all')
  const [characterFilter, setCharacterFilter] = useState('all')
  const [gapsOnly, setGapsOnly] = useState(true)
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
  }, [searchQuery, chapterFilter, characterFilter, gapsOnly, storyId])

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

  const groupedSecrets = useMemo<SecretGroup[]>(() => {
    if (!data) return []
    const map = new Map<string, SecretGroup>()
    for (const item of data.items) {
      const truthText = (item.world_truth || `${item.subject} ${item.relation} ${item.object}`).trim()
      const key = stripVietnameseAccents(truthText).replace(/\s+/g, ' ')
      const existing = map.get(key)
      const status = classifyCharacterKnowledge(item.character_knowledge_note)
      const charRow = {
        name: item.subject,
        status,
        note: item.character_knowledge_note || 'Chưa ghi',
      }
      if (!existing) {
        map.set(key, {
          key,
          primary: item,
          chapters: [item.start_chapter],
          characterRows: [charRow],
        })
      } else {
        if (!existing.chapters.includes(item.start_chapter)) {
          existing.chapters.push(item.start_chapter)
          existing.chapters.sort((a, b) => a - b)
        }
        if (!existing.characterRows.some((r) => r.name === charRow.name && r.note === charRow.note)) {
          existing.characterRows.push(charRow)
        }
      }
    }
    return Array.from(map.values())
  }, [data])

  const chapters = useMemo(() => {
    const set = new Set<number>()
    for (const g of groupedSecrets) {
      for (const ch of g.chapters) set.add(ch)
    }
    return Array.from(set).sort((a, b) => a - b)
  }, [groupedSecrets])

  const characters = useMemo(() => {
    const set = new Set<string>()
    for (const g of groupedSecrets) {
      for (const r of g.characterRows) {
        if (r.name.trim()) set.add(r.name.trim())
      }
    }
    return Array.from(set).sort((a, b) => a.localeCompare(b, 'vi'))
  }, [groupedSecrets])

  const filteredGroups = useMemo(() => {
    const q = stripVietnameseAccents(searchQuery.trim())
    return groupedSecrets.filter((group) => {
      const item = group.primary
      if (gapsOnly && !item.has_foreshadowing_gap) {
        return false
      }
      if (chapterFilter !== 'all' && !group.chapters.some((ch) => String(ch) === chapterFilter)) {
        return false
      }
      if (characterFilter !== 'all' && !group.characterRows.some((r) => r.name.trim() === characterFilter)) {
        return false
      }
      if (!q) return true
      const haystack = stripVietnameseAccents(
        [
          item.subject,
          item.relation,
          item.object,
          item.world_truth ?? '',
          item.character_knowledge_note ?? '',
          item.reader_seen_note ?? '',
          item.quote_text ?? '',
          ...group.characterRows.map((r) => `${r.name} ${r.note}`),
        ].join(' '),
      )
      return haystack.includes(q)
    })
  }, [groupedSecrets, searchQuery, chapterFilter, characterFilter, gapsOnly])

  const visibleGroups = useMemo(() => filteredGroups.slice(0, visibleCount), [filteredGroups, visibleCount])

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
          <h2>Ba lớp biết &amp; Bí mật phục bút ({filteredGroups.length})</h2>
          <p className="panel-desc">
            Gộp trùng theo từng bí mật, đối chiếu Độc giả / từng Nhân vật / Sự thật kèm mốc chương và câu gốc.
          </p>
        </div>
        <button type="button" className="secondary-btn" onClick={() => void reload()} disabled={loading}>
          {loading ? 'Đang tải...' : 'Làm mới'}
        </button>
      </div>

      {loading && <p>Đang kiểm tra khoảng lệch ba lớp biết...</p>}
      {error && <div className="error-banner">{error}</div>}

      {data && groupedSecrets.length > 0 && (
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'minmax(180px, 1.6fr) minmax(130px, 0.8fr) minmax(150px, 1fr) auto',
            gap: '0.5rem',
            alignItems: 'center',
            marginBottom: '0.85rem',
          }}
        >
          <input
            type="search"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            placeholder="Tìm không dấu (vd: gia re, bi mat)..."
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
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.9rem', whiteSpace: 'nowrap' }}>
            <input type="checkbox" checked={gapsOnly} onChange={(e) => setGapsOnly(e.target.checked)} />
            Chỉ khoảng lệch
          </label>
        </div>
      )}

      {data && data.total_gaps === 0 ? (
        <p className="muted-text">Chưa có phục bút nào bị lệch giữa sự thật thế giới, nhân vật biết và độc giả thấy.</p>
      ) : data && filteredGroups.length === 0 ? (
        <p className="muted-text">Không có bí mật nào khớp với bộ lọc hiện tại.</p>
      ) : (
        data && (
          <>
            <ul className="clue-list">
              {visibleGroups.map((group) => {
                const item = group.primary
                return (
                  <li key={group.key} className="clue-item">
                    <div style={{ display: 'flex', justifyContent: 'space-between', gap: '0.5rem', flexWrap: 'wrap' }}>
                      <strong>
                        {item.world_truth || `${item.subject} — ${item.relation} ${item.object}`} (Chương{' '}
                        {group.chapters.join(', ')})
                      </strong>
                      <button type="button" className="secondary-btn" onClick={() => startEdit(item)}>
                        Cập nhật 3 lớp biết
                      </button>
                    </div>
                    <table style={{ width: '100%', borderCollapse: 'collapse', marginTop: '0.45rem', fontSize: '0.9rem' }}>
                      <tbody>
                        <tr>
                          <td style={{ width: '130px', padding: '0.2rem 0.4rem 0.2rem 0', fontWeight: 600 }}>Sự thật</td>
                          <td style={{ padding: '0.2rem 0' }}>{item.world_truth || '—'}</td>
                        </tr>
                        <tr>
                          <td style={{ padding: '0.2rem 0.4rem 0.2rem 0', fontWeight: 600 }}>Độc giả</td>
                          <td style={{ padding: '0.2rem 0' }}>
                            <span className="badge-tag">
                              {item.reader_seen_chapter ? `Biết từ Chương ${item.reader_seen_chapter}` : 'Chưa biết'}
                            </span>{' '}
                            {item.reader_seen_note || 'Chưa lộ'}
                          </td>
                        </tr>
                        {group.characterRows.map((cr, idx) => (
                          <tr key={`${group.key}-char-${idx}`}>
                            <td style={{ padding: '0.2rem 0.4rem 0.2rem 0', fontWeight: 600 }}>{cr.name}</td>
                            <td style={{ padding: '0.2rem 0' }}>
                              <span className="badge-tag">{cr.status}</span> {cr.note}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                    {item.quote_text && (
                      <p className="clue-quote" style={{ margin: '0.35rem 0 0' }}>
                        “{item.quote_text}”
                      </p>
                    )}
                  </li>
                )
              })}
            </ul>

            {filteredGroups.length > PAGE_SIZE && (
              <div style={{ display: 'flex', gap: '0.5rem', alignItems: 'center', marginTop: '0.75rem' }}>
                {visibleCount < filteredGroups.length && (
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => setVisibleCount((c) => c + PAGE_SIZE)}
                  >
                    Xem thêm ({filteredGroups.length - visibleCount} mục)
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
                placeholder="2. Nhân vật biết gì (vd: Chưa biết / Hiểu sai / Biết từ chương 3)"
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
