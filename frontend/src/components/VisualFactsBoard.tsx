import { useCallback, useEffect, useLayoutEffect, useMemo, useRef, useState } from 'react'
import type { FactItem } from '../api/stories'

type LayerFilter = 'all' | 'A' | 'B' | 'C' | 'D' | 'linked' | 'overdue'
type LayoutMode = 'chapters' | 'grid'

interface VisualFactsBoardProps {
  facts: FactItem[]
  latestChapterNumber: number
  title?: string
  subtitle?: string
  compact?: boolean
  busyAction: string | null
  onOpenSource: (chapterId: string, paragraphId: string | null) => void
  onReviewFact: (factId: string, decision: 'approved' | 'rejected' | 'pending') => void
}

interface SvgEdge {
  key: string
  fromId: string
  toId: string
  x1: number
  y1: number
  cx: number
  cy: number
  x2: number
  y2: number
}

const LAYER_META: Record<
  string,
  { icon: string; label: string; shortLabel: string; className: string }
> = {
  A: { icon: '📌', label: 'Nền (Tầng A)', shortLabel: 'Nền A', className: 'vfb-layer-a' },
  B: { icon: '⇄', label: 'Biến động (Tầng B)', shortLabel: 'Biến động B', className: 'vfb-layer-b' },
  C: { icon: '❓', label: 'Hố mở (Tầng C)', shortLabel: 'Hố mở C', className: 'vfb-layer-c' },
  D: { icon: '🌱', label: 'Hạt giống (Tầng D)', shortLabel: 'Hạt giống D', className: 'vfb-layer-d' },
}

const OVERDUE_CHAPTER_GAP = 20

function getFactFullTitle(fact: FactItem): string {
  const subject = (fact.subject ?? '').trim()
  const relation = (fact.relation ?? '').trim()
  const object = (fact.object ?? '').trim()
  const parts = [subject, relation, object].filter(Boolean)
  return parts.length > 0 ? parts.join(' — ') : 'Dữ kiện chưa đặt tên'
}

function getFactShortTitle(fact: FactItem): string {
  const explicit = (fact.short_title ?? '').trim()
  if (explicit) return explicit
  const subject = (fact.subject ?? '').trim()
  const relation = (fact.relation ?? '').trim()
  let combined = ''
  if (subject && relation) {
    combined = relation.toLowerCase().startsWith(subject.toLowerCase())
      ? relation
      : `${subject} — ${relation}`
  } else {
    combined = subject || relation || 'Dữ kiện chưa đặt tên'
  }
  if (combined.length <= 45) return combined
  const cut = combined.slice(0, 44).trimEnd()
  const lastSpace = cut.lastIndexOf(' ')
  return `${lastSpace > 22 ? cut.slice(0, lastSpace) : cut}…`
}

function normalizeLayer(tang?: string | null): 'A' | 'B' | 'C' | 'D' | '' {
  const clean = (tang ?? '').trim().toUpperCase()
  if (clean === 'A' || clean === 'B' || clean === 'C' || clean === 'D') return clean
  return ''
}

function isOverdueOpenQuestion(fact: FactItem, latestChapterNumber: number): boolean {
  if (normalizeLayer(fact.tang) !== 'C') return false
  if ((fact.thao_tac ?? '').toLowerCase() === 'resolve') return false
  if (latestChapterNumber <= 0) return false
  return latestChapterNumber - fact.chapter_number >= OVERDUE_CHAPTER_GAP
}

export function VisualFactsBoard({
  facts,
  latestChapterNumber,
  title = 'Bảng dữ kiện trực quan',
  subtitle = 'Di chuột hoặc bấm vào thẻ để hiện dây liên kết; bấm thẻ để xem đầy đủ chi tiết và câu gốc.',
  compact = false,
  busyAction,
  onOpenSource,
  onReviewFact,
}: VisualFactsBoardProps) {
  const [layerFilter, setLayerFilter] = useState<LayerFilter>('all')
  const [layoutMode, setLayoutMode] = useState<LayoutMode>(compact ? 'grid' : 'chapters')
  const [hoveredFactId, setHoveredFactId] = useState<string | null>(null)
  const [selectedFactId, setSelectedFactId] = useState<string | null>(null)
  const [expandedMobileLinksId, setExpandedMobileLinksId] = useState<string | null>(null)
  const [isDesktop, setIsDesktop] = useState<boolean>(() =>
    typeof window !== 'undefined' ? window.matchMedia('(min-width: 768px)').matches : true,
  )
  const [svgEdges, setSvgEdges] = useState<SvgEdge[]>([])
  const [svgBounds, setSvgBounds] = useState<{ width: number; height: number }>({ width: 0, height: 0 })

  const boardRef = useRef<HTMLDivElement | null>(null)
  const cardRefs = useRef<Record<string, HTMLButtonElement | null>>({})

  useEffect(() => {
    if (typeof window === 'undefined') return
    const mq = window.matchMedia('(min-width: 768px)')
    const onChange = (e: MediaQueryListEvent) => setIsDesktop(e.matches)
    setIsDesktop(mq.matches)
    mq.addEventListener('change', onChange)
    return () => mq.removeEventListener('change', onChange)
  }, [])

  // Chỉ hiển thị dữ kiện chưa bị bỏ qua
  const activeFacts = useMemo(
    () => facts.filter((f) => f.review_status !== 'rejected'),
    [facts],
  )

  // Xây đồ thị liên kết hai chiều giữa các thẻ đang có
  const adjacencyMap = useMemo(() => {
    const map = new Map<string, Set<string>>()
    const byId = new Map<string, FactItem>()
    const byClientKey = new Map<string, FactItem>()
    const byThread = new Map<string, string[]>()

    for (const f of activeFacts) {
      map.set(f.id, new Set())
      byId.set(f.id, f)
      const ck = (f.client_key ?? '').trim()
      if (ck) byClientKey.set(ck, f)
      const tid = (f.clue_thread_id ?? '').trim()
      if (tid) {
        const list = byThread.get(tid) ?? []
        list.push(f.id)
        byThread.set(tid, list)
      }
    }

    const connect = (a: string, b: string) => {
      if (a === b) return
      if (!byId.has(a) || !byId.has(b)) return
      map.get(a)?.add(b)
      map.get(b)?.add(a)
    }

    for (const f of activeFacts) {
      for (const linkedId of f.linked_fact_ids ?? []) {
        connect(f.id, linkedId)
      }
      for (const ref of f.lien_quan ?? []) {
        const cleanRef = ref.trim()
        if (!cleanRef) continue
        if (byId.has(cleanRef)) {
          connect(f.id, cleanRef)
        } else {
          const target = byClientKey.get(cleanRef)
          if (target) connect(f.id, target.id)
        }
      }
    }

    for (const members of byThread.values()) {
      for (let i = 0; i < members.length; i += 1) {
        for (let j = i + 1; j < members.length; j += 1) {
          connect(members[i], members[j])
        }
      }
    }

    return map
  }, [activeFacts])

  const counts = useMemo(() => {
    let a = 0
    let b = 0
    let c = 0
    let d = 0
    let linked = 0
    let overdue = 0
    for (const f of activeFacts) {
      const layer = normalizeLayer(f.tang)
      if (layer === 'A') a += 1
      else if (layer === 'B') b += 1
      else if (layer === 'C') c += 1
      else if (layer === 'D') d += 1
      if ((adjacencyMap.get(f.id)?.size ?? 0) > 0) linked += 1
      if (isOverdueOpenQuestion(f, latestChapterNumber)) overdue += 1
    }
    return { all: activeFacts.length, A: a, B: b, C: c, D: d, linked, overdue }
  }, [activeFacts, adjacencyMap, latestChapterNumber])

  const filteredFacts = useMemo(() => {
    return activeFacts.filter((f) => {
      if (layerFilter === 'all') return true
      if (layerFilter === 'linked') return (adjacencyMap.get(f.id)?.size ?? 0) > 0
      if (layerFilter === 'overdue') return isOverdueOpenQuestion(f, latestChapterNumber)
      return normalizeLayer(f.tang) === layerFilter
    })
  }, [activeFacts, layerFilter, adjacencyMap, latestChapterNumber])

  const groupedByChapter = useMemo(() => {
    const groups = new Map<number, FactItem[]>()
    for (const f of filteredFacts) {
      const list = groups.get(f.chapter_number) ?? []
      list.push(f)
      groups.set(f.chapter_number, list)
    }
    return Array.from(groups.entries()).sort((a, b) => a[0] - b[0])
  }, [filteredFacts])

  const selectedFact = useMemo(
    () => (selectedFactId ? activeFacts.find((f) => f.id === selectedFactId) ?? null : null),
    [activeFacts, selectedFactId],
  )

  useEffect(() => {
    if (selectedFactId && !activeFacts.some((f) => f.id === selectedFactId)) {
      setSelectedFactId(null)
    }
  }, [activeFacts, selectedFactId])

  useEffect(() => {
    if (!selectedFactId) return
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setSelectedFactId(null)
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [selectedFactId])

  const activeFocusId = selectedFactId ?? hoveredFactId
  const highlightedIds = useMemo(() => {
    if (!activeFocusId) return null
    const set = new Set<string>([activeFocusId])
    const neighbors = adjacencyMap.get(activeFocusId)
    if (neighbors) {
      for (const n of neighbors) set.add(n)
    }
    return set
  }, [activeFocusId, adjacencyMap])

  const recomputeEdges = useCallback(() => {
    const container = boardRef.current
    if (!isDesktop || !activeFocusId || !container) {
      setSvgEdges([])
      return
    }
    const neighbors = adjacencyMap.get(activeFocusId)
    if (!neighbors || neighbors.size === 0) {
      setSvgEdges([])
      return
    }
    const sourceEl = cardRefs.current[activeFocusId]
    if (!sourceEl) {
      setSvgEdges([])
      return
    }

    const containerRect = container.getBoundingClientRect()
    const scrollLeft = container.scrollLeft
    const scrollTop = container.scrollTop
    const width = container.scrollWidth
    const height = container.scrollHeight
    setSvgBounds({ width, height })

    const sRect = sourceEl.getBoundingClientRect()
    const x1 = sRect.left - containerRect.left + scrollLeft + sRect.width / 2
    const y1 = sRect.top - containerRect.top + scrollTop + 12

    const nextEdges: SvgEdge[] = []
    let idx = 0
    for (const targetId of neighbors) {
      const targetEl = cardRefs.current[targetId]
      if (!targetEl) continue
      const tRect = targetEl.getBoundingClientRect()
      const x2 = tRect.left - containerRect.left + scrollLeft + tRect.width / 2
      const y2 = tRect.top - containerRect.top + scrollTop + 12

      const dx = x2 - x1
      const dy = y2 - y1
      const dist = Math.hypot(dx, dy)
      // Độ cong nhẹ kiểu dây bảng thám tử (chùng xuống một chút + lệch ngang nếu cùng cột)
      const sag = Math.min(48, Math.max(18, dist * 0.14))
      const horizontalBow = Math.abs(dx) < 30 ? (idx % 2 === 0 ? 28 : -28) : 0
      const cx = (x1 + x2) / 2 + horizontalBow
      const cy = (y1 + y2) / 2 + sag

      nextEdges.push({
        key: `${activeFocusId}__${targetId}`,
        fromId: activeFocusId,
        toId: targetId,
        x1,
        y1,
        cx,
        cy,
        x2,
        y2,
      })
      idx += 1
    }
    setSvgEdges(nextEdges)
  }, [isDesktop, activeFocusId, adjacencyMap])

  useLayoutEffect(() => {
    recomputeEdges()
  }, [recomputeEdges, filteredFacts, layoutMode])

  useEffect(() => {
    if (!isDesktop || !activeFocusId) return
    const container = boardRef.current
    if (!container) return
    const onUpdate = () => recomputeEdges()
    window.addEventListener('resize', onUpdate)
    container.addEventListener('scroll', onUpdate, { passive: true })
    let ro: ResizeObserver | null = null
    if (typeof ResizeObserver !== 'undefined') {
      ro = new ResizeObserver(onUpdate)
      ro.observe(container)
    }
    return () => {
      window.removeEventListener('resize', onUpdate)
      container.removeEventListener('scroll', onUpdate)
      ro?.disconnect()
    }
  }, [isDesktop, activeFocusId, recomputeEdges])

  const renderCard = (fact: FactItem) => {
    const layer = normalizeLayer(fact.tang)
    const meta = layer ? LAYER_META[layer] : null
    const overdue = isOverdueOpenQuestion(fact, latestChapterNumber)
    const linkedIds = Array.from(adjacencyMap.get(fact.id) ?? [])
    const linkCount = linkedIds.length
    const isFocused = activeFocusId === fact.id
    const isLinkedToFocus = Boolean(highlightedIds && highlightedIds.has(fact.id) && !isFocused)
    const isDimmed = Boolean(highlightedIds && !highlightedIds.has(fact.id))
    const shortTitle = getFactShortTitle(fact)
    const mobileExpanded = !isDesktop && expandedMobileLinksId === fact.id

    const cardClasses = [
      'vfb-card',
      meta ? meta.className : 'vfb-layer-neutral',
      overdue ? 'vfb-card--overdue' : '',
      isFocused ? 'vfb-card--focused' : '',
      isLinkedToFocus ? 'vfb-card--linked' : '',
      isDimmed ? 'vfb-card--dimmed' : '',
    ]
      .filter(Boolean)
      .join(' ')

    return (
      <div key={fact.id} className="vfb-card-slot">
        <button
          ref={(el) => {
            cardRefs.current[fact.id] = el
          }}
          type="button"
          className={cardClasses}
          aria-pressed={selectedFactId === fact.id}
          onMouseEnter={() => {
            if (isDesktop) setHoveredFactId(fact.id)
          }}
          onMouseLeave={() => {
            if (isDesktop) setHoveredFactId((prev) => (prev === fact.id ? null : prev))
          }}
          onFocus={() => {
            if (isDesktop) setHoveredFactId(fact.id)
          }}
          onBlur={() => {
            if (isDesktop) setHoveredFactId((prev) => (prev === fact.id ? null : prev))
          }}
          onClick={() => setSelectedFactId((prev) => (prev === fact.id ? null : fact.id))}
        >
          <span className="vfb-card-top">
            <span className="vfb-layer-icon" aria-hidden="true">
              {meta ? meta.icon : '•'}
            </span>
            <span className="vfb-short-title">{shortTitle}</span>
          </span>
          <span className="vfb-card-pills">
            <span className="vfb-pill vfb-pill-chapter">Ch.{fact.chapter_number}</span>
            {linkCount > 0 && (
              <span className="vfb-pill vfb-pill-link" title={`${linkCount} dữ kiện liên kết`}>
                🔗 {linkCount}
              </span>
            )}
            {overdue && (
              <span className="vfb-pill vfb-pill-overdue" title="Hố mở im lặng từ 20 chương trở lên">
                ⚠ Quá hạn
              </span>
            )}
          </span>
        </button>

        {!isDesktop && linkCount > 0 && (
          <div className="vfb-mobile-links-wrap">
            <button
              type="button"
              className="vfb-mobile-links-toggle"
              aria-expanded={mobileExpanded}
              onClick={() =>
                setExpandedMobileLinksId((prev) => (prev === fact.id ? null : fact.id))
              }
            >
              {mobileExpanded ? `Ẩn ${linkCount} liên kết` : `Xem ${linkCount} liên kết`}
            </button>
            {mobileExpanded && (
              <ul className="vfb-mobile-links-list">
                {linkedIds.map((lid) => {
                  const linkedFact = activeFacts.find((item) => item.id === lid)
                  if (!linkedFact) return null
                  return (
                    <li key={lid}>
                      <button
                        type="button"
                        className="vfb-mobile-link-pill"
                        onClick={() => setSelectedFactId(linkedFact.id)}
                      >
                        <span className="vfb-pill vfb-pill-chapter">Ch.{linkedFact.chapter_number}</span>
                        <span>{getFactShortTitle(linkedFact)}</span>
                      </button>
                    </li>
                  )
                })}
              </ul>
            )}
          </div>
        )}
      </div>
    )
  }

  const selectedLinkedFacts = useMemo(() => {
    if (!selectedFact) return []
    const ids = Array.from(adjacencyMap.get(selectedFact.id) ?? [])
    return ids
      .map((id) => activeFacts.find((f) => f.id === id))
      .filter((f): f is FactItem => Boolean(f))
  }, [selectedFact, adjacencyMap, activeFacts])

  const selectedLayer = selectedFact ? normalizeLayer(selectedFact.tang) : ''
  const selectedMeta = selectedLayer ? LAYER_META[selectedLayer] : null
  const selectedOverdue = selectedFact ? isOverdueOpenQuestion(selectedFact, latestChapterNumber) : false

  return (
    <section
      className={compact ? 'vfb-container vfb-container--compact' : 'panel-card vfb-container'}
      aria-label={title}
    >
      <div className="vfb-header">
        <div>
          {compact ? <h3 className="vfb-title-compact">{title} ({filteredFacts.length})</h3> : <h2>{title} ({filteredFacts.length})</h2>}
          {!compact && <p className="panel-desc vfb-subtitle">{subtitle}</p>}
        </div>
        {!compact && isDesktop && activeFacts.length > 0 && (
          <div className="vfb-layout-toggle" role="group" aria-label="Bố cục bảng dữ kiện">
            <button
              type="button"
              className={layoutMode === 'chapters' ? 'vfb-mode-btn active' : 'vfb-mode-btn'}
              onClick={() => setLayoutMode('chapters')}
            >
              Theo chương
            </button>
            <button
              type="button"
              className={layoutMode === 'grid' ? 'vfb-mode-btn active' : 'vfb-mode-btn'}
              onClick={() => setLayoutMode('grid')}
            >
              Lưới gọn
            </button>
          </div>
        )}
      </div>

      <div className="vfb-filter-chips" role="group" aria-label="Lọc nhanh dữ kiện theo tầng">
        <button
          type="button"
          className={layerFilter === 'all' ? 'vfb-chip active' : 'vfb-chip'}
          aria-pressed={layerFilter === 'all'}
          onClick={() => setLayerFilter('all')}
        >
          Tất cả ({counts.all})
        </button>
        <button
          type="button"
          className={layerFilter === 'A' ? 'vfb-chip vfb-chip-a active' : 'vfb-chip vfb-chip-a'}
          aria-pressed={layerFilter === 'A'}
          onClick={() => setLayerFilter('A')}
        >
          📌 Nền A ({counts.A})
        </button>
        <button
          type="button"
          className={layerFilter === 'B' ? 'vfb-chip vfb-chip-b active' : 'vfb-chip vfb-chip-b'}
          aria-pressed={layerFilter === 'B'}
          onClick={() => setLayerFilter('B')}
        >
          ⇄ Biến động B ({counts.B})
        </button>
        <button
          type="button"
          className={layerFilter === 'C' ? 'vfb-chip vfb-chip-c active' : 'vfb-chip vfb-chip-c'}
          aria-pressed={layerFilter === 'C'}
          onClick={() => setLayerFilter('C')}
        >
          ❓ Hố mở C ({counts.C})
        </button>
        <button
          type="button"
          className={layerFilter === 'D' ? 'vfb-chip vfb-chip-d active' : 'vfb-chip vfb-chip-d'}
          aria-pressed={layerFilter === 'D'}
          onClick={() => setLayerFilter('D')}
        >
          🌱 Hạt giống D ({counts.D})
        </button>
        <button
          type="button"
          className={layerFilter === 'linked' ? 'vfb-chip active' : 'vfb-chip'}
          aria-pressed={layerFilter === 'linked'}
          onClick={() => setLayerFilter('linked')}
        >
          🔗 Có liên kết ({counts.linked})
        </button>
        {counts.overdue > 0 && (
          <button
            type="button"
            className={layerFilter === 'overdue' ? 'vfb-chip vfb-chip-overdue active' : 'vfb-chip vfb-chip-overdue'}
            aria-pressed={layerFilter === 'overdue'}
            onClick={() => setLayerFilter('overdue')}
          >
            ⚠ Quá hạn ({counts.overdue})
          </button>
        )}
      </div>

      {filteredFacts.length === 0 ? (
        <p className="panel-desc" style={{ margin: '0.65rem 0 0' }}>
          Không có dữ kiện nào khớp bộ lọc hiện tại.
        </p>
      ) : (
        <div
          ref={boardRef}
          className={
            !isDesktop
              ? 'vfb-board vfb-board--mobile'
              : layoutMode === 'chapters' && !compact
                ? 'vfb-board vfb-board--chapters'
                : 'vfb-board vfb-board--grid'
          }
        >
          {isDesktop && svgEdges.length > 0 && (
            <svg
              className="vfb-svg-overlay"
              width={svgBounds.width || undefined}
              height={svgBounds.height || undefined}
              aria-hidden="true"
            >
              {svgEdges.map((edge) => (
                <g key={edge.key}>
                  <path
                    className="vfb-string-path"
                    d={`M ${edge.x1} ${edge.y1} Q ${edge.cx} ${edge.cy} ${edge.x2} ${edge.y2}`}
                    pathLength={1}
                  />
                  <circle className="vfb-string-pin" cx={edge.x1} cy={edge.y1} r={3.5} />
                  <circle className="vfb-string-pin" cx={edge.x2} cy={edge.y2} r={3.5} />
                </g>
              ))}
            </svg>
          )}

          {isDesktop && layoutMode === 'chapters' && !compact ? (
            groupedByChapter.map(([chapterNum, chapterItems]) => (
              <div key={chapterNum} className="vfb-chapter-col">
                <div className="vfb-chapter-col-head">
                  <strong>Chương {chapterNum}</strong>
                  <span className="vfb-chapter-col-count">{chapterItems.length}</span>
                </div>
                <div className="vfb-chapter-col-cards">
                  {chapterItems.map((fact) => renderCard(fact))}
                </div>
              </div>
            ))
          ) : (
            filteredFacts.map((fact) => renderCard(fact))
          )}
        </div>
      )}

      {selectedFact && (
        <div
          className="entity-drawer-backdrop"
          role="presentation"
          onClick={() => setSelectedFactId(null)}
        >
          <aside
            className="entity-slide-drawer vfb-detail-drawer"
            role="dialog"
            aria-modal="true"
            aria-label={`Chi tiết dữ kiện: ${getFactFullTitle(selectedFact)}`}
            onClick={(e) => e.stopPropagation()}
          >
            <div className="entity-drawer-header">
              <div className="vfb-drawer-title-group">
                <div className="vfb-drawer-badges">
                  <span
                    className={`vfb-drawer-layer-badge ${
                      selectedMeta ? selectedMeta.className : 'vfb-layer-neutral'
                    }${selectedOverdue ? ' vfb-card--overdue' : ''}`}
                  >
                    {selectedMeta ? `${selectedMeta.icon} ${selectedMeta.label}` : 'Dữ kiện truyện'}
                  </span>
                  <span className="badge-tag">
                    Chương {selectedFact.chapter_number}
                    {selectedFact.paragraph_position !== null
                      ? `, đoạn ${selectedFact.paragraph_position}`
                      : ''}
                  </span>
                  {selectedOverdue && (
                    <span className="vfb-pill vfb-pill-overdue">⚠ Im lặng ≥ 20 chương</span>
                  )}
                </div>
                <h3 className="vfb-drawer-full-title">{getFactFullTitle(selectedFact)}</h3>
              </div>
              <button
                type="button"
                className="secondary-button compact-button"
                onClick={() => setSelectedFactId(null)}
              >
                Đóng (Esc)
              </button>
            </div>

            <div className="entity-drawer-body">
              <div className="entity-drawer-section">
                <h4>Nội dung đầy đủ</h4>
                <p className="vfb-drawer-statement">
                  <strong>{selectedFact.subject}</strong> — {selectedFact.relation}
                  {selectedFact.object ? ` — ${selectedFact.object}` : ''}
                </p>
              </div>

              {(selectedFact.truoc || selectedFact.sau) && (
                <div className="entity-drawer-section">
                  <h4>Biến động (Trước → Sau)</h4>
                  <div className="vfb-transition-box">
                    <div className="vfb-transition-step">
                      <span className="vfb-transition-label">Trước</span>
                      <span>{selectedFact.truoc || 'Chưa rõ / trạng thái ban đầu'}</span>
                    </div>
                    <span className="vfb-transition-arrow" aria-hidden="true">
                      →
                    </span>
                    <div className="vfb-transition-step">
                      <span className="vfb-transition-label">Sau</span>
                      <span>{selectedFact.sau || '—'}</span>
                    </div>
                  </div>
                </div>
              )}

              {selectedFact.clue_content?.trim() && (
                <div className="entity-drawer-section">
                  <h4>Câu hỏi mở / Manh mối</h4>
                  <p className="vfb-drawer-clue">{selectedFact.clue_content}</p>
                </div>
              )}

              {selectedFact.ly_do?.trim() && (
                <div className="entity-drawer-section">
                  <h4>Lý do ghi nhận</h4>
                  <p className="muted-text" style={{ margin: 0 }}>
                    {selectedFact.ly_do}
                  </p>
                </div>
              )}

              <div className="entity-drawer-section">
                <div className="vfb-quote-head">
                  <h4>Bằng chứng câu gốc</h4>
                  {selectedFact.quote_text?.trim() && (
                    <button
                      type="button"
                      className="secondary-button compact-button"
                      onClick={() => {
                        onOpenSource(selectedFact.chapter_id, selectedFact.paragraph_id)
                      }}
                    >
                      Xem câu gốc
                    </button>
                  )}
                </div>
                {selectedFact.quote_text?.trim() ? (
                  <blockquote className="network-step-quote" style={{ marginTop: '0.35rem' }}>
                    “{selectedFact.quote_text}”
                  </blockquote>
                ) : (
                  <span className="missing-quote-warning" role="alert">
                    ⚠ Thiếu câu gốc — dữ kiện này chưa có bằng chứng để đối chiếu.
                  </span>
                )}
              </div>

              {selectedLinkedFacts.length > 0 && (
                <div className="entity-drawer-section">
                  <h4>Liên kết ({selectedLinkedFacts.length})</h4>
                  <ul className="vfb-drawer-links-list">
                    {selectedLinkedFacts.map((lf) => {
                      const lfLayer = normalizeLayer(lf.tang)
                      const lfMeta = lfLayer ? LAYER_META[lfLayer] : null
                      return (
                        <li key={lf.id}>
                          <button
                            type="button"
                            className="vfb-drawer-link-btn"
                            onClick={() => setSelectedFactId(lf.id)}
                          >
                            <span aria-hidden="true">{lfMeta ? lfMeta.icon : '•'}</span>
                            <span className="vfb-drawer-link-title">{getFactShortTitle(lf)}</span>
                            <span className="vfb-pill vfb-pill-chapter">Ch.{lf.chapter_number}</span>
                          </button>
                        </li>
                      )
                    })}
                  </ul>
                </div>
              )}

              <div className="vfb-drawer-footer">
                <button
                  type="button"
                  className="secondary-button vfb-reject-btn"
                  disabled={busyAction === `review-${selectedFact.id}`}
                  onClick={() => {
                    const targetId = selectedFact.id
                    setSelectedFactId(null)
                    onReviewFact(targetId, 'rejected')
                  }}
                >
                  Bỏ qua dữ kiện này
                </button>
                <span className="muted-text vfb-reject-hint">
                  Ẩn khỏi sổ chính (có thể khôi phục trong tab Đã bỏ).
                </span>
              </div>
            </div>
          </aside>
        </div>
      )}
    </section>
  )
}
