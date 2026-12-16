import { useCallback, useEffect, useMemo, useRef, useState, type ChangeEvent, type FormEvent, type MouseEvent, type PointerEvent } from 'react'
import {
  createCharacterLocation,
  createLocation,
  fetchChapterDetail,
  fetchTimeline,
  resolveAssetUrl,
  reviewCharacterLocation,
  updateLocation,
  uploadCharacterAvatar,
  type ChapterSummaryItem,
  type LocationItem,
  type ParagraphItem,
  type TimelineCharacterItem,
  type TimelineResponse,
} from '../api/stories'

const LEVEL_LABELS: Record<string, string> = {
  realm: 'Vùng đất',
  country: 'Quốc gia',
  region: 'Khu vực',
  place: 'Nơi chốn',
}

const LIFE_STATUS_LABELS: Record<string, string> = {
  alive: 'Còn sống',
  dead: 'Đã mất',
  missing: 'Mất tích',
}

const AVATAR_COLORS = ['#1d4ed8', '#0f766e', '#7c3aed', '#b45309', '#be123c', '#0369a1']

function getInitials(name: string): string {
  const parts = name.trim().split(/\s+/)
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase()
}

function getAvatarColor(name: string): string {
  let hash = 0
  for (let i = 0; i < name.length; i += 1) {
    hash = (hash * 31 + name.charCodeAt(i)) % AVATAR_COLORS.length
  }
  return AVATAR_COLORS[Math.abs(hash) % AVATAR_COLORS.length]
}

function supports3DStage(): boolean {
  if (typeof window === 'undefined' || typeof CSS === 'undefined' || typeof CSS.supports !== 'function') {
    return false
  }
  return CSS.supports('transform', 'perspective(600px) rotateX(20deg)')
}

interface Timeline2DViewProps {
  storyId: string
  chapters: ChapterSummaryItem[]
  milestoneChapter?: number | null
}

interface SavedTimelineState {
  panX: number
  panY: number
  zoomScale: number
  rotateDeg: number
  tiltDeg: number
  chapterInput?: number
  arcIdInput?: string
  factionFilter: string
  statusFilter: string
  searchText: string
  scrollY: number
}

const savedTimelineByStory = new Map<string, SavedTimelineState>()

export function Timeline2DView({ storyId, chapters, milestoneChapter }: Timeline2DViewProps) {
  const initialSaved = savedTimelineByStory.get(storyId)
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null)
  const [chapterInput, setChapterInput] = useState<number | undefined>(() => initialSaved?.chapterInput)

  useEffect(() => {
    if (milestoneChapter !== undefined) {
      setChapterInput(milestoneChapter ?? undefined)
    }
  }, [milestoneChapter])
  const [arcIdInput, setArcIdInput] = useState<string | undefined>(() => initialSaved?.arcIdInput)
  const [factionFilter, setFactionFilter] = useState(() => initialSaved?.factionFilter ?? '')
  const [statusFilter, setStatusFilter] = useState(() => initialSaved?.statusFilter ?? '')
  const [searchText, setSearchText] = useState(() => initialSaved?.searchText ?? '')
  const [selectedChar, setSelectedChar] = useState<TimelineCharacterItem | null>(null)
  const [selectedLocId, setSelectedLocId] = useState<string | null>(null)
  const [focusedParentLocId, setFocusedParentLocId] = useState<string | null>(null)
  const [editingLocId, setEditingLocId] = useState<string | null>(null)
  const [showAddLocation, setShowAddLocation] = useState(false)
  const [showAddMove, setShowAddMove] = useState(false)
  const [showArcSummary, setShowArcSummary] = useState(false)
  const [is3D, setIs3D] = useState<boolean>(() => supports3DStage())
  const [animateMoves, setAnimateMoves] = useState<boolean>(() => {
    if (typeof window !== 'undefined' && typeof window.matchMedia === 'function') {
      return !window.matchMedia('(prefers-reduced-motion: reduce)').matches
    }
    return true
  })
  const [tiltDeg, setTiltDeg] = useState(() => initialSaved?.tiltDeg ?? 28)
  const [rotateDeg, setRotateDeg] = useState(() => initialSaved?.rotateDeg ?? 0)
  const [zoomScale, setZoomScale] = useState(() => initialSaved?.zoomScale ?? 1)
  const [panX, setPanX] = useState(() => initialSaved?.panX ?? 0)
  const [panY, setPanY] = useState(() => initialSaved?.panY ?? 0)
  const stageViewportRef = useRef<HTMLDivElement | null>(null)
  const mapCanvasRef = useRef<HTMLDivElement | null>(null)
  const rafIdRef = useRef<number | null>(null)
  const is3DRef = useRef(is3D)
  is3DRef.current = is3D
  const viewRef = useRef({
    panX: initialSaved?.panX ?? 0,
    panY: initialSaved?.panY ?? 0,
    zoomScale: initialSaved?.zoomScale ?? 1,
    rotateDeg: initialSaved?.rotateDeg ?? 0,
    tiltDeg: initialSaved?.tiltDeg ?? 28,
  })
  const dragRef = useRef<{
    startX: number
    startY: number
    basePanX: number
    basePanY: number
    baseRot: number
    baseTilt: number
    ctrl: boolean
  } | null>(null)

  const applyCanvasTransform = useCallback(
    (v: { panX: number; panY: number; zoomScale: number; rotateDeg: number; tiltDeg: number }, mode3d: boolean) => {
      const canvas = mapCanvasRef.current
      if (!canvas) return
      canvas.style.transform = mode3d
        ? `translate3d(${v.panX}px, ${v.panY}px, 0) perspective(950px) rotateX(${v.tiltDeg}deg) rotateZ(${v.rotateDeg}deg) scale(${v.zoomScale})`
        : `translate3d(${v.panX}px, ${v.panY}px, 0) rotate(${v.rotateDeg}deg) scale(${v.zoomScale})`
    },
    [],
  )

  // Form thêm địa điểm
  const [newLocName, setNewLocName] = useState('')
  const [newLocLevel, setNewLocLevel] = useState('place')
  const [newLocParent, setNewLocParent] = useState('')
  const [newLocX, setNewLocX] = useState('50')
  const [newLocY, setNewLocY] = useState('50')

  // Form thêm vị trí nhân vật kèm bằng chứng
  const [moveCharId, setMoveCharId] = useState('')
  const [moveLocId, setMoveLocId] = useState('')
  const [moveFromChap, setMoveFromChap] = useState('1')
  const [moveChapterId, setMoveChapterId] = useState('')
  const [moveParagraphs, setMoveParagraphs] = useState<ParagraphItem[]>([])
  const [moveParaId, setMoveParaId] = useState('')
  const [moveQuote, setMoveQuote] = useState('')
  const [moveCertainty, setMoveCertainty] = useState<'confirmed' | 'uncertain'>('confirmed')

  const [busy, setBusy] = useState(false)
  const [err, setErr] = useState<string | null>(null)

  const loadTimeline = useCallback(async () => {
    if (!storyId) return
    setErr(null)
    try {
      const data = await fetchTimeline(storyId, {
        chapter: chapterInput,
        arcId: arcIdInput,
        faction: factionFilter,
        status: statusFilter,
        q: searchText,
      })
      setTimeline(data)
      if (selectedChar) {
        const refreshed = data.characters.find((c) => c.character_id === selectedChar.character_id)
        setSelectedChar(refreshed ?? null)
      }
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Không tải được dòng thời gian.')
    }
  }, [storyId, chapterInput, arcIdInput, factionFilter, statusFilter, searchText, selectedChar])

  useEffect(() => {
    const saved = savedTimelineByStory.get(storyId)
    if (saved) {
      setChapterInput(saved.chapterInput)
      setArcIdInput(saved.arcIdInput)
      setFactionFilter(saved.factionFilter)
      setStatusFilter(saved.statusFilter)
      setSearchText(saved.searchText)
      setPanX(saved.panX)
      setPanY(saved.panY)
      setZoomScale(saved.zoomScale)
      setRotateDeg(saved.rotateDeg)
      setTiltDeg(saved.tiltDeg)
      viewRef.current = {
        panX: saved.panX,
        panY: saved.panY,
        zoomScale: saved.zoomScale,
        rotateDeg: saved.rotateDeg,
        tiltDeg: saved.tiltDeg,
      }
      window.requestAnimationFrame(() => {
        applyCanvasTransform(viewRef.current, is3DRef.current)
        if (saved.scrollY > 0) {
          window.scrollTo({ top: saved.scrollY })
        }
      })
    } else {
      setChapterInput(undefined)
      setArcIdInput(undefined)
      setFactionFilter('')
      setStatusFilter('')
      setSearchText('')
      setPanX(0)
      setPanY(0)
      setZoomScale(1)
      setRotateDeg(0)
      setTiltDeg(28)
      viewRef.current = { panX: 0, panY: 0, zoomScale: 1, rotateDeg: 0, tiltDeg: 28 }
    }
    setSelectedChar(null)
  }, [storyId, applyCanvasTransform])

  useEffect(() => {
    if (!storyId) return
    const prev = savedTimelineByStory.get(storyId)
    savedTimelineByStory.set(storyId, {
      panX,
      panY,
      zoomScale,
      rotateDeg,
      tiltDeg,
      chapterInput,
      arcIdInput,
      factionFilter,
      statusFilter,
      searchText,
      scrollY: prev?.scrollY ?? window.scrollY,
    })
  }, [storyId, panX, panY, zoomScale, rotateDeg, tiltDeg, chapterInput, arcIdInput, factionFilter, statusFilter, searchText])

  useEffect(() => {
    if (!storyId) return
    const onScroll = () => {
      const prev = savedTimelineByStory.get(storyId)
      if (prev) {
        prev.scrollY = window.scrollY
      }
    }
    window.addEventListener('scroll', onScroll, { passive: true })
    return () => window.removeEventListener('scroll', onScroll)
  }, [storyId])

  useEffect(() => {
    if (timeline) {
      applyCanvasTransform(viewRef.current, is3D)
    }
  }, [timeline, is3D, applyCanvasTransform])

  useEffect(() => {
    void loadTimeline()
  }, [storyId, chapterInput, arcIdInput, factionFilter, statusFilter, searchText])

  useEffect(() => {
    if (!storyId || !moveChapterId) {
      setMoveParagraphs([])
      return
    }
    void fetchChapterDetail(storyId, moveChapterId)
      .then((detail) => {
        setMoveParagraphs(detail.paragraphs)
        if (detail.paragraphs[0]) setMoveParaId(detail.paragraphs[0].id)
      })
      .catch(() => setMoveParagraphs([]))
  }, [storyId, moveChapterId])

  const locationById = useMemo(() => {
    const map = new Map<string, LocationItem>()
    for (const loc of timeline?.locations ?? []) {
      map.set(loc.id, loc)
    }
    return map
  }, [timeline])

  const charsByLocation = useMemo(() => {
    const map = new Map<string, TimelineCharacterItem[]>()
    for (const c of timeline?.characters ?? []) {
      if (c.current_location_id) {
        const list = map.get(c.current_location_id) ?? []
        list.push(c)
        map.set(c.current_location_id, list)
      }
    }
    return map
  }, [timeline])

  const unknownChars = useMemo(
    () => (timeline?.characters ?? []).filter((c) => !c.current_location_id),
    [timeline],
  )

  async function handleMapClick(e: MouseEvent<HTMLButtonElement>) {
    if (!editingLocId) return
    const rect = e.currentTarget.getBoundingClientRect()
    const x = Math.max(4, Math.min(96, ((e.clientX - rect.left) / rect.width) * 100))
    const y = Math.max(4, Math.min(96, ((e.clientY - rect.top) / rect.height) * 100))
    setBusy(true)
    try {
      await updateLocation(storyId, editingLocId, { map_x: Number(x.toFixed(1)), map_y: Number(y.toFixed(1)) })
      setEditingLocId(null)
      await loadTimeline()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không cập nhật được tọa độ.')
    } finally {
      setBusy(false)
    }
  }

  async function handleAddLocation(e: FormEvent) {
    e.preventDefault()
    if (!newLocName.trim()) return
    setBusy(true)
    setErr(null)
    try {
      await createLocation(storyId, {
        name: newLocName.trim(),
        level: newLocLevel,
        parent_id: newLocParent || null,
        map_x: Number(newLocX) || 50,
        map_y: Number(newLocY) || 50,
      })
      setNewLocName('')
      setShowAddLocation(false)
      await loadTimeline()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không thêm được địa điểm.')
    } finally {
      setBusy(false)
    }
  }

  async function handleAddMove(e: FormEvent) {
    e.preventDefault()
    if (!moveCharId || !moveLocId || !moveChapterId || !moveParaId || !moveQuote.trim()) return
    setBusy(true)
    setErr(null)
    try {
      await createCharacterLocation(storyId, {
        character_id: moveCharId,
        location_id: moveLocId,
        from_chapter: Number(moveFromChap) || 1,
        certainty: moveCertainty,
        chapter_id: moveChapterId,
        paragraph_id: moveParaId,
        quote_text: moveQuote.trim(),
      })
      setMoveQuote('')
      setShowAddMove(false)
      await loadTimeline()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không lưu được mốc vị trí.')
    } finally {
      setBusy(false)
    }
  }

  async function handleReviewPending(entryId: string, decision: 'approved' | 'rejected') {
    setBusy(true)
    try {
      await reviewCharacterLocation(storyId, entryId, decision)
      await loadTimeline()
    } finally {
      setBusy(false)
    }
  }

  async function handleAvatarUpload(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0]
    if (!file || !selectedChar) return
    setBusy(true)
    setErr(null)
    try {
      await uploadCharacterAvatar(storyId, selectedChar.character_id, file)
      await loadTimeline()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không tải lên được ảnh nhân vật.')
    } finally {
      setBusy(false)
      e.target.value = ''
    }
  }

  function handleStagePointerDown(e: PointerEvent<HTMLDivElement>) {
    if (editingLocId || e.button !== 0) return
    const target = e.target as HTMLElement
    if (target.closest('button')) return
    e.currentTarget.setPointerCapture(e.pointerId)
    mapCanvasRef.current?.classList.add('interacting')
    dragRef.current = {
      startX: e.clientX,
      startY: e.clientY,
      basePanX: viewRef.current.panX,
      basePanY: viewRef.current.panY,
      baseRot: viewRef.current.rotateDeg,
      baseTilt: viewRef.current.tiltDeg,
      ctrl: e.ctrlKey,
    }
  }

  function handleStagePointerMove(e: PointerEvent<HTMLDivElement>) {
    const d = dragRef.current
    if (!d) return
    const dx = e.clientX - d.startX
    const dy = e.clientY - d.startY
    if (d.ctrl || e.ctrlKey) {
      viewRef.current.rotateDeg = Math.max(-60, Math.min(60, d.baseRot + dx * 0.25))
      if (is3DRef.current) {
        viewRef.current.tiltDeg = Math.max(5, Math.min(55, d.baseTilt - dy * 0.2))
      }
    } else {
      viewRef.current.panX = Math.max(-420, Math.min(420, d.basePanX + dx))
      viewRef.current.panY = Math.max(-320, Math.min(320, d.basePanY + dy))
    }
    if (rafIdRef.current === null) {
      rafIdRef.current = requestAnimationFrame(() => {
        rafIdRef.current = null
        applyCanvasTransform(viewRef.current, is3DRef.current)
      })
    }
  }

  function handleStagePointerUp(e: PointerEvent<HTMLDivElement>) {
    if (!dragRef.current) return
    dragRef.current = null
    mapCanvasRef.current?.classList.remove('interacting')
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    setPanX(viewRef.current.panX)
    setPanY(viewRef.current.panY)
    setRotateDeg(viewRef.current.rotateDeg)
    setTiltDeg(viewRef.current.tiltDeg)
  }

  const hasTimeline = timeline !== null
  useEffect(() => {
    const viewport = stageViewportRef.current
    if (!viewport || !hasTimeline) return
    let wheelTimer: number | null = null
    const handleNativeWheel = (e: globalThis.WheelEvent) => {
      e.preventDefault()
      e.stopPropagation()
      const factor = e.deltaMode === 1 ? 16 : 1
      const dy = e.deltaY * factor
      const delta = Math.max(-0.18, Math.min(0.18, -dy * 0.0012))
      if (delta === 0) return
      viewRef.current.zoomScale = Number(Math.max(0.6, Math.min(2.4, viewRef.current.zoomScale + delta)).toFixed(3))
      mapCanvasRef.current?.classList.add('interacting')
      if (rafIdRef.current === null) {
        rafIdRef.current = requestAnimationFrame(() => {
          rafIdRef.current = null
          applyCanvasTransform(viewRef.current, is3DRef.current)
        })
      }
      if (wheelTimer !== null) window.clearTimeout(wheelTimer)
      wheelTimer = window.setTimeout(() => {
        mapCanvasRef.current?.classList.remove('interacting')
        setZoomScale(Number(viewRef.current.zoomScale.toFixed(2)))
      }, 120)
    }
    viewport.addEventListener('wheel', handleNativeWheel, { passive: false })
    return () => {
      viewport.removeEventListener('wheel', handleNativeWheel)
      if (wheelTimer !== null) window.clearTimeout(wheelTimer)
      if (rafIdRef.current !== null) {
        cancelAnimationFrame(rafIdRef.current)
        rafIdRef.current = null
      }
    }
  }, [applyCanvasTransform, hasTimeline])

  if (!timeline) {
    return <section className="panel-card"><p>Đang tải dòng thời gian...</p></section>
  }

  return (
    <section className="panel-card timeline-wrapper">
      <div className="timeline-header">
        <div>
          <h2>Dòng thời gian</h2>
        </div>
        <div className="timeline-actions">
          <button type="button" className="secondary-btn" onClick={() => setIs3D((v) => !v)}>
            {is3D ? 'Bản đồ 2D' : 'Bản đồ 3D'}
          </button>
          <button type="button" className="secondary-btn" onClick={() => setAnimateMoves((v) => !v)}>
            {animateMoves ? 'Tắt chuyển động' : 'Bật chuyển động'}
          </button>
          <button
            type="button"
            className="secondary-btn"
            onClick={() => {
              viewRef.current = { panX: 0, panY: 0, zoomScale: 1, rotateDeg: 0, tiltDeg: 28 }
              setTiltDeg(28)
              setRotateDeg(0)
              setZoomScale(1)
              setPanX(0)
              setPanY(0)
            }}
          >
            Đặt lại góc nhìn
          </button>
          <button type="button" className="secondary-btn" onClick={() => setShowArcSummary((v) => !v)}>
            {showArcSummary ? 'Ẩn tóm tắt phần' : 'Tóm tắt phần'}
          </button>
          <button type="button" className="secondary-btn" onClick={() => setShowAddLocation((v) => !v)}>
            + Địa điểm
          </button>
          <button type="button" className="secondary-btn" onClick={() => setShowAddMove((v) => !v)}>
            + Vị trí
          </button>
        </div>
      </div>

      {err && <div className="error-banner">{err}</div>}

      {/* Thanh chọn phần truyện & thanh trượt chương */}
      <div className="timeline-controls">
        {timeline.arcs.length > 0 && (
          <div className="arc-buttons" role="group" aria-label="Chọn phần truyện">
            {timeline.arcs.map((arc) => (
              <button
                key={arc.id}
                type="button"
                className={timeline.selected_arc_id === arc.id ? 'arc-btn active' : 'arc-btn'}
                onClick={() => {
                  setArcIdInput(arc.id)
                  setChapterInput(arc.end_chapter ?? timeline.max_chapter)
                }}
              >
                {arc.name}
              </button>
            ))}
          </div>
        )}

        <div className="chapter-slider-row">
          <label htmlFor="timeline-chapter-slider">
            <strong>Chương đang xem: {timeline.selected_chapter}</strong>
          </label>
          <input
            id="timeline-chapter-slider"
            type="range"
            min={timeline.min_chapter}
            max={timeline.max_chapter}
            value={timeline.selected_chapter}
            onChange={(e) => setChapterInput(Number(e.target.value))}
          />
          <span className="muted-text">
            (Từ chương {timeline.min_chapter} đến {timeline.max_chapter})
          </span>
        </div>

        <div className="timeline-filters">
          <input
            type="search"
            placeholder="Tìm tên nhân vật..."
            value={searchText}
            onChange={(e) => setSearchText(e.target.value)}
          />
          <select value={factionFilter} onChange={(e) => setFactionFilter(e.target.value)}>
            <option value="">Tất cả phe</option>
            {timeline.factions.map((f) => (
              <option key={f} value={f}>{f}</option>
            ))}
          </select>
          <select value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
            <option value="">Tất cả trạng thái</option>
            <option value="alive">Còn sống</option>
            <option value="dead">Đã mất</option>
            <option value="missing">Mất tích</option>
          </select>
          {editingLocId ? (
            <button type="button" className="secondary-btn" onClick={() => setEditingLocId(null)}>
              Hủy đặt tọa độ
            </button>
          ) : (
            <select
              value=""
              onChange={(e) => setEditingLocId(e.target.value || null)}
              aria-label="Chỉnh tọa độ địa điểm"
            >
              <option value="">Chỉnh tọa độ địa điểm...</option>
              {timeline.locations.map((loc) => (
                <option key={loc.id} value={loc.id}>{loc.name}</option>
              ))}
            </select>
          )}
        </div>
      </div>

      {editingLocId && (
        <p className="hint-banner">
          Đang chọn vị trí mới cho <strong>{locationById.get(editingLocId)?.name}</strong>: bấm vào một điểm bất kỳ trên bản đồ bên dưới.
        </p>
      )}

      {showAddLocation && (
        <form className="inline-form-card" onSubmit={handleAddLocation}>
          <h3>Thêm địa điểm mới</h3>
          <div className="form-grid">
            <input
              placeholder="Tên địa điểm"
              value={newLocName}
              onChange={(e) => setNewLocName(e.target.value)}
              required
            />
            <select value={newLocLevel} onChange={(e) => setNewLocLevel(e.target.value)}>
              <option value="realm">Vùng đất</option>
              <option value="country">Quốc gia</option>
              <option value="region">Khu vực</option>
              <option value="place">Nơi chốn</option>
            </select>
            <select value={newLocParent} onChange={(e) => setNewLocParent(e.target.value)}>
              <option value="">Không có cấp cha</option>
              {timeline.locations.map((loc) => (
                <option key={loc.id} value={loc.id}>{loc.name}</option>
              ))}
            </select>
            <input type="number" min={2} max={98} value={newLocX} onChange={(e) => setNewLocX(e.target.value)} placeholder="Tọa độ ngang (2-98)" />
            <input type="number" min={2} max={98} value={newLocY} onChange={(e) => setNewLocY(e.target.value)} placeholder="Tọa độ dọc (2-98)" />
            <button type="submit" disabled={busy}>Lưu địa điểm</button>
          </div>
        </form>
      )}

      {showAddMove && (
        <form className="inline-form-card" onSubmit={handleAddMove}>
          <h3>Ghi vị trí nhân vật kèm bằng chứng</h3>
          <div className="form-grid">
            <select value={moveCharId} onChange={(e) => setMoveCharId(e.target.value)} required>
              <option value="">Chọn nhân vật</option>
              {timeline.characters.map((c) => (
                <option key={c.character_id} value={c.character_id}>{c.primary_name}</option>
              ))}
            </select>
            <select value={moveLocId} onChange={(e) => setMoveLocId(e.target.value)} required>
              <option value="">Chọn địa điểm</option>
              {timeline.locations.map((l) => (
                <option key={l.id} value={l.id}>{l.name}</option>
              ))}
            </select>
            <input type="number" min={1} value={moveFromChap} onChange={(e) => setMoveFromChap(e.target.value)} placeholder="Từ chương" required />
            <select value={moveCertainty} onChange={(e) => setMoveCertainty(e.target.value as 'confirmed' | 'uncertain')}>
              <option value="confirmed">Chắc chắn</option>
              <option value="uncertain">Chưa chắc (đưa vào chờ duyệt)</option>
            </select>
            <select value={moveChapterId} onChange={(e) => setMoveChapterId(e.target.value)} required>
              <option value="">Chọn chương bằng chứng</option>
              {chapters.map((ch) => (
                <option key={ch.id} value={ch.id}>Chương {ch.number}: {ch.title}</option>
              ))}
            </select>
            <select value={moveParaId} onChange={(e) => setMoveParaId(e.target.value)} required>
              <option value="">Chọn đoạn văn</option>
              {moveParagraphs.map((p) => (
                <option key={p.id} value={p.id}>Đoạn {p.position}: {p.content.slice(0, 48)}...</option>
              ))}
            </select>
          </div>
          <textarea
            rows={2}
            placeholder="Dán câu gốc làm bằng chứng từ đoạn văn trên..."
            value={moveQuote}
            onChange={(e) => setMoveQuote(e.target.value)}
            required
          />
          <button type="submit" disabled={busy}>Lưu mốc vị trí</button>
        </form>
      )}

      {showArcSummary && timeline.arc_summary && (
        <div className="inline-form-card arc-summary-box">
          <h3>
            Tóm tắt {timeline.arc_summary.arc_name} (Chương {timeline.arc_summary.start_chapter}–{timeline.arc_summary.end_chapter})
          </h3>
          <div className="arc-summary-grid">
            <div>
              <strong>Vào địa điểm:</strong>
              {timeline.arc_summary.entered.length > 0 ? (
                <ul>
                  {timeline.arc_summary.entered.map((m, idx) => (
                    <li key={`in-${idx}`}>{m.character_name} → {m.location_name} (Ch.{m.chapter_number})</li>
                  ))}
                </ul>
              ) : (
                <p className="muted-text">Chưa có ghi nhận.</p>
              )}
            </div>
            <div>
              <strong>Rời địa điểm:</strong>
              {timeline.arc_summary.left.length > 0 ? (
                <ul>
                  {timeline.arc_summary.left.map((m, idx) => (
                    <li key={`out-${idx}`}>{m.character_name} rời {m.location_name} (Ch.{m.chapter_number})</li>
                  ))}
                </ul>
              ) : (
                <p className="muted-text">Chưa có ghi nhận.</p>
              )}
            </div>
            <div>
              <strong>Lâu chưa xuất hiện trong phần này:</strong>
              {timeline.arc_summary.absent_characters.length > 0 ? (
                <ul>
                  {timeline.arc_summary.absent_characters.map((name) => (
                    <li key={name}>{name}</li>
                  ))}
                </ul>
              ) : (
                <p className="muted-text">Không có nhân vật vắng mặt.</p>
              )}
            </div>
          </div>
        </div>
      )}

      {/* Bố cục chính: Thanh bên trái (Hồ sơ nhân vật) + Bản đồ 2D/3D */}
      <div className="timeline-workspace">
        <aside className="timeline-sidebar" aria-label="Hồ sơ nhân vật">
          {selectedChar ? (
            <div className="char-profile-card">
              <div className="char-profile-top">
                {selectedChar.avatar_url ? (
                  <img
                    src={resolveAssetUrl(selectedChar.avatar_url)}
                    alt={selectedChar.primary_name}
                    className="char-avatar-lg"
                  />
                ) : (
                  <div
                    className="char-avatar-lg initials"
                    style={{ background: getAvatarColor(selectedChar.primary_name), color: '#ffffff' }}
                  >
                    {getInitials(selectedChar.primary_name)}
                  </div>
                )}
                <div>
                  <h3>{selectedChar.primary_name}</h3>
                  {selectedChar.aliases.length > 0 && (
                    <p className="muted-text">Tên khác: {selectedChar.aliases.join(', ')}</p>
                  )}
                  <span className={`status-pill status-${selectedChar.life_status}`}>
                    {LIFE_STATUS_LABELS[selectedChar.life_status] ?? selectedChar.life_status}
                  </span>
                  {selectedChar.faction && <span className="faction-pill">{selectedChar.faction}</span>}
                </div>
              </div>

              <div className="profile-section">
                <label className="upload-avatar-label">
                  Tải ảnh 2D từ máy (lưu cục bộ):
                  <input type="file" accept=".png,.jpg,.jpeg,.webp" onChange={handleAvatarUpload} disabled={busy} />
                </label>
              </div>

              <div className="profile-section">
                <strong>Địa điểm ở chương {timeline.selected_chapter}:</strong>
                <p>
                  {selectedChar.current_location_name
                    ? `${selectedChar.current_location_name} (từ chương ${selectedChar.from_chapter})`
                    : 'Chưa rõ ở đâu'}
                </p>
              </div>

              {selectedChar.quote_text && (
                <div className="profile-section">
                  <strong>Câu gốc làm bằng chứng (Chương {selectedChar.chapter_number}):</strong>
                  <blockquote className="quote-box">“{selectedChar.quote_text}”</blockquote>
                </div>
              )}

              <div className="profile-section">
                <strong>Điều nhân vật đã biết tới chương {timeline.selected_chapter}:</strong>
                {selectedChar.known_facts.length > 0 ? (
                  <ul>{selectedChar.known_facts.map((f, i) => <li key={i}>{f}</li>)}</ul>
                ) : (
                  <p className="muted-text">Chưa có ghi nhận.</p>
                )}
              </div>

              <div className="profile-section">
                <strong>Manh mối liên quan:</strong>
                {selectedChar.related_clues.length > 0 ? (
                  <ul>{selectedChar.related_clues.map((c, i) => <li key={i}>{c}</li>)}</ul>
                ) : (
                  <p className="muted-text">Chưa có manh mối gắn tên.</p>
                )}
              </div>
            </div>
          ) : (
            <p className="muted-text">
              Bấm vào một nhân vật trên bản đồ hoặc trong mục "Chưa rõ ở đâu" để xem hồ sơ và câu gốc bằng chứng.
            </p>
          )}
        </aside>

        <div className="timeline-map-area">
          {focusedParentLocId && (
            <div style={{ display: 'flex', alignItems: 'center', gap: '0.5rem', marginBottom: '0.5rem' }}>
              <span className="badge-tag">
                Đang phóng vào: {locationById.get(focusedParentLocId)?.name ?? focusedParentLocId}
              </span>
              <button type="button" className="secondary-btn" onClick={() => setFocusedParentLocId(null)}>
                ← Quay ra toàn bản đồ
              </button>
            </div>
          )}
          <div
            ref={stageViewportRef}
            className="map-stage-3d-viewport"
            role="region"
            aria-label="Bản đồ dòng thời gian"
            onPointerDown={handleStagePointerDown}
            onPointerMove={handleStagePointerMove}
            onPointerUp={handleStagePointerUp}
          >
            <div
              ref={mapCanvasRef}
              className={`${editingLocId ? 'map-canvas editing' : 'map-canvas'}${is3D ? ' mode-3d' : ''}${animateMoves ? ' animated' : ''}`}
              style={{
                transform: is3D
                  ? `translate3d(${panX}px, ${panY}px, 0) perspective(950px) rotateX(${tiltDeg}deg) rotateZ(${rotateDeg}deg) scale(${zoomScale})`
                  : `translate3d(${panX}px, ${panY}px, 0) rotate(${rotateDeg}deg) scale(${zoomScale})`,
              }}
            >
              {editingLocId && (
                <button
                  type="button"
                  className="map-edit-overlay"
                  aria-label="Chọn tọa độ mới trên bản đồ"
                  onClick={handleMapClick}
                />
              )}
              {/* Vệt đường đi mờ qua các chương trước theo mốc chương */}
              <svg className="map-trails" viewBox="0 0 100 100" preserveAspectRatio="none">
                {timeline.characters.map((c) => {
                  const trailIds =
                    c.trail_location_ids && c.trail_location_ids.length >= 2
                      ? c.trail_location_ids
                      : c.previous_location_id && c.current_location_id
                        ? [c.previous_location_id, c.current_location_id]
                        : []
                  const pts = trailIds
                    .map((lid) => locationById.get(lid))
                    .filter((loc): loc is NonNullable<typeof loc> => Boolean(loc))
                  if (pts.length < 2) return null
                  return (
                    <polyline
                      key={`trail-${c.character_id}`}
                      fill="none"
                      points={pts.map((p) => `${p.map_x},${p.map_y}`).join(' ')}
                      stroke="#94a3b8"
                      strokeWidth="0.7"
                      strokeDasharray="2 1.5"
                      opacity="0.75"
                    />
                  )
                })}
              </svg>

              {timeline.locations
                .filter((loc) =>
                  focusedParentLocId ? loc.parent_id === focusedParentLocId : true,
                )
                .map((loc) => {
                const charsHere = charsByLocation.get(loc.id) ?? []
                const hasChildren = timeline.locations.some((child) => child.parent_id === loc.id)
                return (
                  <div
                    key={loc.id}
                    className={`map-location-zone${selectedLocId === loc.id ? ' selected' : ''}`}
                    style={{ left: `${loc.map_x}%`, top: `${loc.map_y}%`, borderColor: loc.color }}
                  >
                    <button
                      type="button"
                      className="zone-header zone-header-btn"
                      onClick={() => setSelectedLocId((prev) => (prev === loc.id ? null : loc.id))}
                    >
                      <span className="zone-level">{LEVEL_LABELS[loc.level] ?? loc.level}</span>
                      <strong>{loc.name}</strong>
                    </button>
                    {hasChildren && !focusedParentLocId && (
                      <button
                        type="button"
                        className="secondary-btn"
                        style={{ fontSize: '0.72rem', padding: '0.15rem 0.4rem', marginTop: '0.2rem' }}
                        onClick={(ev) => {
                          ev.stopPropagation()
                          setFocusedParentLocId(loc.id)
                        }}
                      >
                        Phóng vào khu vực
                      </button>
                    )}
                    <div className="zone-tokens">
                      {charsHere.map((c) => (
                        <button
                          key={c.character_id}
                          type="button"
                          className={`char-token status-${c.life_status}${selectedChar?.character_id === c.character_id ? ' selected' : ''}`}
                          style={is3D ? { transform: `rotateX(-${Math.min(28, tiltDeg * 0.6)}deg)` } : undefined}
                          onClick={(ev) => {
                            ev.stopPropagation()
                            setSelectedChar(c)
                          }}
                          title={`${c.primary_name} (${LIFE_STATUS_LABELS[c.life_status] ?? c.life_status})`}
                        >
                          {c.avatar_url ? (
                            <img src={resolveAssetUrl(c.avatar_url)} alt={c.primary_name} className="token-img" />
                          ) : (
                            <span className="token-initials" style={{ background: getAvatarColor(c.primary_name) }}>
                              {getInitials(c.primary_name)}
                            </span>
                          )}
                          <span className="token-name">{c.primary_name}</span>
                        </button>
                      ))}
                    </div>
                  </div>
                )
              })}
            </div>
          </div>

          {selectedLocId && locationById.get(selectedLocId) && (
            <div className="unknown-zone">
              <strong>Đang tại {locationById.get(selectedLocId)?.name}:</strong>{' '}
              {(charsByLocation.get(selectedLocId) ?? []).length > 0
                ? (charsByLocation.get(selectedLocId) ?? []).map((c) => c.primary_name).join(', ')
                : 'Chưa có nhân vật nào ở chương này.'}
            </div>
          )}

          <div className="unknown-zone">
            <h3>Chưa rõ ở đâu ({unknownChars.length})</h3>
            {unknownChars.length === 0 ? (
              <p className="muted-text">Tất cả nhân vật đang lọc đều đã có vị trí có bằng chứng ở chương này.</p>
            ) : (
              <div className="zone-tokens">
                {unknownChars.map((c) => (
                  <button
                    key={c.character_id}
                    type="button"
                    className={`char-token status-${c.life_status}${selectedChar?.character_id === c.character_id ? ' selected' : ''}`}
                    onClick={() => setSelectedChar(c)}
                  >
                    {c.avatar_url ? (
                      <img src={resolveAssetUrl(c.avatar_url)} alt={c.primary_name} className="token-img" />
                    ) : (
                      <span className="token-initials" style={{ background: getAvatarColor(c.primary_name) }}>
                        {getInitials(c.primary_name)}
                      </span>
                    )}
                    <span className="token-name">{c.primary_name}</span>
                  </button>
                ))}
              </div>
            )}
          </div>

          {timeline.pending_locations.length > 0 && (
            <div className="pending-locations-box">
              <h3>Mốc vị trí chưa chắc — chờ duyệt ({timeline.pending_locations.length})</h3>
              {timeline.pending_locations.map((item) => (
                <div key={item.id} className="pending-item">
                  <span>
                    <strong>{item.location_name}</strong> (từ chương {item.from_chapter}) — “{item.quote_text}”
                  </span>
                  <div className="pending-btns">
                    <button type="button" onClick={() => handleReviewPending(item.id, 'approved')}>Duyệt</button>
                    <button type="button" className="secondary-btn" onClick={() => handleReviewPending(item.id, 'rejected')}>Từ chối</button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </section>
  )
}
