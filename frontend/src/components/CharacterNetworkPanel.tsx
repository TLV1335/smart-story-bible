import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type FormEvent,
  type KeyboardEvent,
  type PointerEvent,
} from 'react'
import {
  fetchCharacterNetwork,
  saveNetworkEdgeOverride,
  saveNetworkPositions,
  type CharacterNetworkResponse,
  type NetworkEdgeItem,
} from '../api/stories'

interface CharacterNetworkPanelProps {
  storyId: string
  atChapter?: number | null
}

type RelationCategory = 'all' | 'affection' | 'ally' | 'family' | 'conflict' | 'other'

const CATEGORY_META: Record<Exclude<RelationCategory, 'all'>, { label: string; color: string }> = {
  affection: { label: 'Tình cảm / Thân thiết', color: '#be185d' },
  ally: { label: 'Đồng minh / Bạn bè', color: '#0f766e' },
  family: { label: 'Gia đình / Thầy trò', color: '#1d4ed8' },
  conflict: { label: 'Kẻ thù / Xung đột', color: '#dc2626' },
  other: { label: 'Quan hệ khác', color: '#64748b' },
}

const AFFECTION_KEYWORDS = ['thích', 'yêu', 'thương', 'tri kỷ', 'mến', 'tình', 'thầm']
const ALLY_KEYWORDS = ['đồng minh', 'bạn', 'hợp tác', 'cứu', 'đồng hành', 'tin tưởng', 'giúp']
const FAMILY_KEYWORDS = ['gia đình', 'cha', 'mẹ', 'anh', 'em', 'chị', 'vợ', 'chồng', 'con', 'sư', 'thầy', 'trò', 'đệ', 'họ']
const CONFLICT_KEYWORDS = ['ghét', 'thù', 'địch', 'phản', 'giết', 'nghi ngờ', 'căng thẳng', 'đối đầu', 'hận']

function classifyRelation(text: string): Exclude<RelationCategory, 'all'> {
  const norm = text.toLowerCase()
  if (CONFLICT_KEYWORDS.some((kw) => norm.includes(kw))) return 'conflict'
  if (AFFECTION_KEYWORDS.some((kw) => norm.includes(kw))) return 'affection'
  if (FAMILY_KEYWORDS.some((kw) => norm.includes(kw))) return 'family'
  if (ALLY_KEYWORDS.some((kw) => norm.includes(kw))) return 'ally'
  return 'other'
}

function edgeMatchesCategory(edge: NetworkEdgeItem, category: RelationCategory): boolean {
  if (category === 'all') return true
  const combined = `${edge.short_label ?? ''} ${edge.latest_relation}`
  return classifyRelation(combined) === category
}

function getEdgeKey(edge: NetworkEdgeItem): string {
  return `${edge.source_name}::${edge.target_name}`
}

function truncateLabel(text: string, maxLen = 22): string {
  const clean = text.trim()
  if (clean.length <= maxLen) return clean
  return `${clean.slice(0, maxLen - 1)}…`
}

function shortenSegment(
  x1: number,
  y1: number,
  x2: number,
  y2: number,
  startPad: number,
  endPad: number,
): { x1: number; y1: number; x2: number; y2: number } {
  const dx = x2 - x1
  const dy = y2 - y1
  const len = Math.hypot(dx, dy)
  if (len <= startPad + endPad + 1) return { x1, y1, x2, y2 }
  const ux = dx / len
  const uy = dy / len
  return {
    x1: x1 + ux * startPad,
    y1: y1 + uy * startPad,
    x2: x2 - ux * endPad,
    y2: y2 - uy * endPad,
  }
}

function readBoundedNumber(key: string, min: number, max: number, fallback: number): number {
  try {
    const raw = localStorage.getItem(key)
    if (!raw) return fallback
    const parsed = Number(raw)
    if (!Number.isFinite(parsed)) return fallback
    return Math.max(min, Math.min(max, parsed))
  } catch {
    return fallback
  }
}

export function CharacterNetworkPanel({ storyId, atChapter }: CharacterNetworkPanelProps) {
  const [network, setNetwork] = useState<CharacterNetworkResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const [searchQuery, setSearchQuery] = useState('')
  const [charFilter, setCharFilter] = useState('all')
  const [categoryFilter, setCategoryFilter] = useState<RelationCategory>('all')
  const [includeBackground, setIncludeBackground] = useState(false)
  const [selectedEdgeKey, setSelectedEdgeKey] = useState<string | null>(null)
  const [selectedNodeName, setSelectedNodeName] = useState<string | null>(null)
  const [customPositions, setCustomPositions] = useState<Record<string, { x: number; y: number }>>({})
  const [editingLabel, setEditingLabel] = useState('')
  const [editingDirected, setEditingDirected] = useState(false)
  const [editingDirSource, setEditingDirSource] = useState('')
  const [editingDirTarget, setEditingDirTarget] = useState('')
  const [savingEdge, setSavingEdge] = useState(false)
  const [edgeSaveMsg, setEdgeSaveMsg] = useState<string | null>(null)
  const [layoutNotice, setLayoutNotice] = useState<string | null>(null)

  const [zoomScale, setZoomScale] = useState(1)
  const [pan, setPan] = useState({ x: 0, y: 0 })
  const viewportRef = useRef<HTMLDivElement | null>(null)
  const canvasRef = useRef<HTMLDivElement | null>(null)
  const svgRef = useRef<SVGSVGElement | null>(null)
  const viewRef = useRef({ x: 0, y: 0, scale: 1 })
  const rafRef = useRef<number | null>(null)
  const dragRef = useRef<{ startX: number; startY: number; baseX: number; baseY: number } | null>(null)
  const nodeDragRef = useRef<{
    name: string
    startClientX: number
    startClientY: number
    startX: number
    startY: number
    lastX: number
    lastY: number
    moved: boolean
  } | null>(null)
  const suppressNodeClickRef = useRef(false)

  const applyTransform = useCallback((v: { x: number; y: number; scale: number }) => {
    const el = canvasRef.current
    if (!el) return
    el.style.transform = `translate3d(${v.x}px, ${v.y}px, 0) scale(${v.scale})`
  }, [])

  const applyNetworkData = useCallback((res: CharacterNetworkResponse) => {
    setNetwork(res)
    const saved: Record<string, { x: number; y: number }> = {}
    for (const node of res.nodes) {
      if (typeof node.x === 'number' && typeof node.y === 'number') {
        saved[node.name] = { x: node.x, y: node.y }
      }
    }
    setCustomPositions(saved)
  }, [])

  useEffect(() => {
    if (!storyId) return
    setLoading(true)
    setError(null)
    setSelectedEdgeKey(null)
    setSelectedNodeName(null)
    setCharFilter('all')
    setCategoryFilter('all')
    setSearchQuery('')
    void fetchCharacterNetwork(storyId, atChapter, includeBackground)
      .then(applyNetworkData)
      .catch((e) => setError(e instanceof Error ? e.message : 'Không tải được mạng quan hệ.'))
      .finally(() => setLoading(false))
  }, [storyId, atChapter, includeBackground, applyNetworkData])

  const filteredEdges = useMemo(() => {
    if (!network) return []
    const q = searchQuery.trim().toLowerCase()
    return network.edges.filter((edge) => {
      if (charFilter !== 'all' && edge.source_name !== charFilter && edge.target_name !== charFilter) {
        return false
      }
      if (q && !edge.source_name.toLowerCase().includes(q) && !edge.target_name.toLowerCase().includes(q)) {
        return false
      }
      return edgeMatchesCategory(edge, categoryFilter)
    })
  }, [network, charFilter, searchQuery, categoryFilter])

  const visibleNodes = useMemo(() => {
    if (!network) return []
    const q = searchQuery.trim().toLowerCase()
    const connectedNames = new Set<string>()
    for (const e of filteredEdges) {
      connectedNames.add(e.source_name)
      connectedNames.add(e.target_name)
    }
    const hasFilter = charFilter !== 'all' || categoryFilter !== 'all' || q !== ''
    return network.nodes.filter((n) => {
      if (!hasFilter) return n.neighbors_count > 0 || network.edges.length === 0
      if (connectedNames.has(n.name)) return true
      if (charFilter === n.name) return true
      if (q && n.name.toLowerCase().includes(q)) return true
      return false
    })
  }, [network, filteredEdges, charFilter, categoryFilter, searchQuery])

  const nodePositions = useMemo(() => {
    const map = new Map<string, { x: number; y: number }>()
    if (visibleNodes.length === 0) return map
    const centralIdx = visibleNodes.findIndex((n) => n.is_central)
    const cx = 360
    const cy = 240

    const ringNodes = centralIdx >= 0 ? visibleNodes.filter((_, i) => i !== centralIdx) : visibleNodes
    if (centralIdx >= 0) {
      const centralName = visibleNodes[centralIdx].name
      map.set(centralName, customPositions[centralName] ?? { x: cx, y: cy })
    }

    const total = ringNodes.length
    ringNodes.forEach((n, idx) => {
      if (customPositions[n.name]) {
        map.set(n.name, customPositions[n.name])
        return
      }
      const innerCount = Math.min(8, total)
      const isOuter = idx >= 8
      const ringIdx = isOuter ? idx - 8 : idx
      const ringTotal = isOuter ? Math.max(1, total - 8) : Math.max(1, innerCount)
      const angleOffset = isOuter ? Math.PI / ringTotal : -Math.PI / 2
      const angle = (2 * Math.PI * ringIdx) / ringTotal + angleOffset
      const rx = isOuter ? 295 : total <= 4 ? 175 : 215
      const ry = isOuter ? 195 : total <= 4 ? 130 : 150
      map.set(n.name, {
        x: Math.round((cx + rx * Math.cos(angle)) * 10) / 10,
        y: Math.round((cy + ry * Math.sin(angle)) * 10) / 10,
      })
    })
    return map
  }, [visibleNodes, customPositions])

  const selectedEdge = useMemo(() => {
    if (!selectedEdgeKey) return null
    return filteredEdges.find((e) => getEdgeKey(e) === selectedEdgeKey) ?? null
  }, [filteredEdges, selectedEdgeKey])

  useEffect(() => {
    if (!selectedEdge) return
    setEditingLabel(selectedEdge.short_label || selectedEdge.latest_relation || '')
    setEditingDirected(Boolean(selectedEdge.is_directed))
    setEditingDirSource(selectedEdge.direction_source || selectedEdge.source_name)
    setEditingDirTarget(selectedEdge.direction_target || selectedEdge.target_name)
    setEdgeSaveMsg(null)
  }, [selectedEdge])

  const hasGraph = Boolean(network && filteredEdges.length > 0)

  useEffect(() => {
    const nx = readBoundedNumber('ssb:networkViewX', -360, 360, 0)
    const ny = readBoundedNumber('ssb:networkViewY', -260, 260, 0)
    const ns = readBoundedNumber('ssb:networkViewScale', 0.6, 2.4, 1)
    viewRef.current = { x: nx, y: ny, scale: ns }
    setPan({ x: nx, y: ny })
    setZoomScale(ns)
    applyTransform(viewRef.current)
  }, [applyTransform])

  useEffect(() => {
    const safeX = Number.isFinite(pan.x) ? Math.round(Math.max(-360, Math.min(360, pan.x))) : 0
    const safeY = Number.isFinite(pan.y) ? Math.round(Math.max(-260, Math.min(260, pan.y))) : 0
    const safeScale = Number.isFinite(zoomScale)
      ? Math.round(Math.max(0.6, Math.min(2.4, zoomScale)) * 1000) / 1000
      : 1
    try {
      localStorage.setItem('ssb:networkViewX', String(safeX))
      localStorage.setItem('ssb:networkViewY', String(safeY))
      localStorage.setItem('ssb:networkViewScale', String(safeScale))
    } catch {
      // Bỏ qua
    }
  }, [pan, zoomScale])

  useEffect(() => {
    const viewport = viewportRef.current
    if (!viewport || !hasGraph) return
    let wheelTimer: number | null = null
    const handleNativeWheel = (e: globalThis.WheelEvent) => {
      if (!e.ctrlKey && !e.metaKey) return
      e.preventDefault()
      e.stopPropagation()
      const factor = e.deltaMode === 1 ? 16 : 1
      const dy = e.deltaY * factor
      const delta = Math.max(-0.18, Math.min(0.18, -dy * 0.0012))
      if (delta === 0) return
      viewRef.current.scale = Number(Math.max(0.6, Math.min(2.4, viewRef.current.scale + delta)).toFixed(3))
      canvasRef.current?.classList.add('interacting')
      if (rafRef.current === null) {
        rafRef.current = requestAnimationFrame(() => {
          rafRef.current = null
          applyTransform(viewRef.current)
        })
      }
      if (wheelTimer !== null) window.clearTimeout(wheelTimer)
      wheelTimer = window.setTimeout(() => {
        canvasRef.current?.classList.remove('interacting')
        setZoomScale(Number(viewRef.current.scale.toFixed(2)))
      }, 120)
    }
    viewport.addEventListener('wheel', handleNativeWheel, { passive: false })
    return () => {
      viewport.removeEventListener('wheel', handleNativeWheel)
      if (wheelTimer !== null) window.clearTimeout(wheelTimer)
      if (rafRef.current !== null) {
        cancelAnimationFrame(rafRef.current)
        rafRef.current = null
      }
    }
  }, [applyTransform, hasGraph])

  function handleNodePointerDown(ev: PointerEvent<SVGGElement>, name: string, pos: { x: number; y: number }) {
    if (ev.button !== 0) return
    ev.stopPropagation()
    ev.currentTarget.setPointerCapture(ev.pointerId)
    nodeDragRef.current = {
      name,
      startClientX: ev.clientX,
      startClientY: ev.clientY,
      startX: pos.x,
      startY: pos.y,
      lastX: pos.x,
      lastY: pos.y,
      moved: false,
    }
  }

  function handleNodePointerMove(ev: PointerEvent<SVGGElement>) {
    const d = nodeDragRef.current
    if (!d) return
    const rect = svgRef.current?.getBoundingClientRect()
    if (!rect || rect.width <= 0 || rect.height <= 0) return
    if (Math.hypot(ev.clientX - d.startClientX, ev.clientY - d.startClientY) > 3) {
      d.moved = true
    }
    const nextX = Math.max(36, Math.min(684, Math.round((d.startX + ((ev.clientX - d.startClientX) / rect.width) * 720) * 10) / 10))
    const nextY = Math.max(32, Math.min(448, Math.round((d.startY + ((ev.clientY - d.startClientY) / rect.height) * 480) * 10) / 10))
    d.lastX = nextX
    d.lastY = nextY
    setCustomPositions((prev) => ({ ...prev, [d.name]: { x: nextX, y: nextY } }))
  }

  function handleNodePointerUp(ev: PointerEvent<SVGGElement>) {
    const d = nodeDragRef.current
    if (!d) return
    nodeDragRef.current = null
    if (ev.currentTarget.hasPointerCapture(ev.pointerId)) {
      ev.currentTarget.releasePointerCapture(ev.pointerId)
    }
    if (d.moved) {
      suppressNodeClickRef.current = true
      setLayoutNotice('Đang lưu bố cục...')
      void saveNetworkPositions(storyId, [{ node_name: d.name, x: d.lastX, y: d.lastY }])
        .then(() => setLayoutNotice('Đã lưu bố cục.'))
        .catch(() => setLayoutNotice('Không lưu được bố cục.'))
    }
  }

  async function handleSaveEdgeOverride(ev: FormEvent) {
    ev.preventDefault()
    if (!selectedEdge) return
    setSavingEdge(true)
    setEdgeSaveMsg(null)
    try {
      await saveNetworkEdgeOverride(storyId, {
        source_name: selectedEdge.source_name,
        target_name: selectedEdge.target_name,
        short_label: editingLabel.trim(),
        is_directed: editingDirected,
        direction_source: editingDirected ? editingDirSource : null,
        direction_target: editingDirected ? editingDirTarget : null,
      })
      const refreshed = await fetchCharacterNetwork(storyId, atChapter)
      applyNetworkData(refreshed)
      setEdgeSaveMsg('Đã lưu nhãn quan hệ.')
    } catch (e) {
      setEdgeSaveMsg(e instanceof Error ? e.message : 'Không lưu được nhãn quan hệ.')
    } finally {
      setSavingEdge(false)
    }
  }

  function handlePointerDown(e: PointerEvent<HTMLDivElement>) {
    if (e.button !== 0) return
    const target = e.target as HTMLElement
    if (target.closest('[role="button"]') || target.closest('button')) return
    e.currentTarget.setPointerCapture(e.pointerId)
    canvasRef.current?.classList.add('interacting')
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      baseX: viewRef.current.x,
      baseY: viewRef.current.y,
    }
  }

  function handlePointerMove(e: PointerEvent<HTMLDivElement>) {
    const d = dragRef.current
    if (!d) return
    viewRef.current.x = Math.max(-360, Math.min(360, d.baseX + (e.clientX - d.startX)))
    viewRef.current.y = Math.max(-260, Math.min(260, d.baseY + (e.clientY - d.startY)))
    if (rafRef.current === null) {
      rafRef.current = requestAnimationFrame(() => {
        rafRef.current = null
        applyTransform(viewRef.current)
      })
    }
  }

  function handlePointerUp(e: PointerEvent<HTMLDivElement>) {
    if (!dragRef.current) return
    dragRef.current = null
    canvasRef.current?.classList.remove('interacting')
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    setPan({ x: viewRef.current.x, y: viewRef.current.y })
  }

  function adjustZoom(delta: number) {
    const next = Number(Math.max(0.6, Math.min(2.4, viewRef.current.scale + delta)).toFixed(2))
    viewRef.current.scale = next
    setZoomScale(next)
  }

  function resetView() {
    viewRef.current = { x: 0, y: 0, scale: 1 }
    setPan({ x: 0, y: 0 })
    setZoomScale(1)
  }

  function handleKeyActivate(e: KeyboardEvent<SVGGElement>, action: () => void) {
    if (e.key === 'Enter' || e.key === ' ') {
      e.preventDefault()
      action()
    }
  }

  const hasActiveFilters = searchQuery.trim() !== '' || charFilter !== 'all' || categoryFilter !== 'all'

  return (
    <section className="panel-card">
      <div className="network-header-row">
        <div>
          <h2>Mạng quan hệ nhân vật</h2>
          <p className="panel-desc">
            Đồ thị chỉ hiển thị quan hệ đã duyệt của truyện đang chọn. Kéo chuột để di chuyển, lăn chuột để phóng to/thu nhỏ, bấm vào nhãn hoặc đường nối để xem câu gốc.
          </p>
        </div>
      </div>

      {loading && <p>Đang phân tích mạng quan hệ...</p>}
      {error && <div className="error-banner">{error}</div>}

      {network && (
        <>
          <div className="stats-grid" style={{ marginBottom: '0.85rem' }}>
            <article className="stat-card">
              <span className="stat-label">Nhân vật trung tâm</span>
              <strong className="stat-value" style={{ fontSize: '1.1rem' }}>
                {network.central_character ?? 'Chưa có dữ kiện'}
              </strong>
              <span className="stat-hint">{network.centrality_method}</span>
            </article>
            <article className="stat-card">
              <span className="stat-label">Cặp thay đổi nhiều nhất</span>
              <strong className="stat-value" style={{ fontSize: '1.1rem' }}>
                {network.most_changed_pair ?? 'Chưa có thay đổi'}
              </strong>
              <span className="stat-hint">{network.change_method}</span>
            </article>
          </div>

          <div className="network-toolbar">
            <input
              type="search"
              className="network-search-input"
              placeholder="Tìm tên nhân vật..."
              aria-label="Tìm tên nhân vật"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
            />
            <select
              aria-label="Lọc theo nhân vật"
              value={charFilter}
              onChange={(e) => setCharFilter(e.target.value)}
            >
              <option value="all">Tất cả nhân vật ({network.nodes.length})</option>
              {network.nodes.map((n) => (
                <option key={n.character_id} value={n.name}>
                  {n.name}
                </option>
              ))}
            </select>
            <select
              aria-label="Lọc theo loại quan hệ"
              value={categoryFilter}
              onChange={(e) => setCategoryFilter(e.target.value as RelationCategory)}
            >
              <option value="all">Tất cả loại quan hệ</option>
              {(Object.keys(CATEGORY_META) as Exclude<RelationCategory, 'all'>[]).map((cat) => (
                <option key={cat} value={cat}>
                  {CATEGORY_META[cat].label}
                </option>
              ))}
            </select>
            <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.35rem', fontSize: '0.88rem' }}>
              <input
                type="checkbox"
                checked={includeBackground}
                onChange={(e) => setIncludeBackground(e.target.checked)}
              />
              Hiện nhân vật phụ
            </label>
            {hasActiveFilters && (
              <button
                type="button"
                className="secondary-btn"
                onClick={() => {
                  setSearchQuery('')
                  setCharFilter('all')
                  setCategoryFilter('all')
                }}
              >
                Xóa lọc
              </button>
            )}
            <div className="network-zoom-controls">
              <button type="button" className="secondary-btn" onClick={() => adjustZoom(-0.2)} aria-label="Thu nhỏ đồ thị">
                −
              </button>
              <span className="network-zoom-readout">{Math.round(zoomScale * 100)}%</span>
              <button type="button" className="secondary-btn" onClick={() => adjustZoom(0.2)} aria-label="Phóng to đồ thị">
                +
              </button>
              <button type="button" className="secondary-btn" onClick={resetView}>
                Đặt lại
              </button>
            </div>
          </div>

          {network.edges.length === 0 ? (
            <p className="muted-text">Chưa có dữ kiện quan hệ giữa hai nhân vật nào được duyệt trong truyện này.</p>
          ) : filteredEdges.length === 0 ? (
            <p className="muted-text">Không có mối quan hệ nào khớp bộ lọc hiện tại.</p>
          ) : (
            <div className="network-workspace">
              <div className="network-graph-column">
                <div
                  ref={viewportRef}
                  className="network-graph-viewport"
                  role="region"
                  aria-label="Đồ thị mạng quan hệ nhân vật"
                  onPointerDown={handlePointerDown}
                  onPointerMove={handlePointerMove}
                  onPointerUp={handlePointerUp}
                >
                  <div
                    ref={canvasRef}
                    className="network-graph-canvas"
                    style={{ transform: `translate3d(${pan.x}px, ${pan.y}px, 0) scale(${zoomScale})` }}
                  >
                    <svg ref={svgRef} viewBox="0 0 720 480" className="network-svg" aria-label="Biểu đồ mạng quan hệ nhân vật">
                      <defs>
                        {(Object.keys(CATEGORY_META) as Exclude<RelationCategory, 'all'>[]).map((cat) => (
                          <marker
                            key={cat}
                            id={`arrow-${cat}`}
                            viewBox="0 0 10 10"
                            refX="8"
                            refY="5"
                            markerWidth="6"
                            markerHeight="6"
                            orient="auto-start-reverse"
                          >
                            <path d="M 0 1.5 L 8.5 5 L 0 8.5 z" fill={CATEGORY_META[cat].color} />
                          </marker>
                        ))}
                      </defs>

                      {filteredEdges.map((edge) => {
                        const fromName = edge.is_directed && edge.direction_source ? edge.direction_source : edge.source_name
                        const toName = edge.is_directed && edge.direction_target ? edge.direction_target : edge.target_name
                        const p1 = nodePositions.get(fromName)
                        const p2 = nodePositions.get(toName)
                        if (!p1 || !p2) return null

                        const edgeKey = getEdgeKey(edge)
                        const isSelected = selectedEdgeKey === edgeKey
                        const isNodeHighlighted =
                          selectedNodeName !== null &&
                          (edge.source_name === selectedNodeName || edge.target_name === selectedNodeName)
                        const dimmed = selectedNodeName !== null && !isNodeHighlighted && !isSelected

                        const cat = classifyRelation(`${edge.short_label ?? ''} ${edge.latest_relation}`)
                        const strokeColor = CATEGORY_META[cat].color
                        const fromNode = visibleNodes.find((n) => n.name === fromName)
                        const toNode = visibleNodes.find((n) => n.name === toName)
                        const startPad = fromNode?.is_central ? 24 : 18
                        const endPad = (toNode?.is_central ? 24 : 18) + (edge.is_directed ? 6 : 0)
                        const seg = shortenSegment(p1.x, p1.y, p2.x, p2.y, startPad, endPad)

                        const mx = (p1.x + p2.x) / 2
                        const my = (p1.y + p2.y) / 2
                        const labelText = truncateLabel(edge.short_label || edge.latest_relation, 22)
                        const pillW = Math.max(58, labelText.length * 6.8 + 16)

                        return (
                          <g
                            key={edgeKey}
                            className={`network-edge-group${isSelected ? ' selected' : ''}${dimmed ? ' dimmed' : ''}`}
                            role="button"
                            tabIndex={0}
                            aria-label={`Quan hệ ${fromName} và ${toName}: ${labelText}`}
                            onClick={(ev) => {
                              ev.stopPropagation()
                              setSelectedEdgeKey(edgeKey)
                            }}
                            onKeyDown={(ev) => handleKeyActivate(ev, () => setSelectedEdgeKey(edgeKey))}
                          >
                            {/* Vùng bấm rộng hơn cho dễ click trên đường nối */}
                            <line
                              x1={seg.x1}
                              y1={seg.y1}
                              x2={seg.x2}
                              y2={seg.y2}
                              stroke="transparent"
                              strokeWidth={14}
                            />
                            <line
                              x1={seg.x1}
                              y1={seg.y1}
                              x2={seg.x2}
                              y2={seg.y2}
                              stroke={strokeColor}
                              strokeWidth={isSelected ? 3.2 : edge.is_most_changed ? 2.6 : 1.9}
                              strokeDasharray={edge.change_count > 0 && !isSelected ? '6 3' : undefined}
                              markerEnd={edge.is_directed ? `url(#arrow-${cat})` : undefined}
                            />
                            <rect
                              x={mx - pillW / 2}
                              y={my - 11}
                              width={pillW}
                              height={22}
                              rx={11}
                              className="network-edge-pill"
                              stroke={strokeColor}
                              strokeWidth={isSelected ? 2 : 1.1}
                            />
                            <text x={mx} y={my + 4} textAnchor="middle" className="network-edge-label" fill={strokeColor}>
                              {labelText}
                            </text>
                          </g>
                        )
                      })}

                      {visibleNodes.map((node) => {
                        const pos = nodePositions.get(node.name)
                        if (!pos) return null
                        const radius = node.is_central ? 22 : 16
                        const isSelected = selectedNodeName === node.name
                        return (
                          <g
                            key={node.character_id}
                            className={`network-node-group${isSelected ? ' selected' : ''}`}
                            style={{ cursor: 'grab' }}
                            role="button"
                            tabIndex={0}
                            aria-label={`Nhân vật ${node.name}`}
                            onPointerDown={(ev) => handleNodePointerDown(ev, node.name, pos)}
                            onPointerMove={handleNodePointerMove}
                            onPointerUp={handleNodePointerUp}
                            onClick={(ev) => {
                              ev.stopPropagation()
                              if (suppressNodeClickRef.current) {
                                suppressNodeClickRef.current = false
                                return
                              }
                              setSelectedNodeName((prev) => (prev === node.name ? null : node.name))
                            }}
                            onKeyDown={(ev) =>
                              handleKeyActivate(ev, () =>
                                setSelectedNodeName((prev) => (prev === node.name ? null : node.name)),
                              )
                            }
                          >
                            {node.is_central && (
                              <circle
                                cx={pos.x}
                                cy={pos.y}
                                r={radius + 6}
                                fill="none"
                                stroke="#3b82f6"
                                strokeWidth={1.6}
                                strokeDasharray="4 3"
                              />
                            )}
                            <circle
                              cx={pos.x}
                              cy={pos.y}
                              r={radius}
                              fill={node.is_central ? '#1d4ed8' : '#0f766e'}
                              stroke={isSelected ? '#f59e0b' : '#ffffff'}
                              strokeWidth={isSelected ? 3 : 2}
                            />
                            <text x={pos.x} y={pos.y + 4} textAnchor="middle" className="network-node-initial">
                              {node.name.slice(0, 2).toUpperCase()}
                            </text>
                            <rect
                              x={pos.x - Math.max(41, node.name.length * 4.5 + 10)}
                              y={pos.y + radius + 5}
                              width={Math.max(82, node.name.length * 9 + 20)}
                              height={24}
                              rx={6}
                              className="network-node-name-bg"
                            />
                            <text
                              x={pos.x}
                              y={pos.y + radius + 21}
                              textAnchor="middle"
                              className="network-node-name"
                            >
                              {node.name}
                            </text>
                          </g>
                        )
                      })}
                    </svg>
                  </div>
                </div>

                <div className="network-legend">
                  <span className="legend-dot-item">
                    <span className="legend-dot" style={{ background: '#1d4ed8' }} /> Nhân vật chính
                  </span>
                  {(Object.keys(CATEGORY_META) as Exclude<RelationCategory, 'all'>[]).map((cat) => (
                    <span key={cat} className="legend-dot-item">
                      <span className="legend-line" style={{ background: CATEGORY_META[cat].color }} />
                      {CATEGORY_META[cat].label}
                    </span>
                  ))}
                  <span className="muted-text">Giữ Ctrl + cuộn để phóng to · Kéo nút để chỉnh bố cục</span>
                  {layoutNotice && <span className="badge-tag">{layoutNotice}</span>}
                </div>
              </div>

              <aside className="network-detail-card" aria-label="Chi tiết quan hệ">
                {selectedEdge ? (
                  <>
                    <div className="network-detail-head">
                      <h3>
                        {selectedEdge.is_directed && selectedEdge.direction_source && selectedEdge.direction_target
                          ? `${selectedEdge.direction_source} → ${selectedEdge.direction_target}`
                          : `${selectedEdge.source_name} — ${selectedEdge.target_name}`}
                      </h3>
                      <button
                        type="button"
                        className="secondary-btn"
                        onClick={() => setSelectedEdgeKey(null)}
                      >
                        Đóng
                      </button>
                    </div>
                    <p className="muted-text" style={{ marginTop: 0 }}>
                      Nhãn ngắn: <strong>{selectedEdge.short_label || selectedEdge.latest_relation}</strong> ·{' '}
                      {selectedEdge.fact_count} mốc bằng chứng ({selectedEdge.change_count} lần đổi)
                    </p>
                    <form onSubmit={(ev) => void handleSaveEdgeOverride(ev)} className="network-edge-editor">
                      <label style={{ display: 'block', marginBottom: 6 }}>
                        <span className="muted-text" style={{ fontSize: '0.82rem', display: 'block', marginBottom: 4 }}>
                          Sửa nhãn hiển thị
                        </span>
                        <input
                          type="text"
                          value={editingLabel}
                          onChange={(e) => setEditingLabel(e.target.value)}
                          placeholder="Ví dụ: bạn gái, kẻ thù..."
                          style={{ width: '100%' }}
                        />
                      </label>
                      <div style={{ display: 'flex', gap: 6, flexWrap: 'wrap', alignItems: 'center', marginBottom: 8 }}>
                        <button
                          type="button"
                          className={!editingDirected ? 'primary-btn' : 'secondary-btn'}
                          onClick={() => setEditingDirected(false)}
                        >
                          Hai chiều (—)
                        </button>
                        <button
                          type="button"
                          className={editingDirected ? 'primary-btn' : 'secondary-btn'}
                          onClick={() => setEditingDirected(true)}
                        >
                          Một chiều (→)
                        </button>
                        {editingDirected && (
                          <button
                            type="button"
                            className="secondary-btn"
                            onClick={() => {
                              setEditingDirSource(editingDirTarget)
                              setEditingDirTarget(editingDirSource)
                            }}
                          >
                            ⇄ Đảo chiều ({editingDirSource} → {editingDirTarget})
                          </button>
                        )}
                      </div>
                      <div style={{ display: 'flex', gap: 8, alignItems: 'center' }}>
                        <button type="submit" className="primary-btn" disabled={savingEdge}>
                          {savingEdge ? 'Đang lưu...' : 'Lưu nhãn'}
                        </button>
                        {edgeSaveMsg && <span className="muted-text">{edgeSaveMsg}</span>}
                      </div>
                    </form>
                    <div style={{ marginTop: '0.75rem' }}>
                      <strong>Tầng 2 — Mốc chuyển biến quan trọng</strong>
                      <ul className="network-steps-list">
                        {selectedEdge.steps
                          .filter(
                            (st, i, arr) =>
                              i === 0 || st.relation.toLowerCase() !== arr[i - 1].relation.toLowerCase(),
                          )
                          .slice(0, 5)
                          .map((step, idx) => (
                            <li key={`tier2-${idx}`} className="network-step-item">
                              <div className="network-step-meta">
                                <span className="badge-tag">Chương {step.start_chapter}</span>
                                <strong>{step.relation}</strong>
                              </div>
                            </li>
                          ))}
                      </ul>
                    </div>
                    <details style={{ marginTop: '0.5rem' }}>
                      <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
                        Tầng 3 — Toàn bộ dữ kiện &amp; câu gốc ({selectedEdge.steps.length})
                      </summary>
                      <ul className="network-steps-list" style={{ marginTop: '0.45rem' }}>
                        {selectedEdge.steps.map((step, idx) => (
                          <li key={idx} className="network-step-item">
                            <div className="network-step-meta">
                              <span className="badge-tag">Chương {step.start_chapter}</span>
                              <span>
                                {step.subject_name && step.object_name
                                  ? `${step.subject_name} → ${step.object_name}: `
                                  : ''}
                                <strong>{step.relation}</strong>
                              </span>
                            </div>
                            <blockquote className="network-step-quote">“{step.quote_text}”</blockquote>
                          </li>
                        ))}
                      </ul>
                    </details>
                  </>
                ) : (
                  <div>
                    <h3>Xem chi tiết & câu gốc</h3>
                    <p className="muted-text">
                      Bấm vào một đường nối hoặc nhãn trên đồ thị để xem toàn bộ diễn biến quan hệ theo chương và câu gốc bằng chứng.
                    </p>
                    <ul className="network-edge-quicklist">
                      {filteredEdges.map((edge) => {
                        const key = getEdgeKey(edge)
                        const label = edge.short_label || edge.latest_relation
                        return (
                          <li key={key}>
                            <button
                              type="button"
                              className="network-quick-btn"
                              onClick={() => setSelectedEdgeKey(key)}
                            >
                              <span>
                                <strong>
                                  {edge.is_directed && edge.direction_source && edge.direction_target
                                    ? `${edge.direction_source} → ${edge.direction_target}`
                                    : `${edge.source_name} — ${edge.target_name}`}
                                </strong>
                                : {label}
                              </span>
                              <span className="muted-text">{edge.fact_count} mốc</span>
                            </button>
                          </li>
                        )
                      })}
                    </ul>
                  </div>
                )}
              </aside>
            </div>
          )}
        </>
      )}
    </section>
  )
}
