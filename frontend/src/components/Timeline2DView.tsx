import {
  useCallback,
  useEffect,
  useMemo,
  useRef,
  useState,
  type DragEvent,
  type FormEvent,
  type MouseEvent,
  type PointerEvent,
} from 'react'
import {
  createCharacterLocation,
  createLocation,
  deleteLocation,
  fetchChapterDetail,
  fetchTimeline,
  formatChapterTitle,
  resolveAssetUrl,
  reviewCharacterLocation,
  setCharacterPlacement,
  undoTimeline,
  updateCharacterProfile,
  updateLocation,
  uploadCharacterAvatar,
  type ChapterSummaryItem,
  type LocationItem,
  type ParagraphItem,
  type TimelineCharacterItem,
  type TimelineResponse,
} from '../api/stories'
import { TimelineLocationEditor } from './TimelineLocationEditor'
import { FileDropzone, inspectImageFile, type DropzoneFileEntry } from './FileDropzone'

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
const SAFE_STORY_ID_RE = /^[A-Za-z0-9_-]{1,128}$/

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

function clampCoord(val: number): number {
  return Math.max(4, Math.min(96, Number(val.toFixed(1))))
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
  is3D: boolean
  chapterInput?: number
  arcIdInput?: string
  factionFilter: string
  statusFilter: string
  searchText: string
  scrollY: number
}

const savedTimelineByStory = new Map<string, SavedTimelineState>()

function sanitizeBoundedNumber(raw: unknown, min: number, max: number, fallback: number): number {
  const n = typeof raw === 'number' ? raw : Number(raw)
  if (!Number.isFinite(n)) return fallback
  return Math.round(Math.max(min, Math.min(max, n)) * 100) / 100
}

function sanitizeOptionalChapter(raw: unknown): number | undefined {
  if (raw === undefined || raw === null) return undefined
  const n = typeof raw === 'number' ? raw : Number(raw)
  if (!Number.isFinite(n)) return undefined
  return Math.max(1, Math.min(100000, Math.round(n)))
}

function sanitizeSafeId(raw: unknown): string | undefined {
  if (typeof raw !== 'string') return undefined
  const cleaned = raw.replaceAll(/[^A-Za-z0-9_-]/g, '').slice(0, 80)
  return cleaned || undefined
}

function sanitizeStatusFilter(raw: unknown): string {
  switch (raw) {
    case 'alive':
      return 'alive'
    case 'missing':
      return 'missing'
    case 'dead':
      return 'dead'
    default:
      return ''
  }
}

function readPersistedTimelineState(storyId: string): SavedTimelineState | undefined {
  const inMem = savedTimelineByStory.get(storyId)
  if (inMem) return inMem
  const cleanStoryId = sanitizeSafeId(storyId)
  if (!cleanStoryId || !SAFE_STORY_ID_RE.test(cleanStoryId)) return undefined
  try {
    const raw = localStorage.getItem(`ssb:timelineState:${cleanStoryId}`)
    if (!raw) return undefined
    const parsed = JSON.parse(raw) as Partial<SavedTimelineState>
    return {
      panX: sanitizeBoundedNumber(parsed.panX, -2000, 2000, 0),
      panY: sanitizeBoundedNumber(parsed.panY, -2000, 2000, 0),
      zoomScale: sanitizeBoundedNumber(parsed.zoomScale, 0.4, 3.0, 1),
      rotateDeg: sanitizeBoundedNumber(parsed.rotateDeg, -180, 180, 0),
      tiltDeg: sanitizeBoundedNumber(parsed.tiltDeg, 0, 80, 28),
      is3D: typeof parsed.is3D === 'boolean' ? parsed.is3D === true : supports3DStage() === true,
      chapterInput: sanitizeOptionalChapter(parsed.chapterInput),
      arcIdInput: undefined,
      factionFilter: '',
      statusFilter: sanitizeStatusFilter(parsed.statusFilter),
      searchText: '',
      scrollY: 0,
    }
  } catch {
    return undefined
  }
}

function persistTimelineState(storyId: string, state: SavedTimelineState): void {
  savedTimelineByStory.set(storyId, state)
  const cleanStoryId = sanitizeSafeId(storyId)
  if (!cleanStoryId || !SAFE_STORY_ID_RE.test(cleanStoryId)) return
  const safePayload = {
    panX: sanitizeBoundedNumber(state.panX, -2000, 2000, 0),
    panY: sanitizeBoundedNumber(state.panY, -2000, 2000, 0),
    zoomScale: sanitizeBoundedNumber(state.zoomScale, 0.4, 3.0, 1),
    rotateDeg: sanitizeBoundedNumber(state.rotateDeg, -180, 180, 0),
    tiltDeg: sanitizeBoundedNumber(state.tiltDeg, 0, 80, 28),
    is3D: state.is3D === true,
    chapterInput: sanitizeOptionalChapter(state.chapterInput),
    statusFilter: sanitizeStatusFilter(state.statusFilter),
  }
  try {
    localStorage.setItem(`ssb:timelineState:${cleanStoryId}`, JSON.stringify(safePayload))
  } catch {
    // Bỏ qua nếu trình duyệt chặn lưu trữ
  }
}

export function Timeline2DView({ storyId, chapters, milestoneChapter }: Timeline2DViewProps) {
  const initialSaved = readPersistedTimelineState(storyId)
  const [timeline, setTimeline] = useState<TimelineResponse | null>(null)
  const [chapterInput, setChapterInput] = useState<number | undefined>(() =>
    milestoneChapter ?? initialSaved?.chapterInput,
  )

  useEffect(() => {
    if (milestoneChapter !== undefined && milestoneChapter !== null) {
      setChapterInput(milestoneChapter)
    }
  }, [milestoneChapter])

  const [arcIdInput, setArcIdInput] = useState<string | undefined>(() => initialSaved?.arcIdInput)
  const [factionFilter, setFactionFilter] = useState(() => initialSaved?.factionFilter ?? '')
  const [statusFilter, setStatusFilter] = useState(() => initialSaved?.statusFilter ?? '')
  const [searchText, setSearchText] = useState(() => initialSaved?.searchText ?? '')
  const [selectedChar, setSelectedChar] = useState<TimelineCharacterItem | null>(null)
  const [selectedLocId, setSelectedLocId] = useState<string | null>(null)
  const [editingLocModalId, setEditingLocModalId] = useState<string | null>(null)
  const [focusedParentLocId, setFocusedParentLocId] = useState<string | null>(null)
  const [editingLocId, setEditingLocId] = useState<string | null>(null)
  const [showAddLocation, setShowAddLocation] = useState(false)
  const [showAddMove, setShowAddMove] = useState(false)
  const [showArcSummary, setShowArcSummary] = useState(false)
  const [is3D, setIs3D] = useState<boolean>(() => initialSaved?.is3D ?? supports3DStage())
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

  const [draggedCharId, setDraggedCharId] = useState<string | null>(null)
  const [dropTargetKey, setDropTargetKey] = useState<string | null>(null)

  // Chỉnh hồ sơ nhân vật tại mốc
  const [editCharFaction, setEditCharFaction] = useState('')
  const [editCharStatus, setEditCharStatus] = useState('alive')
  const [avatarEntries, setAvatarEntries] = useState<DropzoneFileEntry[]>([])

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
  const locDragRef = useRef<{
    id: string
    name: string
    element: HTMLElement
    canvasWidth: number
    canvasHeight: number
    startX: number
    startY: number
    pointerX: number
    pointerY: number
    origX: number
    origY: number
    currentX: number
    currentY: number
    moved: boolean
    rafId: number | null
  } | null>(null)
  const dropTargetRef = useRef<string | null>(null)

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
  const [newLocColor, setNewLocColor] = useState('#38bdf8')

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
  const [notice, setNotice] = useState<string | null>(null)

  const syncSelectedFromResponse = useCallback(
    (data: TimelineResponse) => {
      setTimeline(data)
      setSelectedChar((prev) => {
        if (!prev) return null
        return data.characters.find((c) => c.character_id === prev.character_id) ?? null
      })
      setSelectedLocId((prev) => (prev && data.locations.some((l) => l.id === prev) ? prev : null))
      setEditingLocModalId((prev) => (prev && data.locations.some((l) => l.id === prev) ? prev : null))
    },
    [],
  )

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
      syncSelectedFromResponse(data)
    } catch (e) {
      setErr(e instanceof Error ? e.message : 'Không tải được dòng thời gian.')
    }
  }, [storyId, chapterInput, arcIdInput, factionFilter, statusFilter, searchText, syncSelectedFromResponse])

  useEffect(() => {
    const saved = readPersistedTimelineState(storyId)
    if (saved) {
      setChapterInput(milestoneChapter ?? saved.chapterInput)
      setArcIdInput(saved.arcIdInput)
      setFactionFilter(saved.factionFilter)
      setStatusFilter(saved.statusFilter)
      setSearchText(saved.searchText)
      setIs3D(saved.is3D)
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
        applyCanvasTransform(viewRef.current, saved.is3D)
      })
    } else {
      setChapterInput(milestoneChapter ?? undefined)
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
    setSelectedLocId(null)
    setEditingLocModalId(null)
  }, [storyId, applyCanvasTransform, milestoneChapter])

  useEffect(() => {
    if (!storyId) return
    const prev = savedTimelineByStory.get(storyId)
    persistTimelineState(storyId, {
      panX,
      panY,
      zoomScale,
      rotateDeg,
      tiltDeg,
      is3D,
      chapterInput,
      arcIdInput,
      factionFilter,
      statusFilter,
      searchText,
      scrollY: prev?.scrollY ?? 0,
    })
  }, [storyId, panX, panY, zoomScale, rotateDeg, tiltDeg, is3D, chapterInput, arcIdInput, factionFilter, statusFilter, searchText])

  useEffect(() => {
    if (timeline) {
      applyCanvasTransform(viewRef.current, is3D)
    }
  }, [timeline, is3D, applyCanvasTransform])

  useEffect(() => {
    void loadTimeline()
  }, [storyId, chapterInput, arcIdInput, factionFilter, statusFilter, searchText])

  useEffect(() => {
    if (selectedChar) {
      setEditCharFaction(selectedChar.faction)
      setEditCharStatus(selectedChar.life_status || 'alive')
    }
  }, [selectedChar])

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

  const handleUndo = useCallback(async () => {
    if (!storyId || busy || !timeline?.can_undo) return
    setBusy(true)
    setErr(null)
    try {
      const prevLabel = timeline.last_undo_label
      const updated = await undoTimeline(storyId, chapterInput ?? timeline.selected_chapter)
      syncSelectedFromResponse(updated)
      setNotice(prevLabel ? `Đã hoàn tác: ${prevLabel}` : 'Đã hoàn tác thao tác gần nhất.')
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không hoàn tác được thao tác.')
    } finally {
      setBusy(false)
    }
  }, [storyId, busy, timeline, chapterInput, syncSelectedFromResponse])

  useEffect(() => {
    const onKeyDown = (e: globalThis.KeyboardEvent) => {
      if ((e.ctrlKey || e.metaKey) && !e.shiftKey && e.key.toLowerCase() === 'z') {
        const active = document.activeElement
        if (
          active &&
          (active.tagName === 'INPUT' || active.tagName === 'TEXTAREA' || active.tagName === 'SELECT')
        ) {
          return
        }
        if (timeline?.can_undo && !busy) {
          e.preventDefault()
          void handleUndo()
        }
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [handleUndo, timeline?.can_undo, busy])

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

  const parentLocationIds = useMemo(
    () =>
      new Set(
        (timeline?.locations ?? [])
          .map((loc) => loc.parent_id)
          .filter((parentId): parentId is string => Boolean(parentId)),
      ),
    [timeline],
  )

  const visibleLocations = useMemo(
    () =>
      (timeline?.locations ?? []).filter((loc) =>
        focusedParentLocId ? loc.parent_id === focusedParentLocId : true,
      ),
    [timeline, focusedParentLocId],
  )

  async function handleMapClick(e: MouseEvent<HTMLButtonElement>) {
    if (!editingLocId) return
    const rect = e.currentTarget.getBoundingClientRect()
    const x = clampCoord(((e.clientX - rect.left) / rect.width) * 100)
    const y = clampCoord(((e.clientY - rect.top) / rect.height) * 100)
    setBusy(true)
    setErr(null)
    try {
      await updateLocation(storyId, editingLocId, { map_x: x, map_y: y })
      setEditingLocId(null)
      await loadTimeline()
      setNotice('Đã lưu tọa độ mới cho địa điểm.')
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
        color: newLocColor || '#38bdf8',
      })
      setNotice(`Đã thêm địa điểm "${newLocName.trim()}".`)
      setNewLocName('')
      setShowAddLocation(false)
      await loadTimeline()
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không thêm được địa điểm.')
    } finally {
      setBusy(false)
    }
  }

  async function handleSaveLocationEdit(
    locationId: string,
    payload: {
      name: string
      level: string
      parent_id: string | null
      map_x: number
      map_y: number
      color: string
    },
  ) {
    setBusy(true)
    setErr(null)
    try {
      await updateLocation(storyId, locationId, payload)
      setEditingLocModalId(null)
      await loadTimeline()
      setNotice(`Đã cập nhật địa điểm "${payload.name}".`)
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không lưu được địa điểm.')
    } finally {
      setBusy(false)
    }
  }

  async function handleDeleteLocation(locationId: string) {
    if (!timeline) return
    const targetName = locationById.get(locationId)?.name ?? 'địa điểm'
    setBusy(true)
    setErr(null)
    try {
      const updated = await deleteLocation(storyId, locationId, chapterInput ?? timeline.selected_chapter)
      syncSelectedFromResponse(updated)
      setEditingLocModalId(null)
      setNotice(`Đã xóa "${targetName}". Bấm Hoàn tác nếu cần khôi phục.`)
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không xóa được địa điểm.')
    } finally {
      setBusy(false)
    }
  }

  async function handleMoveCharacterToLocation(characterId: string, locationId: string | null) {
    if (!timeline || busy) return
    setBusy(true)
    setErr(null)
    try {
      const updated = await setCharacterPlacement(storyId, {
        character_id: characterId,
        chapter_number: timeline.selected_chapter,
        location_id: locationId,
      })
      syncSelectedFromResponse(updated)
      const chName = updated.characters.find((c) => c.character_id === characterId)?.primary_name ?? 'nhân vật'
      const locName = locationId ? locationById.get(locationId)?.name ?? 'địa điểm' : 'Chưa rõ ở đâu'
      setNotice(`Đã chuyển ${chName} tới "${locName}" ở Chương ${timeline.selected_chapter}.`)
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không cập nhật được vị trí nhân vật.')
    } finally {
      setBusy(false)
      setDraggedCharId(null)
      setDropTarget(null)
    }
  }

  async function handleSaveCharacterProfile(e: FormEvent) {
    e.preventDefault()
    if (!selectedChar || busy) return
    setBusy(true)
    setErr(null)
    try {
      await updateCharacterProfile(storyId, selectedChar.character_id, {
        faction: editCharFaction.trim(),
        life_status: editCharStatus,
      })
      await loadTimeline()
      setNotice(`Đã cập nhật hồ sơ ${selectedChar.primary_name}.`)
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không lưu được hồ sơ nhân vật.')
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
      setNotice('Đã ghi mốc vị trí kèm bằng chứng.')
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

  useEffect(() => {
    setAvatarEntries([])
  }, [selectedChar?.character_id])

  async function handleAvatarUpload() {
    const file = avatarEntries[0]?.file
    if (!file || !selectedChar) return
    setBusy(true)
    setErr(null)
    try {
      await uploadCharacterAvatar(storyId, selectedChar.character_id, file)
      setAvatarEntries([])
      await loadTimeline()
      setNotice(`Đã cập nhật ảnh 2D cho ${selectedChar.primary_name}.`)
    } catch (error) {
      setErr(error instanceof Error ? error.message : 'Không tải lên được ảnh nhân vật.')
    } finally {
      setBusy(false)
    }
  }

  function paintLocationDragFrame(d = locDragRef.current) {
    if (!d) return
    if (d.rafId !== null) cancelAnimationFrame(d.rafId)
    d.rafId = null
    const dx = d.pointerX - d.startX
    const dy = d.pointerY - d.startY
    const zoom = Math.max(0.1, viewRef.current.zoomScale)

    // Chỉ đổi transform của thẻ đang kéo trong khung hình này; không cập nhật
    // state React nên toàn bộ Timeline không phải vẽ lại theo từng lần di chuột.
    const angle = (viewRef.current.rotateDeg * Math.PI) / 180
    const cos = Math.cos(angle)
    const sin = Math.sin(angle)
    const tiltScale = is3DRef.current
      ? Math.max(0.35, Math.cos((viewRef.current.tiltDeg * Math.PI) / 180))
      : 1
    const localDx = (cos * dx + sin * dy) / zoom
    const localDy = (-sin * dx + cos * dy) / (zoom * tiltScale)
    d.currentX = clampCoord(d.origX + (localDx / d.canvasWidth) * 100)
    d.currentY = clampCoord(d.origY + (localDy / d.canvasHeight) * 100)
    d.element.style.transform =
      `translate3d(-50%, -50%, 0) translate3d(${localDx}px, ${localDy}px, 0)`
  }

  function scheduleLocationDragFrame() {
    const d = locDragRef.current
    if (!d || d.rafId !== null) return
    d.rafId = requestAnimationFrame(() => paintLocationDragFrame())
  }

  function clearLocationDragVisual(d: NonNullable<typeof locDragRef.current>) {
    if (d.rafId !== null) cancelAnimationFrame(d.rafId)
    d.rafId = null
    d.element.classList.remove('dragging-loc')
    d.element.style.transform = ''
  }

  function handleLocationPointerDown(e: PointerEvent<HTMLButtonElement>, loc: LocationItem) {
    if (editingLocId || e.button !== 0 || busy) return
    const canvas = mapCanvasRef.current
    const element = e.currentTarget.closest<HTMLElement>('.map-location-zone')
    if (!canvas || !element) return
    e.stopPropagation()
    e.currentTarget.setPointerCapture(e.pointerId)
    locDragRef.current = {
      id: loc.id,
      name: loc.name,
      element,
      canvasWidth: Math.max(1, canvas.offsetWidth),
      canvasHeight: Math.max(1, canvas.offsetHeight),
      startX: e.clientX,
      startY: e.clientY,
      pointerX: e.clientX,
      pointerY: e.clientY,
      origX: loc.map_x,
      origY: loc.map_y,
      currentX: loc.map_x,
      currentY: loc.map_y,
      moved: false,
      rafId: null,
    }
  }

  function handleLocationPointerMove(e: PointerEvent<HTMLButtonElement>) {
    const d = locDragRef.current
    if (!d) return
    d.pointerX = e.clientX
    d.pointerY = e.clientY
    if (!d.moved && Math.hypot(e.clientX - d.startX, e.clientY - d.startY) < 5) return
    if (!d.moved) {
      d.moved = true
      d.element.classList.add('dragging-loc')
      mapCanvasRef.current?.classList.add('interacting')
    }
    scheduleLocationDragFrame()
  }

  function handleLocationPointerCancel(e: PointerEvent<HTMLButtonElement>) {
    const d = locDragRef.current
    locDragRef.current = null
    mapCanvasRef.current?.classList.remove('interacting')
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    if (d) clearLocationDragVisual(d)
  }

  async function handleLocationPointerUp(e: PointerEvent<HTMLButtonElement>, locId: string) {
    const d = locDragRef.current
    locDragRef.current = null
    mapCanvasRef.current?.classList.remove('interacting')
    if (e.currentTarget.hasPointerCapture(e.pointerId)) {
      e.currentTarget.releasePointerCapture(e.pointerId)
    }
    if (!d) return
    d.pointerX = e.clientX
    d.pointerY = e.clientY
    if (d.moved) paintLocationDragFrame(d)
    clearLocationDragVisual(d)
    if (!d.moved) {
      setSelectedLocId((prev) => (prev === locId ? null : locId))
      return
    }
    if (Math.abs(d.currentX - d.origX) < 0.3 && Math.abs(d.currentY - d.origY) < 0.3) {
      return
    }
    // Giữ thẻ ở vị trí đích trong lúc lưu để không bị giật về chỗ cũ.
    d.element.style.left = `${d.currentX}%`
    d.element.style.top = `${d.currentY}%`
    setBusy(true)
    setErr(null)
    try {
      await updateLocation(storyId, d.id, { map_x: d.currentX, map_y: d.currentY })
      await loadTimeline()
      setNotice(`Đã lưu vị trí mới của "${d.name}".`)
    } catch (error) {
      d.element.style.left = `${d.origX}%`
      d.element.style.top = `${d.origY}%`
      setErr(error instanceof Error ? error.message : 'Không lưu được vị trí địa điểm.')
    } finally {
      setBusy(false)
    }
  }

  function setDropTarget(key: string | null) {
    if (dropTargetRef.current === key) return
    dropTargetRef.current = key
    setDropTargetKey(key)
  }

  function handleZoneDragOver(e: DragEvent<HTMLElement>, key: string) {
    if (!draggedCharId && !e.dataTransfer.types.includes('text/plain')) return
    e.preventDefault()
    e.dataTransfer.dropEffect = 'move'
    setDropTarget(key)
  }

  function handleZoneDragLeave(e: DragEvent<HTMLElement>, key: string) {
    const next = e.relatedTarget
    if (next instanceof Node && e.currentTarget.contains(next)) return
    if (dropTargetRef.current === key) setDropTarget(null)
  }

  function handleZoneDrop(e: DragEvent<HTMLElement>, targetLocationId: string | null) {
    e.preventDefault()
    e.stopPropagation()
    const charId = e.dataTransfer.getData('text/plain') || draggedCharId
    setDropTarget(null)
    if (charId) {
      void handleMoveCharacterToLocation(charId, targetLocationId)
    }
  }

  function handleStagePointerDown(e: PointerEvent<HTMLDivElement>) {
    if (editingLocId || e.button !== 0 || locDragRef.current) return
    const target = e.target as HTMLElement
    if (target.closest('button') || target.closest('.map-location-zone')) return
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

  function finishStagePointer(e: PointerEvent<HTMLDivElement>) {
    if (!dragRef.current) return
    dragRef.current = null
    if (rafIdRef.current !== null) {
      cancelAnimationFrame(rafIdRef.current)
      rafIdRef.current = null
    }
    applyCanvasTransform(viewRef.current, is3DRef.current)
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

  const editingLocationObj = editingLocModalId ? locationById.get(editingLocModalId) ?? null : null
  const selectedLocationObj = selectedLocId ? locationById.get(selectedLocId) ?? null : null

  return (
    <section className="panel-card timeline-wrapper">
      <div className="timeline-header">
        <div>
          <h2>Dòng thời gian</h2>
          <p className="muted-text" style={{ margin: '0.2rem 0 0', fontSize: '0.84rem' }}>
            Kéo tiêu đề thẻ để dời địa điểm · Kéo thẻ nhân vật để đưa vào/ra địa điểm tại Chương {timeline.selected_chapter}.
          </p>
        </div>
        <div className="timeline-actions">
          <button
            type="button"
            className="secondary-btn"
            disabled={!timeline.can_undo || busy}
            onClick={() => void handleUndo()}
            title={
              timeline.last_undo_label
                ? `Hoàn tác: ${timeline.last_undo_label} (Ctrl+Z)`
                : 'Chưa có thao tác để hoàn tác'
            }
          >
            Hoàn tác{timeline.undo_count ? ` (${timeline.undo_count})` : ''}
          </button>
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
            + Vị trí có bằng chứng
          </button>
        </div>
      </div>

      {err && <div className="status-banner status-error" role="alert" style={{ marginTop: '0.75rem', marginBottom: 0 }}>{err}</div>}
      {notice && (
        <div className="status-banner status-success" role="status" style={{ marginTop: '0.75rem', marginBottom: 0, display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.5rem' }}>
          <span>{notice}</span>
          <button type="button" className="secondary-btn" onClick={() => setNotice(null)}>Đóng</button>
        </div>
      )}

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
              <option value="">Đặt tọa độ bằng bấm bản đồ...</option>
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
        <form className="inline-form-card" onSubmit={(e) => void handleAddLocation(e)}>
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
            <input type="number" min={2} max={98} step="any" value={newLocX} onChange={(e) => setNewLocX(e.target.value)} placeholder="Tọa độ ngang (2-98)" />
            <input type="number" min={2} max={98} step="any" value={newLocY} onChange={(e) => setNewLocY(e.target.value)} placeholder="Tọa độ dọc (2-98)" />
            <input type="color" aria-label="Chọn màu địa điểm" value={newLocColor} onChange={(e) => setNewLocColor(e.target.value)} />
            <button type="submit" className="primary-button compact-button" disabled={busy}>Lưu địa điểm</button>
          </div>
        </form>
      )}

      {editingLocationObj && (
        <TimelineLocationEditor
          key={editingLocationObj.id}
          location={editingLocationObj}
          allLocations={timeline.locations}
          busy={busy}
          onSave={handleSaveLocationEdit}
          onDelete={handleDeleteLocation}
          onClose={() => setEditingLocModalId(null)}
        />
      )}

      {showAddMove && (
        <form className="inline-form-card" onSubmit={(e) => void handleAddMove(e)}>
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
                <option key={ch.id} value={ch.id}>{formatChapterTitle(ch.number, ch.title)}</option>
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
          <button type="submit" className="primary-button compact-button" disabled={busy}>Lưu mốc vị trí</button>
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

      {/* Bố cục chính: Thanh bên trái (Hồ sơ & chỉnh nhân vật tại mốc) + Bản đồ 2D/3D */}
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
                <label className="timeline-field-label">
                  <span>Vị trí ở Chương {timeline.selected_chapter}:</span>
                  <select
                    aria-label={`Đặt vị trí nhân vật ${selectedChar.primary_name} ở chương ${timeline.selected_chapter}`}
                    value={selectedChar.current_location_id ?? ''}
                    disabled={busy}
                    onChange={(e) => {
                      const val = e.target.value
                      void handleMoveCharacterToLocation(selectedChar.character_id, val || null)
                    }}
                  >
                    <option value="">Chưa rõ ở đâu</option>
                    {timeline.locations.map((loc) => (
                      <option key={loc.id} value={loc.id}>
                        {loc.name}
                      </option>
                    ))}
                  </select>
                </label>
                <p className="muted-text" style={{ margin: '0.3rem 0 0', fontSize: '0.82rem' }}>
                  {selectedChar.current_location_name
                    ? `${selectedChar.current_location_name} (từ chương ${selectedChar.from_chapter}${selectedChar.is_manual ? ' · chỉnh tay' : ''})`
                    : 'Đang ở danh sách Chưa rõ ở đâu'}
                </p>
              </div>

              <form className="profile-section timeline-char-edit-form" onSubmit={(e) => void handleSaveCharacterProfile(e)}>
                <strong>Chỉnh hồ sơ nhân vật</strong>
                <label className="timeline-field-label">
                  <span>Trạng thái</span>
                  <select
                    value={editCharStatus}
                    onChange={(e) => setEditCharStatus(e.target.value)}
                    disabled={busy}
                  >
                    <option value="alive">Còn sống</option>
                    <option value="dead">Đã mất</option>
                    <option value="missing">Mất tích</option>
                  </select>
                </label>
                <label className="timeline-field-label">
                  <span>Phe / Nhóm</span>
                  <input
                    type="text"
                    value={editCharFaction}
                    onChange={(e) => setEditCharFaction(e.target.value)}
                    placeholder="Tên phe hoặc nhóm..."
                    disabled={busy}
                  />
                </label>
                <button type="submit" className="secondary-btn" disabled={busy}>
                  Lưu hồ sơ mốc
                </button>
              </form>

              <div className="profile-section">
                <div className="upload-avatar-label">
                  <span>Tải ảnh 2D từ máy (lưu cục bộ):</span>
                  <FileDropzone
                    ariaLabel={`Chọn ảnh 2D cho ${selectedChar.primary_name}`}
                    accept=".png,.jpg,.jpeg,.webp"
                    allowedExtensions={['.png', '.jpg', '.jpeg', '.webp']}
                    maxBytes={2 * 1024 * 1024}
                    multiple={false}
                    compact
                    helperText="Chỉ nhận 1 ảnh .png, .jpg, .jpeg, .webp · tối đa 2 MB"
                    items={avatarEntries}
                    onItemsChange={setAvatarEntries}
                    inspectFile={inspectImageFile}
                    disabled={busy}
                  />
                  {avatarEntries.length > 0 && (
                    <button
                      type="button"
                      className="primary-button compact-button"
                      disabled={busy}
                      onClick={() => void handleAvatarUpload()}
                    >
                      {busy ? 'Đang tải lên...' : 'Lưu ảnh nhân vật'}
                    </button>
                  )}
                </div>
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
              Bấm vào một nhân vật trên bản đồ hoặc trong mục &quot;Chưa rõ ở đâu&quot; để xem hồ sơ và chỉnh vị trí, trạng thái tại chương này.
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
            onPointerUp={finishStagePointer}
            onPointerCancel={finishStagePointer}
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

              {visibleLocations.map((loc) => {
                const charsHere = charsByLocation.get(loc.id) ?? []
                const hasChildren = parentLocationIds.has(loc.id)
                const isDropTarget = dropTargetKey === loc.id
                return (
                  <div
                    key={loc.id}
                    data-location-id={loc.id}
                    className={`map-location-zone${selectedLocId === loc.id ? ' selected' : ''}${isDropTarget ? ' drop-target-active' : ''}`}
                    style={{ left: `${loc.map_x}%`, top: `${loc.map_y}%`, borderColor: loc.color }}
                    onDragOver={(e) => handleZoneDragOver(e, loc.id)}
                    onDragLeave={(e) => handleZoneDragLeave(e, loc.id)}
                    onDrop={(e) => handleZoneDrop(e, loc.id)}
                  >
                    <div className="zone-header-row">
                      <button
                        type="button"
                        className="zone-header zone-header-btn zone-drag-handle"
                        title="Kéo để đổi vị trí địa điểm, hoặc bấm để chọn"
                        onPointerDown={(e) => handleLocationPointerDown(e, loc)}
                        onPointerMove={handleLocationPointerMove}
                        onPointerUp={(e) => void handleLocationPointerUp(e, loc.id)}
                        onPointerCancel={handleLocationPointerCancel}
                      >
                        <span className="zone-level">{LEVEL_LABELS[loc.level] ?? loc.level}</span>
                        <strong>{loc.name}</strong>
                      </button>
                      <button
                        type="button"
                        className="zone-edit-icon-btn"
                        aria-label={`Sửa địa điểm ${loc.name}`}
                        title={`Sửa / xóa ${loc.name}`}
                        onPointerDown={(e) => e.stopPropagation()}
                        onClick={(e) => {
                          e.stopPropagation()
                          setSelectedLocId(loc.id)
                          setEditingLocModalId((prev) => (prev === loc.id ? null : loc.id))
                        }}
                      >
                        ✎
                      </button>
                    </div>
                    {hasChildren && !focusedParentLocId && (
                      <button
                        type="button"
                        className="secondary-btn"
                        style={{ fontSize: '0.72rem', padding: '0.15rem 0.4rem', marginTop: '0.2rem' }}
                        onPointerDown={(e) => e.stopPropagation()}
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
                          draggable
                          data-character-id={c.character_id}
                          className={`char-token status-${c.life_status}${selectedChar?.character_id === c.character_id ? ' selected' : ''}`}
                          style={is3D ? { transform: `rotateX(-${Math.min(28, tiltDeg * 0.6)}deg)` } : undefined}
                          onPointerDown={(ev) => ev.stopPropagation()}
                          onDragStart={(ev) => {
                            ev.stopPropagation()
                            ev.dataTransfer.setData('text/plain', c.character_id)
                            ev.dataTransfer.effectAllowed = 'move'
                            setDraggedCharId(c.character_id)
                          }}
                          onDragEnd={() => {
                            setDraggedCharId(null)
                            setDropTarget(null)
                          }}
                          onClick={(ev) => {
                            ev.stopPropagation()
                            setSelectedChar(c)
                          }}
                          title={`${c.primary_name} (${LIFE_STATUS_LABELS[c.life_status] ?? c.life_status}) — kéo để chuyển địa điểm`}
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

          {selectedLocationObj && (
            <div className="unknown-zone selected-location-bar">
              <div>
                <strong>Đang chọn địa điểm: {selectedLocationObj.name}</strong>{' '}
                <span className="muted-text">
                  ({(charsByLocation.get(selectedLocationObj.id) ?? []).length} nhân vật · tọa độ {selectedLocationObj.map_x}, {selectedLocationObj.map_y})
                </span>
              </div>
              <div className="button-group">
                <button
                  type="button"
                  className="secondary-btn"
                  disabled={busy}
                  onClick={() => setEditingLocModalId(selectedLocationObj.id)}
                >
                  Sửa / Xóa địa điểm
                </button>
              </div>
            </div>
          )}

          <div
            className={`unknown-zone${dropTargetKey === '__unknown__' ? ' drop-target-active' : ''}`}
            data-drop-zone="unknown"
            onDragOver={(e) => handleZoneDragOver(e, '__unknown__')}
            onDragLeave={(e) => handleZoneDragLeave(e, '__unknown__')}
            onDrop={(e) => handleZoneDrop(e, null)}
          >
            <h3>Chưa rõ ở đâu ({unknownChars.length})</h3>
            {unknownChars.length === 0 ? (
              <p className="muted-text">
                Tất cả nhân vật đang lọc đều đã có vị trí ở chương này. Kéo nhân vật vào đây để gỡ khỏi địa điểm.
              </p>
            ) : (
              <div className="zone-tokens">
                {unknownChars.map((c) => (
                  <button
                    key={c.character_id}
                    type="button"
                    draggable
                    data-character-id={c.character_id}
                    className={`char-token status-${c.life_status}${selectedChar?.character_id === c.character_id ? ' selected' : ''}`}
                    onDragStart={(ev) => {
                      ev.dataTransfer.setData('text/plain', c.character_id)
                      ev.dataTransfer.effectAllowed = 'move'
                      setDraggedCharId(c.character_id)
                    }}
                    onDragEnd={() => {
                      setDraggedCharId(null)
                      setDropTarget(null)
                    }}
                    onClick={() => setSelectedChar(c)}
                    title={`${c.primary_name} — kéo vào một địa điểm để gán vị trí ở Chương ${timeline.selected_chapter}`}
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
