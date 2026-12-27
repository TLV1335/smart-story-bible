import { useMemo, useState } from 'react'
import type { CharacterSummary, FactItem } from '../api/stories'

interface KnowledgeMatrixPanelProps {
  facts: FactItem[]
  characters: CharacterSummary[]
  maxChapter: number
  onOpenSource: (chapterId: string, paragraphId: string | null) => void
}

type CellStatus = 'known' | 'suspected' | 'false_belief' | 'unknown'

interface ResolvedCell {
  status: CellStatus
  sinceChapter: number | null
  note: string
  quoteText: string
  dramaticIrony: boolean
}

const STATUS_META: Record<CellStatus, { label: string; icon: string; cls: string }> = {
  known: { label: 'Biết chắc', icon: '🟢', cls: 'km-cell-known' },
  suspected: { label: 'Nghi ngờ', icon: '🟡', cls: 'km-cell-suspected' },
  false_belief: { label: 'Tin sai', icon: '🔴', cls: 'km-cell-false' },
  unknown: { label: 'Chưa biết', icon: '⚪', cls: 'km-cell-unknown' },
}

function normName(value: string): string {
  return value.trim().toLowerCase()
}

function shortFactLabel(fact: FactItem): string {
  if (fact.short_title?.trim()) return fact.short_title.trim()
  const base = `${fact.subject} ${fact.relation}`.trim()
  return base.length > 48 ? `${base.slice(0, 45).trimEnd()}…` : base
}

export function KnowledgeMatrixPanel({
  facts,
  characters,
  maxChapter,
  onOpenSource,
}: Readonly<KnowledgeMatrixPanelProps>) {
  const safeMax = Math.max(1, maxChapter)
  const [cutoff, setCutoff] = useState<number>(safeMax)
  const [onlySecrets, setOnlySecrets] = useState(true)
  const [selectedDetail, setSelectedDetail] = useState<{
    fact: FactItem
    actor: string
    cell: ResolvedCell
  } | null>(null)

  const effectiveCutoff = Math.min(cutoff, safeMax)

  const matrixFacts = useMemo(() => {
    const active = facts.filter(
      (f) => f.review_status !== 'rejected' && f.chapter_number <= effectiveCutoff,
    )
    if (!onlySecrets) return active.slice(0, 30)
    const secrets = active.filter(
      (f) =>
        (f.character_states?.length ?? 0) > 0 ||
        Boolean(f.world_truth?.trim()) ||
        Boolean(f.reader_seen_note?.trim()) ||
        Boolean(f.has_foreshadowing_gap) ||
        f.tang === 'C',
    )
    return (secrets.length > 0 ? secrets : active).slice(0, 30)
  }, [facts, effectiveCutoff, onlySecrets])

  const columns = useMemo(() => {
    const seen = new Map<string, string>()
    for (const f of matrixFacts) {
      for (const st of f.character_states ?? []) {
        const key = normName(st.character_name)
        if (key && !seen.has(key)) seen.set(key, st.character_name.trim())
      }
    }
    for (const ch of characters) {
      const key = normName(ch.primary_name)
      if (key && !seen.has(key) && seen.size < 8) {
        seen.set(key, ch.primary_name.trim())
      }
    }
    return Array.from(seen.values()).slice(0, 8)
  }, [matrixFacts, characters])

  function resolveReaderCell(fact: FactItem): ResolvedCell {
    const seenChap = fact.reader_seen_chapter ?? fact.chapter_number
    const readerKnows = seenChap <= effectiveCutoff
    return {
      status: readerKnows ? 'known' : 'unknown',
      sinceChapter: readerKnows ? seenChap : null,
      note:
        fact.reader_seen_note?.trim() ||
        fact.world_truth?.trim() ||
        `${fact.subject} — ${fact.relation}${fact.object ? ` — ${fact.object}` : ''}`,
      quoteText: fact.quote_text,
      dramaticIrony: false,
    }
  }

  function resolveCharacterCell(
    fact: FactItem,
    actorName: string,
    readerKnows: boolean,
  ): ResolvedCell {
    const targetKey = normName(actorName)
    const matched = (fact.character_states ?? []).find(
      (st) => normName(st.character_name) === targetKey,
    )
    if (matched) {
      const since = matched.since_chapter ?? fact.chapter_number
      if (since > effectiveCutoff) {
        return {
          status: 'unknown',
          sinceChapter: null,
          note: `Chưa biết tại Ch.${effectiveCutoff} (chỉ biết từ Ch.${since}).`,
          quoteText: matched.quote_text || fact.quote_text,
          dramaticIrony: readerKnows,
        }
      }
      const raw = matched.knowledge_state
      const status: CellStatus =
        raw === 'known' || raw === 'suspected' || raw === 'false_belief' ? raw : 'unknown'
      return {
        status,
        sinceChapter: since,
        note: matched.note || `${actorName}: ${STATUS_META[status].label}`,
        quoteText: matched.quote_text || fact.quote_text,
        dramaticIrony: readerKnows && (status === 'unknown' || status === 'false_belief'),
      }
    }

    // Fallback nhẹ: nếu chính nhân vật là chủ thể hoặc người cung cấp ở chương <= cutoff
    const isDirectSubject =
      normName(fact.subject) === targetKey ||
      (fact.chu_the ?? []).some((n) => normName(n) === targetKey)
    if (isDirectSubject && fact.chapter_number <= effectiveCutoff) {
      return {
        status: 'known',
        sinceChapter: fact.chapter_number,
        note: `Xuất hiện trực tiếp trong dữ kiện tại Ch.${fact.chapter_number}.`,
        quoteText: fact.quote_text,
        dramaticIrony: false,
      }
    }
    return {
      status: 'unknown',
      sinceChapter: null,
      note: `Chưa có bằng chứng ${actorName} biết thông tin này tính đến Ch.${effectiveCutoff}.`,
      quoteText: fact.quote_text,
      dramaticIrony: readerKnows && Boolean(fact.has_foreshadowing_gap || fact.world_truth?.trim()),
    }
  }

  if (facts.length === 0) {
    return null
  }

  return (
    <section className="panel-card km-panel" aria-label="Ma trận Ai biết gì">
      <div className="km-header">
        <div>
          <h2>Ma trận “Ai biết gì” & Cảnh báo Kịch tính</h2>
          <p className="panel-desc" style={{ margin: '0.2rem 0 0' }}>
            Đối chiếu tri thức của <strong>Độc giả</strong> và từng nhân vật tính đến{' '}
            <strong>Chương {effectiveCutoff}</strong>. Viền cam = kịch tính (độc giả biết nhưng nhân vật chưa biết/tin sai).
          </p>
        </div>
        <div className="km-controls">
          <label className="km-slider-label">
            <span>Mốc Ch.{effectiveCutoff}</span>
            <input
              type="range"
              min={1}
              max={safeMax}
              value={effectiveCutoff}
              onChange={(e) => setCutoff(Number(e.target.value))}
              aria-label="Chọn chương mốc cho ma trận nhận thức"
            />
          </label>
          <button
            type="button"
            className={onlySecrets ? 'vfb-chip active' : 'vfb-chip'}
            onClick={() => setOnlySecrets((prev) => !prev)}
          >
            {onlySecrets ? 'Ưu tiên bí mật / câu hỏi mở' : 'Đang hiện tất cả dữ kiện'}
          </button>
        </div>
      </div>

      <div className="km-legend" aria-hidden="true">
        <span>🟢 Biết chắc</span>
        <span>🟡 Nghi ngờ</span>
        <span>🔴 Tin sai</span>
        <span>⚪ Chưa biết</span>
        <span className="km-legend-irony">⚡ Kịch tính (Độc giả biết ≠ Nhân vật)</span>
      </div>

      {matrixFacts.length === 0 ? (
        <p className="panel-desc">Chưa có dữ kiện nào tính đến Chương {effectiveCutoff}.</p>
      ) : (
        <div className="km-table-wrap">
          <table className="km-table">
            <thead>
              <tr>
                <th scope="col" className="km-col-fact">Sự thật / Bí mật</th>
                <th scope="col" className="km-col-reader">Độc giả</th>
                {columns.map((col) => (
                  <th key={col} scope="col">{col}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {matrixFacts.map((fact) => {
                const readerCell = resolveReaderCell(fact)
                const readerKnows = readerCell.status === 'known'
                return (
                  <tr key={fact.id}>
                    <th scope="row" className="km-fact-cell">
                      <span className="km-fact-title">{shortFactLabel(fact)}</span>
                      <span className="km-fact-sub">
                        Ch.{fact.chapter_number}
                        {fact.tang ? ` · Tầng ${fact.tang}` : ''}
                      </span>
                    </th>
                    <td>
                      <button
                        type="button"
                        className={`km-cell-btn ${STATUS_META[readerCell.status].cls}`}
                        onClick={() =>
                          setSelectedDetail({ fact, actor: 'Độc giả', cell: readerCell })
                        }
                        title={readerCell.note}
                      >
                        <span>{STATUS_META[readerCell.status].icon}</span>
                        <span>
                          {readerCell.sinceChapter ? `Ch.${readerCell.sinceChapter}` : 'Chưa'}
                        </span>
                      </button>
                    </td>
                    {columns.map((actor) => {
                      const cell = resolveCharacterCell(fact, actor, readerKnows)
                      const meta = STATUS_META[cell.status]
                      return (
                        <td key={actor}>
                          <button
                            type="button"
                            className={`km-cell-btn ${meta.cls}${cell.dramaticIrony ? ' km-cell-irony' : ''}`}
                            onClick={() => setSelectedDetail({ fact, actor, cell })}
                            title={cell.note}
                          >
                            <span>{meta.icon}</span>
                            <span>
                              {cell.sinceChapter ? `Ch.${cell.sinceChapter}` : 'Chưa'}
                            </span>
                            {cell.dramaticIrony && (
                              <span className="km-irony-mark" aria-label="Kịch tính">⚡</span>
                            )}
                          </button>
                        </td>
                      )
                    })}
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      )}

      {selectedDetail && (
        <div className="km-detail-bar" role="region" aria-label="Chi tiết ô nhận thức">
          <div className="km-detail-head">
            <strong>
              {selectedDetail.actor} · {STATUS_META[selectedDetail.cell.status].icon}{' '}
              {STATUS_META[selectedDetail.cell.status].label}
              {selectedDetail.cell.dramaticIrony ? ' · ⚡ Kịch tính' : ''}
            </strong>
            <button
              type="button"
              className="secondary-button compact-button"
              onClick={() => setSelectedDetail(null)}
            >
              Đóng
            </button>
          </div>
          <p className="km-detail-note">{selectedDetail.cell.note}</p>
          {selectedDetail.cell.quoteText?.trim() && (
            <blockquote className="km-detail-quote">“{selectedDetail.cell.quoteText}”</blockquote>
          )}
          <button
            type="button"
            className="secondary-button compact-button"
            onClick={() =>
              onOpenSource(selectedDetail.fact.chapter_id, selectedDetail.fact.paragraph_id)
            }
          >
            Xem câu gốc (Ch.{selectedDetail.fact.chapter_number})
          </button>
        </div>
      )}
    </section>
  )
}
