import { useEffect, useState } from 'react'
import {
  fetchChapterSummaryCard,
  formatChapterTitle,
  type ChapterDetailResponse,
  type ChapterSummaryCardResponse,
} from '../api/stories'

interface ChapterSummarySidebarProps {
  storyId: string
  chapter: ChapterDetailResponse
  onOpenFullscreen: () => void
  onSelectEntity: (entityId: string) => void
  onClose: () => void
}

export function ChapterSummarySidebar({
  storyId,
  chapter,
  onOpenFullscreen,
  onSelectEntity,
  onClose,
}: Readonly<ChapterSummarySidebarProps>) {
  const [summaryCard, setSummaryCard] = useState<ChapterSummaryCardResponse | null>(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    fetchChapterSummaryCard(storyId, chapter.id)
      .then((res) => {
        if (active) setSummaryCard(res)
      })
      .catch(() => {
        if (active) setSummaryCard(null)
      })
      .finally(() => {
        if (active) setLoading(false)
      })
    return () => {
      active = false
    }
  }, [storyId, chapter.id])

  const characterLinks = (chapter.entity_links ?? []).filter(
    (e) => e.kind === 'character' && (e.mention_count ?? 0) > 0,
  )
  const presentCharacters = characterLinks.filter((e) => e.is_present !== false)
  const mentionedCharacters = characterLinks.filter((e) => e.is_present === false)
  const keyParagraphs = chapter.paragraphs.filter((p) => p.has_clue || p.has_fact).slice(0, 5)
  const summaryLines =
    summaryCard && summaryCard.summary_lines.length > 0
      ? summaryCard.summary_lines
      : chapter.paragraphs.slice(0, 2).map((p) => p.content.slice(0, 140) + (p.content.length > 140 ? '…' : ''))

  return (
    <aside className="chapter-summary-sidebar" aria-label="Bản rút gọn chương">
      <div className="chapter-summary-head">
        <div>
          <span className="chapter-sub">Tra nhanh chương</span>
          <h2>
            {formatChapterTitle(chapter.number, chapter.title)}
          </h2>
        </div>
        <button type="button" className="secondary-button compact-button" onClick={onClose} aria-label="Đóng bản rút gọn">
          ✕
        </button>
      </div>

      <div className="chapter-summary-actions">
        <button type="button" className="primary-button" onClick={onOpenFullscreen}>
          Đọc toàn văn
        </button>
      </div>

      <div className="chapter-summary-section">
        <h3>Tóm tắt ngắn</h3>
        {loading ? (
          <p className="muted-text">Đang tải tóm tắt...</p>
        ) : summaryLines.length === 0 ? (
          <p className="muted-text">Chưa có nội dung tóm tắt.</p>
        ) : (
          <ul className="chapter-summary-list">
            {summaryLines.map((line, idx) => (
              <li key={`${chapter.id}-sum-${idx}`}>{line}</li>
            ))}
          </ul>
        )}
      </div>

      <div className="chapter-summary-section">
        <h3>Nhân vật có mặt ({presentCharacters.length})</h3>
        {presentCharacters.length === 0 ? (
          <p className="muted-text">Chưa ghi nhận nhân vật có mặt trực tiếp trong chương này.</p>
        ) : (
          <div className="chapter-summary-pills">
            {presentCharacters.map((ent) => (
              <button
                key={ent.entity_id}
                type="button"
                className="pill chapter-summary-entity-btn"
                onClick={() => onSelectEntity(ent.entity_id)}
                title="Bấm để xem dữ kiện và câu gốc"
              >
                {ent.primary_name} ({ent.mention_count ?? 0})
              </button>
            ))}
          </div>
        )}
        {mentionedCharacters.length > 0 && (
          <div style={{ marginTop: '0.6rem' }}>
            <h4 style={{ margin: '0 0 0.35rem', fontSize: '0.88rem' }}>
              Chỉ nhắc tên ({mentionedCharacters.length})
            </h4>
            <div className="chapter-summary-pills">
              {mentionedCharacters.map((ent) => (
                <button
                  key={ent.entity_id}
                  type="button"
                  className="pill chapter-summary-entity-btn"
                  onClick={() => onSelectEntity(ent.entity_id)}
                  title="Bấm để xem câu gốc nhắc tên"
                >
                  {ent.primary_name} ({ent.mention_count ?? 0})
                </button>
              ))}
            </div>
          </div>
        )}
      </div>

      <div className="chapter-summary-section">
        <h3>Dữ kiện &amp; manh mối nổi bật ({keyParagraphs.length})</h3>
        {keyParagraphs.length === 0 ? (
          <p className="muted-text">Chưa có dữ kiện hay manh mối được đánh dấu.</p>
        ) : (
          <ul className="chapter-summary-list">
            {keyParagraphs.map((para) => (
              <li key={para.id}>
                <span className="para-num">[{para.position}]</span>
                {para.has_clue && <span className="para-tag clue">Manh mối</span>}{' '}
                {para.has_fact && <span className="para-tag fact">Dữ kiện</span>}{' '}
                <span>{para.content.slice(0, 110)}{para.content.length > 110 ? '…' : ''}</span>
              </li>
            ))}
          </ul>
        )}
      </div>
    </aside>
  )
}
