import { useCallback, useEffect, useState, type FormEvent } from 'react'
import {
  addStoryTimelineEvent,
  fetchCharacterCandidates,
  fetchStoryTimelineEvents,
  resolveCharacterCandidate,
  scanCharacterCandidates,
  seedFlawedBenchmark,
  type CharacterCandidateItem,
  type CharacterSummary,
  type RuleBenchmarkResponse,
  type StoryTimelineCheckResponse,
} from '../api/stories'

interface ConsistencyAndCandidatesPanelProps {
  storyId: string
  characters: CharacterSummary[]
  onReloadStory: () => Promise<void>
}

export function ConsistencyAndCandidatesPanel({
  storyId,
  characters,
  onReloadStory,
}: ConsistencyAndCandidatesPanelProps) {
  const [candidates, setCandidates] = useState<CharacterCandidateItem[]>([])
  const [timelineCheck, setTimelineCheck] = useState<StoryTimelineCheckResponse | null>(null)
  const [benchmark, setBenchmark] = useState<RuleBenchmarkResponse | null>(null)
  const [mergeTarget, setMergeTarget] = useState<Record<string, string>>({})
  const [evChap, setEvChap] = useState('1')
  const [evDay, setEvDay] = useState('1')
  const [evLabel, setEvLabel] = useState('')
  const [evChar, setEvChar] = useState('')
  const [evLoc, setEvLoc] = useState('')
  const [evBirthDay, setEvBirthDay] = useState('')
  const [evFlashback, setEvFlashback] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [notice, setNotice] = useState<string | null>(null)

  const reload = useCallback(async () => {
    if (!storyId) return
    setError(null)
    try {
      const [cands, tl] = await Promise.all([
        fetchCharacterCandidates(storyId),
        fetchStoryTimelineEvents(storyId),
      ])
      setCandidates(cands)
      setTimelineCheck(tl)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không tải được dữ liệu kiểm tra.')
    }
  }, [storyId])

  useEffect(() => {
    void reload()
  }, [reload])

  async function handleScanCandidates() {
    setError(null)
    try {
      const res = await scanCharacterCandidates(storyId)
      setCandidates(res)
      setNotice(`Đã quét xong: ${res.filter((c) => c.status === 'pending').length} ứng viên chờ xác nhận.`)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không quét được ứng viên nhân vật.')
    }
  }

  async function handleResolve(cand: CharacterCandidateItem, decision: 'confirm' | 'merge' | 'ignore') {
    setError(null)
    try {
      const targetId = mergeTarget[cand.id] ?? characters[0]?.id
      await resolveCharacterCandidate(storyId, cand.id, decision, decision === 'merge' ? targetId : undefined)
      await reload()
      await onReloadStory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không xử lý được ứng viên.')
    }
  }

  async function handleAddTimelineEvent(e: FormEvent) {
    e.preventDefault()
    if (!evChar.trim()) return
    setError(null)
    try {
      await addStoryTimelineEvent(storyId, {
        chapter_number: Math.max(1, Number(evChap) || 1),
        story_day: Number(evDay) || 1,
        time_label: evLabel.trim(),
        character_name: evChar.trim(),
        location_name: evLoc.trim(),
        is_flashback: evFlashback,
        birth_day: evBirthDay.trim() ? Number(evBirthDay) : null,
        quote_text: '',
      })
      setEvLabel('')
      setEvLoc('')
      await reload()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không thêm được mốc thời gian.')
    }
  }

  async function handleRunBenchmark() {
    setError(null)
    try {
      const res = await seedFlawedBenchmark()
      setBenchmark(res)
      await onReloadStory()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Không chạy được truyện mẫu kiểm thử.')
    }
  }

  const pendingCands = candidates.filter((c) => c.status === 'pending')

  return (
    <div style={{ display: 'flex', flexDirection: 'column', gap: '1rem' }}>
      {error && <div className="error-banner">{error}</div>}
      {notice && <div className="success-banner">{notice}</div>}

      {/* #79: Nhân vật ứng viên chờ xác nhận */}
      <section className="panel-card" aria-label="Nhân vật ứng viên chờ xác nhận">
        <div className="reader-header">
          <div>
            <h2>Nhân vật ứng viên chờ xác nhận ({pendingCands.length})</h2>
            <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
              Tên mới chỉ đưa vào đồ thị và bản đồ sau khi tác giả bấm Xác nhận hoặc Gộp.
            </p>
          </div>
          <button type="button" className="secondary-btn" onClick={() => void handleScanCandidates()}>
            Quét tên mới từ chương
          </button>
        </div>

        {pendingCands.length === 0 ? (
          <p className="muted-text">Không có nhân vật ứng viên nào đang chờ xác nhận.</p>
        ) : (
          <ul className="clue-list">
            {pendingCands.map((cand) => (
              <li key={cand.id} className="clue-item">
                <strong>{cand.candidate_name}</strong> (Chương {cand.chapter_number})
                {cand.quote_text && <div className="clue-quote">“{cand.quote_text}”</div>}
                <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', marginTop: '0.45rem' }}>
                  <button type="button" className="primary-button" onClick={() => void handleResolve(cand, 'confirm')}>
                    Xác nhận nhân vật mới
                  </button>
                  {characters.length > 0 && (
                    <>
                      <select
                        value={mergeTarget[cand.id] ?? characters[0].id}
                        onChange={(e) => setMergeTarget((prev) => ({ ...prev, [cand.id]: e.target.value }))}
                      >
                        {characters.map((c) => (
                          <option key={c.id} value={c.id}>
                            {c.primary_name}
                          </option>
                        ))}
                      </select>
                      <button type="button" className="secondary-btn" onClick={() => void handleResolve(cand, 'merge')}>
                        Gộp vào nhân vật cũ
                      </button>
                    </>
                  )}
                  <button type="button" className="secondary-btn" onClick={() => void handleResolve(cand, 'ignore')}>
                    Bỏ qua
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </section>

      {/* #81: Ngày trong truyện và cảnh báo thời gian */}
      <section className="panel-card" aria-label="Ngày trong truyện và cảnh báo thời gian">
        <h2>Ngày trong truyện &amp; Cảnh báo thời gian</h2>
        <form onSubmit={handleAddTimelineEvent} style={{ display: 'flex', flexWrap: 'wrap', gap: '0.45rem', marginBottom: '0.75rem' }}>
          <input type="number" min={1} style={{ width: 80 }} value={evChap} onChange={(e) => setEvChap(e.target.value)} placeholder="Chương" />
          <input type="number" style={{ width: 95 }} value={evDay} onChange={(e) => setEvDay(e.target.value)} placeholder="Ngày thứ" />
          <input type="text" className="search-input" value={evChar} onChange={(e) => setEvChar(e.target.value)} placeholder="Tên nhân vật" />
          <input type="text" className="search-input" value={evLoc} onChange={(e) => setEvLoc(e.target.value)} placeholder="Địa điểm" />
          <input type="text" className="search-input" value={evLabel} onChange={(e) => setEvLabel(e.target.value)} placeholder="Nhãn ngày giờ (vd: Năm 20 - Sáng)" />
          <input type="number" style={{ width: 105 }} value={evBirthDay} onChange={(e) => setEvBirthDay(e.target.value)} placeholder="Ngày sinh (tùy chọn)" />
          <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.9rem' }}>
            <input type="checkbox" checked={evFlashback} onChange={(e) => setEvFlashback(e.target.checked)} />
            <span>Hồi tưởng</span>
          </label>
          <button type="submit" className="primary-button">
            Thêm mốc thời gian
          </button>
        </form>

        {timelineCheck && timelineCheck.time_alerts.length > 0 && (
          <div className="error-banner" style={{ marginBottom: '0.75rem' }}>
            <strong>Cảnh báo thời gian / di chuyển:</strong>
            <ul style={{ margin: '0.35rem 0 0', paddingLeft: '1.2rem' }}>
              {timelineCheck.time_alerts.map((a, idx) => (
                <li key={idx}>{a}</li>
              ))}
            </ul>
          </div>
        )}

        {timelineCheck && (
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(240px, 1fr))', gap: '0.75rem' }}>
            <div>
              <strong>Dòng thời gian chính ({timelineCheck.main_events.length})</strong>
              <ul className="clue-list">
                {timelineCheck.main_events.map((ev) => (
                  <li key={ev.id} className="clue-item">
                    Ch. {ev.chapter_number} · Ngày {ev.story_day} {ev.time_label ? `(${ev.time_label})` : ''} —{' '}
                    <strong>{ev.character_name}</strong>
                    {ev.computed_age !== null && ev.computed_age !== undefined ? ` (${ev.computed_age} tuổi)` : ''}
                    {ev.location_name ? ` @ ${ev.location_name}` : ''}
                  </li>
                ))}
              </ul>
            </div>
            <div>
              <strong>Hồi tưởng tách riêng ({timelineCheck.flashback_events.length})</strong>
              <ul className="clue-list">
                {timelineCheck.flashback_events.map((ev) => (
                  <li key={ev.id} className="clue-item">
                    Ch. {ev.chapter_number} · Ngày {ev.story_day} — <strong>{ev.character_name}</strong>
                  </li>
                ))}
              </ul>
            </div>
          </div>
        )}
      </section>

      {/* #78: Đo kiểm tra luật cứng trên truyện mẫu cố tình sai */}
      <section className="panel-card" aria-label="Kiểm thử luật cứng">
        <div className="reader-header">
          <div>
            <h2>Đo kiểm tra luật cứng trên truyện mẫu sai</h2>
            <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
              Nạp truyện mẫu cố tình sai (người chết xuất hiện lại, tụt cảnh giới) để kiểm chứng bộ luật xác định.
            </p>
          </div>
          <button type="button" className="secondary-btn" onClick={() => void handleRunBenchmark()}>
            Chạy kiểm thử mẫu sai
          </button>
        </div>
        {benchmark && (
          <p className="muted-text" style={{ margin: 0 }}>
            Truyện <code>{benchmark.story_id}</code>: phát hiện{' '}
            <strong>{benchmark.detected_open + benchmark.detected_dismissed}</strong>/{benchmark.expected_contradictions}{' '}
            mâu thuẫn (tỷ lệ {Math.round(benchmark.recall_rate * 100)}%).
          </p>
        )}
      </section>
    </div>
  )
}
