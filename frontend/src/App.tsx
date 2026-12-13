import { useCallback, useEffect, useState } from 'react'
import {
  fetchChapters,
  fetchStories,
  fetchStoryOverview,
  importChapters,
  previewChapters,
  retryChapter,
  seedDemoStories,
  type ChapterImportResponse,
  type ChapterPreviewResponse,
  type ChapterSummaryItem,
  type StoryOverview,
  type StorySummary,
} from './api/stories'
import './App.css'

const STATUS_LABELS: Record<string, string> = {
  done: 'Đã xử lý',
  queued: 'Đang chờ',
  pending: 'Chưa xử lý',
  error: 'Gặp lỗi',
}

export function App() {
  const [stories, setStories] = useState<StorySummary[]>([])
  const [selectedStoryId, setSelectedStoryId] = useState<string>('')
  const [overview, setOverview] = useState<StoryOverview | null>(null)
  const [chapters, setChapters] = useState<ChapterSummaryItem[]>([])
  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
  const [preview, setPreview] = useState<ChapterPreviewResponse | null>(null)
  const [importResult, setImportResult] = useState<ChapterImportResponse | null>(null)
  const [loadingStories, setLoadingStories] = useState(true)
  const [loadingOverview, setLoadingOverview] = useState(false)
  const [busyAction, setBusyAction] = useState<'seed' | 'preview' | 'import' | string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)

  const loadStoryDetails = useCallback(async (storyId: string) => {
    setLoadingOverview(true)
    try {
      const [ov, chapList] = await Promise.all([
        fetchStoryOverview(storyId),
        fetchChapters(storyId),
      ])
      setOverview(ov)
      setChapters(chapList)
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Không tải được số liệu của truyện đang chọn.',
      )
    } finally {
      setLoadingOverview(false)
    }
  }, [])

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
      setChapters([])
      return
    }
    setPreview(null)
    setImportResult(null)
    setErrorMessage(null)
    void loadStoryDetails(selectedStoryId)
  }, [selectedStoryId, loadStoryDetails])

  async function handleSeedDemo() {
    setBusyAction('seed')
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
      setBusyAction(null)
    }
  }

  async function handlePreview() {
    if (!selectedStoryId || selectedFiles.length === 0) return
    setBusyAction('preview')
    setErrorMessage(null)
    setImportResult(null)
    try {
      const result = await previewChapters(selectedStoryId, selectedFiles)
      setPreview(result)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không kiểm tra được tệp đã chọn.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleImport() {
    if (!selectedStoryId || selectedFiles.length === 0) return
    setBusyAction('import')
    setErrorMessage(null)
    try {
      const result = await importChapters(selectedStoryId, selectedFiles)
      setImportResult(result)
      setPreview(null)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không nhập được chương truyện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleRetryChapter(chapterId: string) {
    if (!selectedStoryId) return
    setBusyAction(chapterId)
    setErrorMessage(null)
    try {
      await retryChapter(selectedStoryId, chapterId)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không chạy lại được chương này.')
    } finally {
      setBusyAction(null)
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
              disabled={busyAction === 'seed'}
            >
              {busyAction === 'seed' ? 'Đang nạp truyện mẫu...' : 'Nạp 2 truyện mẫu để xem thử'}
            </button>
          </section>
        ) : (
          <section aria-live="polite" className="story-workspace">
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

            <section className="panel-card">
              <h2>Nhập truyện và tách chương</h2>
              <p className="panel-desc">
                Chọn một tệp chứa cả bộ truyện hoặc nhiều tệp chương lẻ (.txt, .docx, .md). Nên
                kiểm tra báo cáo tách trước khi nhập vào kho.
              </p>

              <div className="upload-controls">
                <input
                  type="file"
                  accept=".txt,.md,.docx"
                  multiple
                  aria-label="Chọn tệp truyện"
                  onChange={(e) => {
                    const files = Array.from(e.target.files ?? [])
                    setSelectedFiles(files)
                    setPreview(null)
                    setImportResult(null)
                  }}
                />

                <div className="button-group">
                  <button
                    type="button"
                    className="secondary-button"
                    disabled={selectedFiles.length === 0 || busyAction !== null}
                    onClick={handlePreview}
                  >
                    {busyAction === 'preview' ? 'Đang kiểm tra...' : 'Kiểm tra tách chương trước'}
                  </button>
                  <button
                    type="button"
                    className="primary-button"
                    disabled={selectedFiles.length === 0 || busyAction !== null}
                    onClick={handleImport}
                  >
                    {busyAction === 'import' ? 'Đang nhập...' : 'Nhập vào kho truyện'}
                  </button>
                </div>
              </div>

              {preview && (
                <div className="report-box">
                  <p>
                    <strong>Kết quả tách thử:</strong> tách được{' '}
                    <strong>{preview.total_chapters}</strong> chương.
                  </p>
                  {preview.suspects.length > 0 ? (
                    <div className="suspect-list">
                      <p className="suspect-title">
                        Có {preview.suspects.length} chương nghi ngờ tách sai, bạn nên xem lại:
                      </p>
                      <ul>
                        {preview.suspects.map((item, idx) => (
                          <li key={`${item.number}-${idx}`}>
                            <strong>{item.title}:</strong> {item.reason}
                          </li>
                        ))}
                      </ul>
                    </div>
                  ) : (
                    <p className="ok-note">Chưa thấy dấu hiệu tách nhầm chương.</p>
                  )}
                </div>
              )}

              {importResult && (
                <div className="status-banner status-success">
                  Đã xử lý xong: tổng {importResult.total_chapters} chương trong tệp, thêm mới{' '}
                  {importResult.imported_chapters}, bỏ qua trùng {importResult.skipped_chapters}.
                  {importResult.needs_review_count > 0 && (
                    <span>
                      {' '}
                      Có {importResult.needs_review_count} bằng chứng cần tác giả kiểm tra lại.
                    </span>
                  )}
                </div>
              )}
            </section>

            <section className="panel-card">
              <h2>Danh sách chương trong kho ({chapters.length})</h2>
              {chapters.length === 0 ? (
                <p className="panel-desc">Chưa có chương nào được nhập cho truyện này.</p>
              ) : (
                <ul className="chapter-list">
                  {chapters.map((chap) => (
                    <li key={chap.id} className="chapter-row">
                      <div className="chapter-meta">
                        <strong>{chap.title}</strong>
                        <span className="chapter-sub">
                          {chap.paragraph_count} đoạn · {STATUS_LABELS[chap.status] ?? chap.status}
                          {chap.needs_review_count > 0 &&
                            ` · ${chap.needs_review_count} bằng chứng cần kiểm tra lại`}
                        </span>
                        {chap.error_message && (
                          <span className="chapter-error">{chap.error_message}</span>
                        )}
                      </div>
                      {chap.status === 'error' && (
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() => handleRetryChapter(chap.id)}
                        >
                          {busyAction === chap.id ? 'Đang chạy lại...' : 'Chạy lại chương này'}
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>
          </section>
        )}
      </main>
    </div>
  )
}

export default App
