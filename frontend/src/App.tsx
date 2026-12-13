import { useEffect, useState } from 'react'
import {
  fetchStories,
  fetchStoryOverview,
  seedDemoStories,
  type StoryOverview,
  type StorySummary,
} from './api/stories'
import './App.css'

export function App() {
  const [stories, setStories] = useState<StorySummary[]>([])
  const [selectedStoryId, setSelectedStoryId] = useState<string>('')
  const [overview, setOverview] = useState<StoryOverview | null>(null)
  const [loadingStories, setLoadingStories] = useState(true)
  const [loadingOverview, setLoadingOverview] = useState(false)
  const [seeding, setSeeding] = useState(false)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  useEffect(() => {
    let active = true
    setLoadingStories(true)
    setErrorMessage(null)

    fetchStories()
      .then((list) => {
        if (!active) return
        setStories(list)
        if (list.length > 0) {
          setSelectedStoryId(list[0].id)
        }
      })
      .catch(() => {
        if (!active) return
        setErrorMessage('Không kết nối được tới kho truyện trên máy. Hãy kiểm tra máy chủ đang chạy.')
      })
      .finally(() => {
        if (active) setLoadingStories(false)
      })

    return () => {
      active = false
    }
  }, [])

  useEffect(() => {
    if (!selectedStoryId) {
      setOverview(null)
      return
    }
    let active = true
    setLoadingOverview(true)
    setErrorMessage(null)

    fetchStoryOverview(selectedStoryId)
      .then((data) => {
        if (!active) return
        setOverview(data)
      })
      .catch(() => {
        if (!active) return
        setErrorMessage('Không tải được số liệu của truyện đang chọn.')
      })
      .finally(() => {
        if (active) setLoadingOverview(false)
      })

    return () => {
      active = false
    }
  }, [selectedStoryId])

  async function handleSeedDemo() {
    setSeeding(true)
    setErrorMessage(null)
    try {
      const list = await seedDemoStories()
      setStories(list)
      if (list.length > 0) {
        setSelectedStoryId(list[0].id)
      }
    } catch {
      setErrorMessage('Không nạp được dữ liệu mẫu. Hãy kiểm tra kết nối tới máy chủ.')
    } finally {
      setSeeding(false)
    }
  }

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="brand">
          <span className="brand-title">Smart Story Bible</span>
          <span className="brand-subtitle">Sổ truyện thông minh</span>
        </div>

        <div className="story-picker">
          <label htmlFor="story-select" className="story-picker-label">
            Truyện đang xem
          </label>
          <select
            id="story-select"
            className="story-select"
            value={selectedStoryId}
            disabled={loadingStories || stories.length === 0}
            onChange={(e) => setSelectedStoryId(e.target.value)}
          >
            {stories.length === 0 ? (
              <option value="">Chưa có truyện nào</option>
            ) : (
              stories.map((story) => (
                <option key={story.id} value={story.id}>
                  {story.title}
                </option>
              ))
            )}
          </select>
        </div>
      </header>

      <main className="main-content">
        {errorMessage && (
          <div className="status-banner status-error" role="alert">
            {errorMessage}
          </div>
        )}

        {loadingStories ? (
          <section className="empty-card">
            <p>Đang tải danh sách truyện...</p>
          </section>
        ) : stories.length === 0 ? (
          <section className="empty-card">
            <h1>Chưa có truyện trong kho</h1>
            <p>
              Bạn có thể nạp sẵn hai truyện mẫu với số liệu khác nhau để kiểm tra việc chuyển
              đổi truyện ngay trên trang chủ.
            </p>
            <button
              type="button"
              className="primary-button"
              onClick={handleSeedDemo}
              disabled={seeding}
            >
              {seeding ? 'Đang nạp truyện mẫu...' : 'Nạp 2 truyện mẫu để xem thử'}
            </button>
          </section>
        ) : (
          <section aria-live="polite">
            <div className="section-header">
              <h1>{overview?.title ?? 'Tổng quan truyện'}</h1>
              {loadingOverview && <span className="loading-note">Đang cập nhật số liệu...</span>}
            </div>

            <div className="stats-grid">
              <article className="stat-card">
                <span className="stat-label">Số chương</span>
                <strong className="stat-value">{overview ? overview.chapter_count : '—'}</strong>
                <span className="stat-hint">Chương đã lưu trong kho</span>
              </article>

              <article className="stat-card">
                <span className="stat-label">Số nhân vật</span>
                <strong className="stat-value">{overview ? overview.character_count : '—'}</strong>
                <span className="stat-hint">Nhân vật đã ghi nhận</span>
              </article>

              <article className="stat-card">
                <span className="stat-label">Manh mối đang chờ</span>
                <strong className="stat-value">
                  {overview ? overview.pending_clue_count : '—'}
                </strong>
                <span className="stat-hint">Manh mối đã gieo chưa trả</span>
              </article>
            </div>
          </section>
        )}
      </main>
    </div>
  )
}

export default App
