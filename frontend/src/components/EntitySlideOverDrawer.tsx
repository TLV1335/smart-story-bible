import { useEffect, useState } from 'react'
import { fetchEntityProfileAtChapter, type ChapterEntityProfileResponse } from '../api/stories'

interface EntitySlideOverDrawerProps {
  storyId: string
  entityId: string
  atChapter: number
  onClose: () => void
}

const KIND_LABELS: Record<string, string> = {
  character: 'Nhân vật',
  location: 'Địa điểm',
  item: 'Vật phẩm',
}

const LIFE_STATUS_LABELS: Record<string, string> = {
  alive: 'Còn sống',
  dead: 'Đã chết',
  unknown: 'Chưa rõ',
}

export function EntitySlideOverDrawer({ storyId, entityId, atChapter, onClose }: EntitySlideOverDrawerProps) {
  const [profile, setProfile] = useState<ChapterEntityProfileResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  useEffect(() => {
    setLoading(true)
    setError(null)
    void fetchEntityProfileAtChapter(storyId, entityId, atChapter)
      .then((res) => setProfile(res))
      .catch((err) => setError(err instanceof Error ? err.message : 'Không tải được hồ sơ thực thể.'))
      .finally(() => setLoading(false))
  }, [storyId, entityId, atChapter])

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose()
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClose])

  return (
    <div className="entity-drawer-backdrop" role="presentation" onClick={onClose}>
      <aside
        className="entity-slide-drawer"
        role="dialog"
        aria-modal="true"
        aria-label="Hồ sơ thực thể tại chương đang đọc"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="entity-drawer-header">
          <div>
            <span className="badge-tag">Tại mốc Chương {atChapter}</span>
            <h3>{profile?.primary_name ?? 'Đang tải hồ sơ...'}</h3>
          </div>
          <button type="button" className="secondary-btn" onClick={onClose}>
            Đóng (Esc)
          </button>
        </div>

        {loading && <p className="muted-text">Đang tổng hợp trạng thái tới Chương {atChapter}...</p>}
        {error && <div className="error-banner">{error}</div>}

        {profile && (
          <div className="entity-drawer-body">
            <div className="settings-status-pills">
              <span className="badge-tag">{KIND_LABELS[profile.kind] ?? profile.kind}</span>
              {profile.life_status && (
                <span className="badge-tag">
                  Tình trạng: {LIFE_STATUS_LABELS[profile.life_status] ?? profile.life_status}
                </span>
              )}
              {profile.faction && <span className="badge-tag">Phe: {profile.faction}</span>}
              {profile.current_location && <span className="badge-tag">Vị trí: {profile.current_location}</span>}
            </div>

            {profile.aliases.length > 0 && (
              <p className="muted-text" style={{ margin: 0 }}>
                <strong>Biệt danh:</strong> {profile.aliases.join(', ')}
              </p>
            )}

            <div className="entity-drawer-section">
              <h4>Câu gốc gần nhất (tính đến Chương {profile.at_chapter})</h4>
              {profile.latest_quote ? (
                <blockquote className="network-step-quote" style={{ marginTop: '0.35rem' }}>
                  “{profile.latest_quote}”
                  {profile.latest_quote_chapter && (
                    <footer className="muted-text" style={{ marginTop: '0.25rem', fontSize: '0.84rem' }}>
                      — Chương {profile.latest_quote_chapter}
                    </footer>
                  )}
                </blockquote>
              ) : (
                <p className="muted-text">Chưa có câu gốc ghi nhận tính đến chương này.</p>
              )}
            </div>

            <div className="entity-drawer-section">
              <h4>Dữ kiện đã duyệt ({profile.recent_facts.length})</h4>
              {profile.recent_facts.length === 0 ? (
                <p className="muted-text">Chưa có dữ kiện nào được duyệt tính đến Chương {profile.at_chapter}.</p>
              ) : (
                <ul className="network-steps-list" style={{ marginTop: '0.35rem' }}>
                  {profile.recent_facts.map((fact, idx) => (
                    <li key={idx} className="network-step-item">
                      <div className="network-step-meta">
                        <span className="badge-tag">Chương {fact.start_chapter}</span>
                        <span>
                          {fact.subject_name} <strong>{fact.predicate}</strong> {fact.object_name}
                        </span>
                      </div>
                      <blockquote className="network-step-quote">“{fact.quote_text}”</blockquote>
                    </li>
                  ))}
                </ul>
              )}
            </div>
          </div>
        )}
      </aside>
    </div>
  )
}
