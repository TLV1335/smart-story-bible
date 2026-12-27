import { useEffect, useMemo, useRef, useState, type FormEvent } from 'react'
import {
  createCharacter,
  fetchCharacterNetwork,
  fetchTimeline,
  fetchUnregisteredCharacters,
  resolveAssetUrl,
  updateCharacterAliases,
  type ChapterSummaryItem,
  type CharacterDetailResponse,
  type CharacterNetworkResponse,
  type CharacterSummary,
  type ClueItem,
  type FactItem,
  type NetworkEdgeItem,
  type TimelineCharacterItem,
  type UnregisteredCharacterMention,
} from '../api/stories'
import { CharacterNetworkPanel } from './CharacterNetworkPanel'

type CharacterTier = 'main' | 'supporting' | 'background'
type ChipFilter = 'all' | CharacterTier | 'pinned' | 'review' | 'open-question'
type ProfileTab = 'overview' | 'relations' | 'evidence'
type AppearanceFilter = 'all' | 'seen' | 'not-seen' | 'unknown'

interface CharacterDashboardPanelProps {
  storyId: string
  characters: CharacterSummary[]
  chapters: ChapterSummaryItem[]
  clues: ClueItem[]
  reviewQueue: FactItem[]
  atChapter: number | null
  onAtChapterChange: (chapter: number | null) => void
  detail: CharacterDetailResponse | null
  busyAction: string | null
  onLoadCharacter: (characterId: string, includeDetailFacts?: boolean) => Promise<void> | void
  onClearDetail: () => void
  onCharactersChanged: () => Promise<void> | void
  onOpenChapter: (chapterId: string) => void
  onOpenSource: (chapterId: string, paragraphId: string | null) => void
}

interface CharacterView {
  character: CharacterSummary
  tier: CharacterTier
  pinned: boolean
  timeline?: TimelineCharacterItem
  relations: NetworkEdgeItem[]
  reviewCount: number
  openQuestions: ClueItem[]
  searchText: string
}

const TIER_LABELS: Record<CharacterTier, string> = {
  main: 'Chính',
  supporting: 'Phụ quan trọng',
  background: 'Nền',
}

const LIFE_STATUS_LABELS: Record<string, string> = {
  alive: 'Còn sống',
  dead: 'Đã mất',
  missing: 'Mất tích',
  unknown: 'Chưa rõ trạng thái',
}

const TANG_LABELS: Record<string, string> = {
  A: 'Ổn định',
  B: 'Thay đổi',
  C: 'Câu hỏi mở',
  D: 'Dấu hiệu theo dõi',
}

const CHIPS: Array<{ id: ChipFilter; label: string }> = [
  { id: 'all', label: 'Tất cả' },
  { id: 'main', label: 'Chính' },
  { id: 'supporting', label: 'Phụ quan trọng' },
  { id: 'background', label: 'Nền' },
  { id: 'pinned', label: 'Đã ghim' },
  { id: 'review', label: 'Cần duyệt' },
  { id: 'open-question', label: 'Có câu hỏi mở' },
]

function normalize(value: string | null | undefined): string {
  return (value ?? '')
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/Đ/g, 'D')
    .toLowerCase()
    .trim()
}

function namesOf(character: CharacterSummary): string[] {
  return [character.primary_name, ...character.aliases].filter((name) => name.trim())
}

function nameSet(character: CharacterSummary): Set<string> {
  return new Set(namesOf(character).map(normalize))
}

function shorten(value: string, maxLength: number): string {
  const clean = value.trim().replace(/\s+/g, ' ')
  if (clean.length <= maxLength) return clean
  return `${clean.slice(0, Math.max(1, maxLength - 1)).trimEnd()}…`
}

function relationLabel(edge: NetworkEdgeItem, maxLength = 56): string {
  return shorten(edge.short_label?.trim() || edge.latest_relation || 'Chưa rõ nhãn quan hệ', maxLength)
}

function otherRelationName(edge: NetworkEdgeItem, character: CharacterSummary): string {
  const own = nameSet(character)
  if (own.has(normalize(edge.source_name)) && !own.has(normalize(edge.target_name))) {
    return edge.target_name
  }
  if (own.has(normalize(edge.target_name)) && !own.has(normalize(edge.source_name))) {
    return edge.source_name
  }
  return edge.source_name === character.primary_name ? edge.target_name : edge.source_name
}

function relationLine(edge: NetworkEdgeItem, character: CharacterSummary): string {
  const own = nameSet(character)
  const other = otherRelationName(edge, character)
  const label = relationLabel(edge, 44)
  if (edge.is_directed && edge.direction_source && edge.direction_target) {
    if (own.has(normalize(edge.direction_source))) return `→ ${other}: ${label}`
    if (own.has(normalize(edge.direction_target))) return `← ${other}: ${label}`
    return `${edge.direction_source} → ${edge.direction_target}: ${label}`
  }
  return `— ${other}: ${label}`
}

function relationTitle(edge: NetworkEdgeItem, character: CharacterSummary): string {
  if (edge.is_directed && edge.direction_source && edge.direction_target) {
    return `${edge.direction_source} → ${edge.direction_target}`
  }
  return `${character.primary_name} — ${otherRelationName(edge, character)}`
}

const GENERIC_FACT_RELATIONS = new Set([
  'bien dong',
  'du kien nen',
  'cau hoi mo',
  'manh moi gieo truoc',
  'on dinh',
  'thay doi',
  'dau hieu theo doi',
])

function factProposition(fact: FactItem): string {
  const meaningful = [fact.world_truth, fact.sau, fact.clue_content]
    .map((part) => part?.trim().replace(/\s+/g, ' ') ?? '')
    .find((part) => part.length >= 12)
  if (meaningful) return meaningful
  if (GENERIC_FACT_RELATIONS.has(normalize(fact.relation))) return ''
  return [fact.subject, fact.relation, fact.object].filter((part) => part?.trim()).join(' ')
}

function dedupeFacts(facts: FactItem[]): FactItem[] {
  const seen = new Set<string>()
  return facts.filter((fact) => {
    const text = normalize(factProposition(fact)).replace(/[.!?]+$/g, '').trim()
    if (!text || seen.has(text)) return false
    seen.add(text)
    return true
  })
}

function factMatches(fact: FactItem, words: string[]): boolean {
  const text = normalize(factProposition(fact))
  return words.some((word) => text.includes(normalize(word)))
}

function initials(name: string): string {
  const parts = name.trim().split(/\s+/).filter(Boolean)
  if (parts.length === 0) return '?'
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase()
  return `${parts[0][0]}${parts[parts.length - 1][0]}`.toUpperCase()
}

function appearanceLabel(character: CharacterSummary, cutoff: number): string {
  if (character.first_chapter === null) return 'Chưa rõ lần nhắc đầu'
  if (character.first_chapter > cutoff) return `Chưa được nhắc tính đến chương ${cutoff}`
  if (character.last_chapter !== null && character.last_chapter <= cutoff) {
    return character.first_chapter === character.last_chapter
      ? `Được nhắc ở chương ${character.first_chapter}`
      : `Nhắc đầu Ch. ${character.first_chapter} · gần nhất Ch. ${character.last_chapter}`
  }
  return `Nhắc đầu Ch. ${character.first_chapter} · đã xuất hiện tính đến Ch. ${cutoff}`
}

function localPreferenceKey(storyId: string): string {
  const safeStoryId = storyId.replaceAll(/[^A-Za-z0-9_-]/g, '').slice(0, 128)
  return `ssb:character-dashboard:${safeStoryId || 'story'}`
}

function loadLocalPreferences(storyId: string): {
  pinnedIds: string[]
  tierOverrides: Record<string, CharacterTier>
} {
  try {
    const raw = localStorage.getItem(localPreferenceKey(storyId))
    if (!raw) return { pinnedIds: [], tierOverrides: {} }
    const parsed = JSON.parse(raw) as {
      pinnedIds?: unknown
      tierOverrides?: Record<string, unknown>
    }
    const pinnedIds = Array.isArray(parsed.pinnedIds)
      ? parsed.pinnedIds.filter((id): id is string => typeof id === 'string')
      : []
    const tierOverrides: Record<string, CharacterTier> = {}
    for (const [id, tier] of Object.entries(parsed.tierOverrides ?? {})) {
      if (tier === 'main' || tier === 'supporting' || tier === 'background') {
        tierOverrides[id] = tier
      }
    }
    return { pinnedIds, tierOverrides }
  } catch {
    return { pinnedIds: [], tierOverrides: {} }
  }
}

export function CharacterDashboardPanel({
  storyId,
  characters,
  chapters,
  clues,
  reviewQueue,
  atChapter,
  onAtChapterChange,
  detail,
  busyAction,
  onLoadCharacter,
  onClearDetail,
  onCharactersChanged,
  onOpenChapter,
  onOpenSource,
}: CharacterDashboardPanelProps) {
  const maxChapter = useMemo(
    () => chapters.reduce((max, chapter) => Math.max(max, chapter.number), 0),
    [chapters],
  )
  const cutoff = atChapter ?? Math.max(1, maxChapter)

  const [network, setNetwork] = useState<CharacterNetworkResponse | null>(null)
  const [timelineCharacters, setTimelineCharacters] = useState<TimelineCharacterItem[]>([])
  const [auxLoading, setAuxLoading] = useState(false)
  const [auxError, setAuxError] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [chip, setChip] = useState<ChipFilter>('all')
  const [statusFilter, setStatusFilter] = useState('all')
  const [locationFilter, setLocationFilter] = useState('all')
  const [appearanceFilter, setAppearanceFilter] = useState<AppearanceFilter>('all')
  const [relationWithFilter, setRelationWithFilter] = useState('all')
  const [backgroundOpen, setBackgroundOpen] = useState(false)
  const [graphOpen, setGraphOpen] = useState(false)
  const [quickId, setQuickId] = useState<string | null>(null)
  const [profileId, setProfileId] = useState<string | null>(null)
  const [profileTab, setProfileTab] = useState<ProfileTab>('overview')
  const [includeDetailFacts, setIncludeDetailFacts] = useState(false)
  const [evidenceOpenFactId, setEvidenceOpenFactId] = useState<string | null>(null)
  const [backlinkFilter, setBacklinkFilter] = useState<'all' | 'present' | 'mentioned_only'>('all')
  const [newCharName, setNewCharName] = useState('')
  const [newCharAliases, setNewCharAliases] = useState('')
  const [aliasInput, setAliasInput] = useState('')
  const [localBusy, setLocalBusy] = useState<string | null>(null)
  const [localError, setLocalError] = useState<string | null>(null)
  const [unregisteredMentions, setUnregisteredMentions] = useState<UnregisteredCharacterMention[]>([])
  const [pinnedIds, setPinnedIds] = useState<string[]>(() => loadLocalPreferences(storyId).pinnedIds)
  const [tierOverrides, setTierOverrides] = useState<Record<string, CharacterTier>>(
    () => loadLocalPreferences(storyId).tierOverrides,
  )
  const dashboardScrollRef = useRef(0)

  useEffect(() => {
    try {
      localStorage.setItem(
        localPreferenceKey(storyId),
        JSON.stringify({ pinnedIds, tierOverrides }),
      )
    } catch {
      // Ghim/phân nhóm chỉ là tiện ích trên máy này; chặn lưu không làm hỏng trang.
    }
  }, [pinnedIds, storyId, tierOverrides])

  useEffect(() => {
    let cancelled = false
    void fetchUnregisteredCharacters(storyId)
      .then((items) => {
        if (!cancelled) setUnregisteredMentions(items)
      })
      .catch(() => {
        if (!cancelled) setUnregisteredMentions([])
      })
    return () => {
      cancelled = true
    }
  }, [storyId, characters.length])

  async function handleQuickCreateFromMention(name: string) {
    if (localBusy) return
    setLocalBusy(`quick-create-${name}`)
    setLocalError(null)
    try {
      await createCharacter(storyId, name, [])
      setUnregisteredMentions((prev) => prev.filter((item) => item.name !== name))
      await onCharactersChanged()
    } catch (err) {
      setLocalError(err instanceof Error ? err.message : `Không tạo được hồ sơ cho ${name}.`)
    } finally {
      setLocalBusy(null)
    }
  }

  useEffect(() => {
    let cancelled = false
    setAuxLoading(true)
    setAuxError(null)
    const timer = window.setTimeout(() => {
      const timelineRequest =
        maxChapter > 0
          ? fetchTimeline(storyId, { chapter: cutoff }).then((res) => res.characters)
          : Promise.resolve<TimelineCharacterItem[]>([])
      void Promise.allSettled([
        fetchCharacterNetwork(storyId, atChapter, true),
        timelineRequest,
      ]).then(([networkResult, timelineResult]) => {
        if (cancelled) return
        const errors: string[] = []
        if (networkResult.status === 'fulfilled') setNetwork(networkResult.value)
        else {
          setNetwork(null)
          errors.push('Chưa tải được quan hệ đã duyệt.')
        }
        if (timelineResult.status === 'fulfilled') {
          setTimelineCharacters(timelineResult.value)
        } else {
          setTimelineCharacters([])
          errors.push('Chưa tải được trạng thái/nơi ở tại mốc chương.')
        }
        setAuxError(errors.length > 0 ? errors.join(' ') : null)
        setAuxLoading(false)
      })
    }, 250)
    return () => {
      cancelled = true
      window.clearTimeout(timer)
    }
  }, [atChapter, cutoff, maxChapter, storyId])

  useEffect(() => {
    if (detail) setAliasInput(detail.aliases.join(', '))
  }, [detail])

  useEffect(() => {
    if (chip === 'background' || searchQuery.trim()) setBackgroundOpen(true)
  }, [chip, searchQuery])

  useEffect(() => {
    if (!quickId || profileId) return
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === 'Escape') {
        setQuickId(null)
        onClearDetail()
      }
    }
    window.addEventListener('keydown', onKeyDown)
    return () => window.removeEventListener('keydown', onKeyDown)
  }, [onClearDetail, profileId, quickId])

  const openQuestionClues = useMemo(
    () =>
      clues.filter(
        (clue) =>
          clue.tang === 'C' &&
          clue.status === 'pending' &&
          (clue.planted_chapter === null || clue.planted_chapter <= cutoff),
      ),
    [clues, cutoff],
  )

  const pendingReviewFacts = useMemo(
    () => reviewQueue.filter((fact) => fact.chapter_number <= cutoff),
    [cutoff, reviewQueue],
  )

  const views = useMemo<CharacterView[]>(() => {
    const nodeById = new Map((network?.nodes ?? []).map((node) => [node.character_id, node]))
    const nodeByName = new Map(
      (network?.nodes ?? []).map((node) => [normalize(node.name), node]),
    )
    const timelineById = new Map(timelineCharacters.map((item) => [item.character_id, item]))
    const timelineByName = new Map(
      timelineCharacters.map((item) => [normalize(item.primary_name), item]),
    )

    return characters.map((character) => {
      const ownNames = nameSet(character)
      const node =
        nodeById.get(character.id) ??
        namesOf(character)
          .map((name) => nodeByName.get(normalize(name)))
          .find(Boolean)
      const timeline =
        timelineById.get(character.id) ??
        namesOf(character)
          .map((name) => timelineByName.get(normalize(name)))
          .find(Boolean)
      const relations = (network?.edges ?? []).filter((edge) => {
        const sourceOwn = ownNames.has(normalize(edge.source_name))
        const targetOwn = ownNames.has(normalize(edge.target_name))
        return sourceOwn !== targetOwn
      })
      const derivedTier: CharacterTier =
        character.is_suspect || character.total_mentions === 0
          ? 'background'
          : node?.is_central || (node && !node.is_background && (node.neighbors_count >= 2 || node.fact_count >= 4))
            ? 'main'
            : node?.is_background
              ? 'background'
              : relations.length > 0 || character.total_mentions > 0
                ? 'supporting'
                : 'background'
      const reviewCount = pendingReviewFacts.filter(
        (fact) => ownNames.has(normalize(fact.subject)) || ownNames.has(normalize(fact.object)),
      ).length
      const openQuestions = openQuestionClues.filter((clue) => {
        const haystack = normalize(`${clue.content} ${clue.thread_name ?? ''}`)
        return namesOf(character).some((name) => {
          const needle = normalize(name)
          return needle.length >= 2 && haystack.includes(needle)
        })
      })
      const searchText = normalize(
        [
          character.primary_name,
          ...character.aliases,
          timeline?.faction,
          timeline?.current_location_name,
          timeline?.life_status ? LIFE_STATUS_LABELS[timeline.life_status] : '',
          ...relations.flatMap((edge) => [
            edge.source_name,
            edge.target_name,
            edge.short_label,
            edge.latest_relation,
          ]),
        ]
          .filter(Boolean)
          .join(' '),
      )
      return {
        character,
        tier: tierOverrides[character.id] ?? derivedTier,
        pinned: pinnedIds.includes(character.id),
        timeline,
        relations,
        reviewCount,
        openQuestions,
        searchText,
      }
    })
  }, [
    characters,
    network,
    openQuestionClues,
    pendingReviewFacts,
    pinnedIds,
    tierOverrides,
    timelineCharacters,
  ])

  const statusOptions = useMemo(
    () =>
      Array.from(
        new Set(views.map((view) => view.timeline?.life_status).filter(Boolean) as string[]),
      ).sort(),
    [views],
  )
  const locationOptions = useMemo(
    () =>
      Array.from(
        new Set(
          views
            .map((view) => view.timeline?.current_location_name)
            .filter(Boolean) as string[],
        ),
      ).sort((a, b) => a.localeCompare(b, 'vi')),
    [views],
  )
  const relationOptions = useMemo(
    () =>
      Array.from(
        new Set(
          views.flatMap((view) =>
            view.relations.map((edge) => otherRelationName(edge, view.character)),
          ),
        ),
      ).sort((a, b) => a.localeCompare(b, 'vi')),
    [views],
  )

  const filteredViews = useMemo(() => {
    const query = normalize(searchQuery)
    return views
      .filter((view) => {
        const { character } = view
        if (
          appearanceFilter !== 'not-seen' &&
          character.first_chapter !== null &&
          character.first_chapter > cutoff
        ) {
          return false
        }
        if (query && !view.searchText.includes(query)) return false
        if (chip === 'pinned' && !view.pinned) return false
        if (
          (chip === 'main' || chip === 'supporting' || chip === 'background') &&
          view.tier !== chip
        ) {
          return false
        }
        if (chip === 'review' && view.reviewCount === 0 && !character.is_suspect) return false
        if (chip === 'open-question' && view.openQuestions.length === 0) return false
        if (statusFilter !== 'all' && view.timeline?.life_status !== statusFilter) return false
        if (locationFilter === '__unknown__' && view.timeline?.current_location_name) return false
        if (
          locationFilter !== 'all' &&
          locationFilter !== '__unknown__' &&
          view.timeline?.current_location_name !== locationFilter
        ) {
          return false
        }
        if (appearanceFilter === 'seen' && (character.first_chapter === null || character.first_chapter > cutoff)) {
          return false
        }
        if (appearanceFilter === 'not-seen' && (character.first_chapter === null || character.first_chapter <= cutoff)) {
          return false
        }
        if (appearanceFilter === 'unknown' && character.first_chapter !== null) return false
        if (
          relationWithFilter !== 'all' &&
          !view.relations.some(
            (edge) => otherRelationName(edge, character) === relationWithFilter,
          )
        ) {
          return false
        }
        return true
      })
      .sort((a, b) => {
        if (a.pinned !== b.pinned) return a.pinned ? -1 : 1
        return a.character.primary_name.localeCompare(b.character.primary_name, 'vi')
      })
  }, [
    appearanceFilter,
    chip,
    cutoff,
    locationFilter,
    relationWithFilter,
    searchQuery,
    statusFilter,
    views,
  ])

  const groupedViews: Record<CharacterTier, CharacterView[]> = {
    main: filteredViews.filter((view) => view.tier === 'main'),
    supporting: filteredViews.filter((view) => view.tier === 'supporting'),
    background: filteredViews.filter((view) => view.tier === 'background'),
  }
  const visibleAtCutoff = views.filter(
    (view) => view.character.first_chapter !== null && view.character.first_chapter <= cutoff,
  ).length
  const suspectCount = characters.filter((character) => character.is_suspect).length
  const unknownFirstChapterCount = views.filter(
    (view) => view.character.first_chapter === null,
  ).length
  const hasActiveFilter =
    searchQuery.trim() !== '' ||
    chip !== 'all' ||
    statusFilter !== 'all' ||
    locationFilter !== 'all' ||
    appearanceFilter !== 'all' ||
    relationWithFilter !== 'all'

  const quickView = views.find((view) => view.character.id === quickId) ?? null
  const profileView = views.find((view) => view.character.id === profileId) ?? null
  const profileCharacter: CharacterSummary | null =
    profileView?.character ??
    (detail && detail.id === profileId
      ? {
          id: detail.id,
          primary_name: detail.primary_name,
          aliases: detail.aliases,
          total_mentions: detail.total_mentions,
          first_chapter: detail.first_chapter,
          last_chapter: detail.last_chapter,
        }
      : null)
  const selectedDetail = detail && (detail.id === quickId || detail.id === profileId) ? detail : null

  function scrollWorkspaceTo(top: number) {
    window.requestAnimationFrame(() => {
      const workspace = document.querySelector<HTMLElement>('.story-workspace')
      if (workspace) workspace.scrollTo({ top })
      else window.scrollTo({ top })
    })
  }

  function selectQuick(characterId: string) {
    setQuickId(characterId)
    void onLoadCharacter(characterId, includeDetailFacts)
  }

  function openProfile(characterId: string) {
    const workspace = document.querySelector<HTMLElement>('.story-workspace')
    dashboardScrollRef.current = workspace?.scrollTop ?? window.scrollY
    setQuickId(characterId)
    setProfileId(characterId)
    setProfileTab('overview')
    setEvidenceOpenFactId(null)
    if (!detail || detail.id !== characterId) {
      void onLoadCharacter(characterId, includeDetailFacts)
    }
    scrollWorkspaceTo(0)
  }

  function closeProfile() {
    setProfileId(null)
    setProfileTab('overview')
    scrollWorkspaceTo(dashboardScrollRef.current)
  }

  function togglePinned(characterId: string) {
    setPinnedIds((prev) =>
      prev.includes(characterId)
        ? prev.filter((id) => id !== characterId)
        : [...prev, characterId],
    )
  }

  function resetFilters() {
    setSearchQuery('')
    setChip('all')
    setStatusFilter('all')
    setLocationFilter('all')
    setAppearanceFilter('all')
    setRelationWithFilter('all')
  }

  async function handleCreateCharacter(event: FormEvent) {
    event.preventDefault()
    if (!newCharName.trim() || localBusy) return
    setLocalBusy('create-character')
    setLocalError(null)
    try {
      const created = await createCharacter(
        storyId,
        newCharName.trim(),
        newCharAliases.split(',').map((alias) => alias.trim()).filter(Boolean),
      )
      setNewCharName('')
      setNewCharAliases('')
      await onCharactersChanged()
      openProfile(created.id)
    } catch (error) {
      setLocalError(error instanceof Error ? error.message : 'Không thêm được nhân vật.')
    } finally {
      setLocalBusy(null)
    }
  }

  async function handleSaveAliases(event: FormEvent) {
    event.preventDefault()
    if (!selectedDetail || localBusy) return
    setLocalBusy('save-aliases')
    setLocalError(null)
    try {
      await updateCharacterAliases(
        storyId,
        selectedDetail.id,
        aliasInput.split(',').map((alias) => alias.trim()).filter(Boolean),
      )
      await onCharactersChanged()
      await onLoadCharacter(selectedDetail.id, includeDetailFacts)
    } catch (error) {
      setLocalError(error instanceof Error ? error.message : 'Không cập nhật được tên gọi khác.')
    } finally {
      setLocalBusy(null)
    }
  }

  async function handleToggleDetailFacts(next: boolean) {
    setIncludeDetailFacts(next)
    if (profileId) await onLoadCharacter(profileId, next)
  }

  function openEvidence(factId: string) {
    setEvidenceOpenFactId(factId)
    setProfileTab('evidence')
  }

  function renderAvatar(view: CharacterView | null, character: CharacterSummary, large = false) {
    const avatarUrl = view?.timeline?.avatar_url
    if (avatarUrl) {
      return (
        <img
          className={large ? 'character-avatar character-avatar--large' : 'character-avatar'}
          src={resolveAssetUrl(avatarUrl)}
          alt={`Ảnh ${character.primary_name}`}
        />
      )
    }
    return (
      <span
        className={
          large
            ? 'character-avatar character-avatar--large character-avatar--initials'
            : 'character-avatar character-avatar--initials'
        }
        aria-hidden="true"
      >
        {initials(character.primary_name)}
      </span>
    )
  }

  function renderBadges(view: CharacterView) {
    return (
      <span className="character-badges">
        <span className={`badge-tag character-tier-badge tier-${view.tier}`}>
          {TIER_LABELS[view.tier]}
        </span>
        {view.pinned && <span className="badge-tag">Đã ghim</span>}
        {view.character.is_suspect && <span className="badge-tag badge-tag--warning">Cần kiểm tra</span>}
        {view.reviewCount > 0 && (
          <span className="badge-tag badge-tag--warning">Cần duyệt {view.reviewCount}</span>
        )}
        {view.openQuestions.length > 0 && (
          <span className="badge-tag badge-tag--question">
            Câu hỏi mở {view.openQuestions.length}
          </span>
        )}
      </span>
    )
  }

  function renderCard(view: CharacterView) {
    const { character, timeline } = view
    const identity =
      character.identity_summary?.trim() ||
      [
        character.aliases.length > 0 ? `Tên khác: ${character.aliases.join(', ')}` : '',
        timeline?.faction ? `Nhóm/phe: ${timeline.faction}` : '',
        view.relations[0] ? relationLine(view.relations[0], character) : '',
      ]
        .filter(Boolean)
        .join(' · ') ||
      appearanceLabel(character, cutoff)
    const state = [
      timeline?.life_status ? LIFE_STATUS_LABELS[timeline.life_status] ?? timeline.life_status : '',
      timeline?.current_location_name
        ? `Ở ${timeline.current_location_name}`
        : 'Chưa rõ ở đâu',
    ]
      .filter(Boolean)
      .join(' · ')
    return (
      <article
        key={character.id}
        className={`character-card${quickId === character.id ? ' is-selected' : ''}`}
      >
        <button
          type="button"
          className="character-card-main"
          onClick={() => selectQuick(character.id)}
          aria-pressed={quickId === character.id}
        >
          <span className="character-card-head">
            {renderAvatar(view, character)}
            <span className="character-card-title">
              <strong>{character.primary_name}</strong>
              <span>{shorten(identity, 150)}</span>
            </span>
          </span>
          {renderBadges(view)}
          <span className="character-card-state">{state}</span>
          {view.relations.length > 0 ? (
            <span className="character-card-relations">
              {view.relations.slice(0, 3).map((edge) => (
                <span key={`${edge.source_name}-${edge.target_name}`} title={relationLabel(edge, 160)}>
                  {relationLine(edge, character)}
                </span>
              ))}
            </span>
          ) : (
            <span className="character-card-muted">Chưa có quan hệ đã duyệt</span>
          )}
          <span className="character-card-muted">{appearanceLabel(character, cutoff)}</span>
          {character.is_suspect && character.suspect_reason && (
            <span className="character-card-warning">{shorten(character.suspect_reason, 90)}</span>
          )}
        </button>
        <button
          type="button"
          className="secondary-button compact-button character-pin-button"
          onClick={() => togglePinned(character.id)}
          aria-pressed={view.pinned}
        >
          {view.pinned ? 'Bỏ ghim' : 'Ghim'}
        </button>
      </article>
    )
  }

  function renderGroup(tier: CharacterTier, groupViews: CharacterView[]) {
    if (groupViews.length === 0) return null
    const content = <div className="character-card-grid">{groupViews.map(renderCard)}</div>
    if (tier === 'background') {
      const shouldOpen = backgroundOpen
      return (
        <details
          className="character-group character-group--background"
          open={shouldOpen}
          onToggle={(event) => setBackgroundOpen(event.currentTarget.open)}
        >
          <summary>
            <span>{TIER_LABELS[tier]}</span>
            <span className="badge-tag">{groupViews.length}</span>
            <span className="character-group-hint">Thu gọn để không lấn nhân vật quan trọng</span>
          </summary>
          {content}
        </details>
      )
    }
    return (
      <section className="character-group" aria-label={`Nhóm ${TIER_LABELS[tier]}`}>
        <div className="character-group-head">
          <h3>{TIER_LABELS[tier]}</h3>
          <span className="badge-tag">{groupViews.length}</span>
        </div>
        {content}
      </section>
    )
  }

  function latestChangeText(view: CharacterView | null): string {
    if (selectedDetail && view && selectedDetail.id === view.character.id) {
      const changes = dedupeFacts(selectedDetail.facts)
        .filter((fact) => fact.tang === 'B')
        .sort((a, b) => b.chapter_number - a.chapter_number)
      if (changes[0]) {
        return `Ch. ${changes[0].chapter_number}: ${shorten(factProposition(changes[0]), 130)}`
      }
      const important = dedupeFacts(selectedDetail.facts)
        .filter((fact) => fact.fact_tier === 'milestone' || fact.fact_tier === 'core')
        .sort((a, b) => b.chapter_number - a.chapter_number)
      if (important[0]) {
        return `Ch. ${important[0].chapter_number}: ${shorten(factProposition(important[0]), 130)}`
      }
    }
    const steps = (view?.relations ?? [])
      .flatMap((edge) => edge.steps.map((step) => ({ edge, step })))
      .sort((a, b) => b.step.start_chapter - a.step.start_chapter)
    if (steps[0] && view) {
      return `Ch. ${steps[0].step.start_chapter}: ${relationLine(steps[0].edge, view.character)}`
    }
    return 'Chưa ghi nhận thay đổi gần nhất.'
  }

  function renderQuickPanel() {
    if (!quickView || profileId) return null
    const { character, timeline } = quickView
    const detailReady = selectedDetail?.id === character.id
    const identity =
      character.identity_summary?.trim() ||
      [
        character.aliases.length > 0 ? `Tên khác: ${character.aliases.join(', ')}` : '',
        timeline?.faction ? `Nhóm/phe: ${timeline.faction}` : '',
        quickView.relations[0] ? relationLine(quickView.relations[0], character) : '',
      ]
        .filter(Boolean)
        .join(' · ') ||
      appearanceLabel(character, cutoff)
    const closeDrawer = () => {
      setQuickId(null)
      onClearDetail()
    }
    return (
      <div className="character-drawer-backdrop" onClick={closeDrawer}>
        <aside
          className="character-drawer"
          role="dialog"
          aria-modal="true"
          aria-label={`Xem nhanh ${character.primary_name}`}
          onClick={(event) => event.stopPropagation()}
        >
          <button
            type="button"
            className="character-drawer-close"
            onClick={closeDrawer}
            aria-label="Đóng xem nhanh"
          >
            ×
          </button>
          <div className="character-quick-head">
            {renderAvatar(quickView, character, true)}
            <div>
              <h3>{character.primary_name}</h3>
              <p>{shorten(identity, 220)}</p>
            </div>
          </div>
          {renderBadges(quickView)}
          <dl className="character-quick-facts">
            <div>
              <dt>Tính đến</dt>
              <dd>Chương {cutoff}</dd>
            </div>
            <div>
              <dt>Trạng thái</dt>
              <dd>
                {timeline?.life_status
                  ? LIFE_STATUS_LABELS[timeline.life_status] ?? timeline.life_status
                  : 'Chưa rõ'}
              </dd>
            </div>
            <div>
              <dt>Đang ở đâu</dt>
              <dd>{timeline?.current_location_name ?? 'Chưa rõ ở đâu'}</dd>
            </div>
            <div>
              <dt>Xuất hiện</dt>
              <dd>{appearanceLabel(character, cutoff)}</dd>
            </div>
          </dl>
          <h4>Quan hệ chính</h4>
          {quickView.relations.length > 0 ? (
            <ul className="character-short-list">
              {quickView.relations.slice(0, 3).map((edge) => (
                <li key={`${edge.source_name}-${edge.target_name}`} title={relationLabel(edge, 180)}>
                  {relationLine(edge, character)}
                </li>
              ))}
            </ul>
          ) : (
            <p className="panel-desc">Chưa có quan hệ đã duyệt.</p>
          )}
          <h4>Thay đổi gần nhất</h4>
          <p className="character-quick-change">
            {detailReady || busyAction !== `char-${character.id}`
              ? latestChangeText(quickView)
              : 'Đang tải hồ sơ…'}
          </p>
          {quickView.openQuestions.length > 0 && (
            <>
              <h4>Câu hỏi mở</h4>
              <ul className="character-short-list">
                {quickView.openQuestions.slice(0, 3).map((clue) => (
                  <li key={clue.id}>{shorten(clue.content, 160)}</li>
                ))}
              </ul>
            </>
          )}
          <div className="character-quick-actions">
            <button type="button" className="primary-button" onClick={() => openProfile(character.id)}>
              Chi tiết
            </button>
            <button
              type="button"
              className="secondary-button"
              onClick={() => togglePinned(character.id)}
              aria-pressed={quickView.pinned}
            >
              {quickView.pinned ? 'Bỏ ghim' : 'Ghim nhân vật'}
            </button>
            <label className="character-tier-select">
              <span>Nhóm</span>
              <select
                className="story-select"
                value={quickView.tier}
                onChange={(event) =>
                  setTierOverrides((prev) => ({
                    ...prev,
                    [character.id]: event.target.value as CharacterTier,
                  }))
                }
              >
                <option value="main">Chính</option>
                <option value="supporting">Phụ quan trọng</option>
                <option value="background">Nền</option>
              </select>
            </label>
          </div>
        </aside>
      </div>
    )
  }

  function renderFactSummaryList(facts: FactItem[], emptyText: string) {
    if (facts.length === 0) return <p className="panel-desc">{emptyText}</p>
    return (
      <ul className="character-summary-list">
        {facts.map((fact) => (
          <li key={fact.id}>
            <span>{shorten(factProposition(fact), 180)}</span>
            <button
              type="button"
              className="character-chapter-chip"
              onClick={() => openEvidence(fact.id)}
              title="Mở bằng chứng của ý này"
            >
              Ch. {fact.chapter_number}
            </button>
          </li>
        ))}
      </ul>
    )
  }

  function renderProfile() {
    if (!profileId) return null
    if (!profileCharacter) {
      return (
        <section className="panel-card character-profile">
          <button type="button" className="secondary-button" onClick={closeProfile}>
            ← Danh sách nhân vật
          </button>
          <p className="panel-desc">Đang tải hồ sơ nhân vật…</p>
        </section>
      )
    }
    const view = profileView
    const timeline = view?.timeline
    const detailReady = selectedDetail?.id === profileId
    const facts = detailReady ? selectedDetail.facts : []
    const stableFacts = dedupeFacts(facts)
      .filter(
        (fact) =>
          fact.review_status !== 'pending' &&
          fact.review_status !== 'rejected' &&
          (fact.tang === 'A' || (!fact.tang && fact.fact_tier === 'core')),
      )
      .sort((a, b) => a.chapter_number - b.chapter_number)
      .slice(0, 5)
    const recentChanges = dedupeFacts(facts)
      .filter(
        (fact) =>
          fact.review_status !== 'pending' &&
          fact.review_status !== 'rejected' &&
          (fact.tang === 'B' || (!fact.tang && fact.fact_tier === 'milestone')),
      )
      .sort((a, b) => b.chapter_number - a.chapter_number)
      .slice(0, 3)
    const unresolvedFacts = dedupeFacts(facts)
      .filter((fact) => fact.tang === 'C' || fact.tang === 'D')
      .sort((a, b) => b.chapter_number - a.chapter_number)
      .slice(0, 5)
    const relations = view?.relations ?? []
    const usableFacts = dedupeFacts(facts).filter(
      (fact) => fact.review_status !== 'rejected' && factProposition(fact),
    )
    const identityFacts = usableFacts
      .filter(
        (fact) =>
          (fact.tang === 'A' || (!fact.tang && fact.fact_tier === 'core')) &&
          factMatches(fact, [
            'học', 'làm thêm', 'nghề', 'thân phận', 'gia đình', 'quê', 'kỹ năng',
            'năng lực', 'bạn', 'chủ nhân', 'thỏa thuận', 'sống', 'tiền',
          ]),
      )
      .sort((a, b) => a.chapter_number - b.chapter_number)
      .slice(0, 4)
    const constraintFacts = usableFacts
      .filter((fact) =>
        factMatches(fact, [
          'mục tiêu', 'muốn', 'điều kiện', 'giới hạn', 'không được', 'phải báo',
          'cam kết', 'không bao giờ', 'tuyệt đối', 'chấm dứt', 'ràng buộc', 'sợ',
        ]),
      )
      .sort((a, b) => b.chapter_number - a.chapter_number)
      .slice(0, 4)
    const importantFacts = usableFacts
      .filter((fact) => fact.tang === 'A' || fact.tang === 'B' || !fact.tang)
      .sort((a, b) => b.chapter_number - a.chapter_number)
      .slice(0, 5)

    return (
      <section className="panel-card character-profile" aria-label={`Hồ sơ ${profileCharacter.primary_name}`}>
        <div className="character-profile-topbar">
          <button type="button" className="secondary-button" onClick={closeProfile}>
            ← Danh sách nhân vật
          </button>
          <label className="character-cutoff-control">
            <span>Tính đến chương</span>
            <select
              className="story-select"
              value={atChapter === null ? '' : String(atChapter)}
              onChange={(event) =>
                onAtChapterChange(event.target.value ? Number(event.target.value) : null)
              }
            >
              <option value="">Đến cuối{maxChapter > 0 ? ` (Ch. ${maxChapter})` : ''}</option>
              {chapters.map((chapter) => (
                <option key={chapter.id} value={chapter.number}>
                  Chương {chapter.number}
                </option>
              ))}
            </select>
          </label>
        </div>

        <header className="character-profile-header">
          {renderAvatar(view, profileCharacter, true)}
          <div className="character-profile-heading">
            <h2>{profileCharacter.primary_name}</h2>
            <p>
              {profileCharacter.identity_summary?.trim() ||
                [
                  profileCharacter.aliases.length > 0
                    ? `Tên khác: ${profileCharacter.aliases.join(', ')}`
                    : '',
                  timeline?.faction ? `Nhóm/phe: ${timeline.faction}` : '',
                  relations[0] ? relationLine(relations[0], profileCharacter) : '',
                ]
                  .filter(Boolean)
                  .join(' · ') ||
                appearanceLabel(profileCharacter, cutoff)}
            </p>
            <p className="character-profile-state">
              Tính đến chương {cutoff} ·{' '}
              {timeline?.life_status
                ? LIFE_STATUS_LABELS[timeline.life_status] ?? timeline.life_status
                : 'Chưa rõ trạng thái'}{' '}
              · {timeline?.current_location_name ? `Ở ${timeline.current_location_name}` : 'Chưa rõ ở đâu'} ·{' '}
              {appearanceLabel(profileCharacter, cutoff)}
            </p>
            {view && renderBadges(view)}
          </div>
          {view && (
            <div className="character-profile-tools">
              <button
                type="button"
                className="secondary-button compact-button"
                onClick={() => togglePinned(profileCharacter.id)}
                aria-pressed={view.pinned}
              >
                {view.pinned ? 'Bỏ ghim' : 'Ghim'}
              </button>
              <label>
                <span className="sr-only">Nhóm nhân vật</span>
                <select
                  className="story-select"
                  value={view.tier}
                  onChange={(event) =>
                    setTierOverrides((prev) => ({
                      ...prev,
                      [profileCharacter.id]: event.target.value as CharacterTier,
                    }))
                  }
                >
                  <option value="main">Chính</option>
                  <option value="supporting">Phụ quan trọng</option>
                  <option value="background">Nền</option>
                </select>
              </label>
            </div>
          )}
        </header>

        {localError && <div className="error-banner">{localError}</div>}
        {!detailReady && (
          <p className="panel-desc">
            {busyAction === `char-${profileId}` ? 'Đang tải hồ sơ…' : 'Chưa tải được chi tiết hồ sơ.'}
          </p>
        )}

        <div className="character-profile-tabs" role="tablist" aria-label="Mục hồ sơ nhân vật">
          {(
            [
              ['overview', 'Tổng quan'],
              ['relations', `Quan hệ (${relations.length})`],
              ['evidence', `Bằng chứng (${facts.length})`],
            ] as Array<[ProfileTab, string]>
          ).map(([tab, label]) => (
            <button
              key={tab}
              type="button"
              role="tab"
              aria-selected={profileTab === tab}
              className={profileTab === tab ? 'is-active' : ''}
              onClick={() => setProfileTab(tab)}
            >
              {label}
            </button>
          ))}
        </div>

        {profileTab === 'overview' && (
          <div className="character-profile-grid">
            <section className="character-profile-section character-profile-section--wide">
              <h3>Thông tin quan trọng</h3>
              <dl className="character-important-facts">
                <div>
                  <dt>Thân phận</dt>
                  <dd>
                    {profileCharacter.identity_summary?.trim() ||
                      (identityFacts[0]
                        ? shorten(factProposition(identityFacts[0]), 220)
                        : appearanceLabel(profileCharacter, cutoff))}
                  </dd>
                </div>
                <div>
                  <dt>Hiện tại</dt>
                  <dd>
                    {timeline?.life_status
                      ? LIFE_STATUS_LABELS[timeline.life_status] ?? timeline.life_status
                      : 'Chưa rõ trạng thái'}
                    {' · '}
                    {timeline?.current_location_name
                      ? `Ở ${timeline.current_location_name}${timeline.from_chapter ? ` từ Ch. ${timeline.from_chapter}` : ''}`
                      : 'Chưa rõ ở đâu'}
                  </dd>
                </div>
                <div>
                  <dt>Quan hệ chính</dt>
                  <dd>
                    {relations.length > 0
                      ? relations.slice(0, 3).map((edge) => relationLine(edge, profileCharacter)).join(' · ')
                      : 'Chưa có quan hệ đã duyệt'}
                  </dd>
                </div>
                <div>
                  <dt>Mục tiêu & ràng buộc</dt>
                  <dd>
                    {constraintFacts.length > 0
                      ? constraintFacts.map((fact) => shorten(factProposition(fact), 150)).join(' · ')
                      : 'Chưa ghi rõ trong dữ kiện đã trích'}
                  </dd>
                </div>
                <div>
                  <dt>Câu hỏi mở</dt>
                  <dd>
                    {view && view.openQuestions.length > 0
                      ? view.openQuestions.slice(0, 3).map((clue) => shorten(clue.content, 150)).join(' · ')
                      : unresolvedFacts.length > 0
                        ? unresolvedFacts.slice(0, 3).map((fact) => shorten(factProposition(fact), 150)).join(' · ')
                        : 'Chưa có câu hỏi mở gắn rõ'}
                  </dd>
                </div>
              </dl>
            </section>
            <section className="character-profile-section">
              <h3>Nhận diện & nền tảng</h3>
              {renderFactSummaryList(
                identityFacts.length > 0 ? identityFacts : stableFacts,
                'Chưa có ý nhận diện đủ rõ. Mở tab Bằng chứng để đối chiếu dữ kiện gốc.',
              )}
            </section>
            <section className="character-profile-section">
              <h3>Thay đổi gần nhất</h3>
              {renderFactSummaryList(recentChanges, 'Chưa ghi nhận thay đổi/mốc gần nhất.')}
            </section>
            <section className="character-profile-section">
              <h3>Mốc quan trọng gần đây</h3>
              {renderFactSummaryList(importantFacts, 'Chưa có mốc quan trọng đủ rõ.')}
            </section>
            <section className="character-profile-section">
              <h3>Điều chưa rõ</h3>
              {unresolvedFacts.length > 0 ? (
                renderFactSummaryList(unresolvedFacts, '')
              ) : view && view.openQuestions.length > 0 ? (
                <ul className="character-summary-list">
                  {view.openQuestions.slice(0, 5).map((clue) => (
                    <li key={clue.id}>
                      <span>{shorten(clue.content, 180)}</span>
                      {clue.planted_chapter !== null && (
                        <span className="badge-tag">Ch. {clue.planted_chapter}</span>
                      )}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="panel-desc">Chưa có câu hỏi mở/dấu hiệu theo dõi gắn rõ với nhân vật này.</p>
              )}
              {view && (view.reviewCount > 0 || profileCharacter.is_suspect) && (
                <p className="character-card-warning">
                  Cần duyệt riêng: {view.reviewCount} dữ kiện chờ duyệt
                  {profileCharacter.is_suspect ? ' · nhân vật đang bị đánh dấu nghi ngờ' : ''}.
                </p>
              )}
            </section>

            {detailReady && (
              <>
                <details className="character-open-later">
                  <summary>Điều nhân vật đã biết ({selectedDetail.knowledge.length})</summary>
                  {selectedDetail.knowledge.length === 0 ? (
                    <p className="panel-desc">Chưa ghi nhận điều nào nhân vật này biết.</p>
                  ) : (
                    <ul className="character-summary-list">
                      {selectedDetail.knowledge.slice(0, 10).map((item) => (
                        <li key={item.id}>
                          <span>{shorten(item.knowledge_content, 180)}</span>
                          <button
                            type="button"
                            className="character-chapter-chip"
                            onClick={() => onOpenSource(item.chapter_id, item.paragraph_id)}
                          >
                            Ch. {item.known_from_chapter}
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </details>
                <details className="character-open-later">
                  <summary>Sửa tên gọi khác</summary>
                  <form className="char-form alias-edit-form" onSubmit={handleSaveAliases}>
                    <input
                      type="text"
                      className="search-input"
                      value={aliasInput}
                      onChange={(event) => setAliasInput(event.target.value)}
                      placeholder="Tên gọi khác (cách nhau bằng dấu phẩy)..."
                      aria-label="Sửa tên gọi khác"
                    />
                    <button
                      type="submit"
                      className="secondary-button"
                      disabled={localBusy !== null || busyAction !== null}
                    >
                      {localBusy === 'save-aliases' ? 'Đang lưu…' : 'Lưu tên gọi khác'}
                    </button>
                  </form>
                </details>
              </>
            )}
          </div>
        )}

        {profileTab === 'relations' && (
          <div>
            {relations.length === 0 ? (
              <p className="panel-desc">
                Chưa có quan hệ đã duyệt tính đến chương {cutoff}. Nhân vật hay được nhắc cùng không tự thành quan hệ.
              </p>
            ) : (
              <ul className="character-relation-list">
                {relations.map((edge) => {
                  const steps = [...edge.steps].sort(
                    (a, b) => b.start_chapter - a.start_chapter,
                  )
                  const firstStep = steps[steps.length - 1]
                  const latestStep = steps[0]
                  return (
                    <li key={`${edge.source_name}-${edge.target_name}`} className="character-relation-row">
                      <div className="character-relation-main">
                        <strong>{relationTitle(edge, profileCharacter)}</strong>
                        <span className="character-relation-label" title={relationLabel(edge, 220)}>
                          {relationLabel(edge, 72)}
                        </span>
                        <span className="character-card-muted">
                          {firstStep ? `Từ Ch. ${firstStep.start_chapter}` : 'Chưa rõ chương bắt đầu'}
                          {latestStep && steps.length > 1
                            ? ` · thay đổi gần nhất Ch. ${latestStep.start_chapter}`
                            : ''}
                          {edge.change_count > 0 ? ` · ${edge.change_count} lần đổi` : ''}
                        </span>
                      </div>
                      {steps.length > 0 && (
                        <details className="character-relation-history">
                          <summary>Lịch sử ({Math.min(3, steps.length)} mốc gần nhất)</summary>
                          <ul>
                            {steps.slice(0, 3).map((step, index) => (
                              <li key={`${step.start_chapter}-${index}`}>
                                <strong>Ch. {step.start_chapter}</strong> ·{' '}
                                {step.subject_name && step.object_name
                                  ? `${step.subject_name} → ${step.object_name}: `
                                  : ''}
                                {shorten(step.relation, 140)}
                                {step.quote_text?.trim() && (
                                  <details>
                                    <summary>Xem câu gốc</summary>
                                    <blockquote>“{step.quote_text}”</blockquote>
                                  </details>
                                )}
                              </li>
                            ))}
                          </ul>
                        </details>
                      )}
                    </li>
                  )
                })}
              </ul>
            )}

            {detailReady && selectedDetail.co_mentions.length > 0 && (
              <details className="character-open-later">
                <summary>
                  Hay được nhắc cùng, chưa phải quan hệ ({selectedDetail.co_mentions.length})
                </summary>
                <ul className="character-summary-list">
                  {selectedDetail.co_mentions.slice(0, 12).map((coMention) => (
                    <li key={coMention.character_id}>
                      <span>{coMention.primary_name}</span>
                      <span className="character-card-muted">
                        {coMention.shared_paragraphs} đoạn chung · {coMention.shared_chapters} chương chung
                      </span>
                    </li>
                  ))}
                </ul>
              </details>
            )}
          </div>
        )}

        {profileTab === 'evidence' && (
          <div>
            <div className="character-evidence-toolbar">
              <p className="panel-desc">
                Mệnh đề ngắn trước; câu gốc chỉ hiện khi mở từng mục. Một câu gốc không tự chứng minh các ý khác.
              </p>
              <button
                type="button"
                className={
                  includeDetailFacts
                    ? 'primary-button compact-button'
                    : 'secondary-button compact-button'
                }
                disabled={busyAction !== null}
                onClick={() => void handleToggleDetailFacts(!includeDetailFacts)}
              >
                {includeDetailFacts ? 'Ẩn chi tiết chương' : 'Hiện thêm chi tiết chương'}
              </button>
            </div>
            {!detailReady ? (
              <p className="panel-desc">Đang chờ chi tiết hồ sơ…</p>
            ) : facts.length === 0 ? (
              <p className="panel-desc">Chưa có dữ kiện cốt lõi/mốc cho nhân vật này tại mốc chương đã chọn.</p>
            ) : (
              Array.from(
                facts.reduce((groups, fact) => {
                  const group = groups.get(fact.chapter_number) ?? []
                  group.push(fact)
                  groups.set(fact.chapter_number, group)
                  return groups
                }, new Map<number, FactItem[]>()),
              )
                .sort(([a], [b]) => b - a)
                .map(([chapterNumber, chapterFacts]) => (
                  <section key={chapterNumber} className="character-evidence-group">
                    <h3>Chương {chapterNumber}</h3>
                    <ul className="character-evidence-list">
                      {chapterFacts.map((fact) => (
                        <li key={fact.id}>
                          <details
                            open={evidenceOpenFactId === fact.id}
                            onToggle={(event) =>
                              setEvidenceOpenFactId(event.currentTarget.open ? fact.id : null)
                            }
                          >
                            <summary>
                              <span>{shorten(factProposition(fact), 220)}</span>
                              <span className="character-badges">
                                <span className="badge-tag">
                                  {fact.tang
                                    ? TANG_LABELS[fact.tang] ?? 'Chưa rõ loại'
                                    : fact.fact_tier === 'core'
                                      ? 'Cốt lõi'
                                      : fact.fact_tier === 'milestone'
                                        ? 'Mốc'
                                        : fact.fact_tier === 'detail'
                                          ? 'Chi tiết chương'
                                          : 'Chưa rõ loại'}
                                </span>
                                {fact.review_status === 'pending' && (
                                  <span className="badge-tag badge-tag--warning">Cần duyệt</span>
                                )}
                                {fact.review_status === 'rejected' && (
                                  <span className="badge-tag badge-tag--warning">Đã bác</span>
                                )}
                                {!fact.quote_text?.trim() && (
                                  <span className="badge-tag badge-tag--warning">Thiếu câu gốc</span>
                                )}
                              </span>
                            </summary>
                            <div className="character-evidence-detail">
                              {fact.paragraph_position !== null && (
                                <p className="character-card-muted">Đoạn {fact.paragraph_position}</p>
                              )}
                              {fact.quote_text?.trim() ? (
                                <blockquote>“{fact.quote_text}”</blockquote>
                              ) : (
                                <p className="character-card-warning">
                                  Chưa đủ chắc: dữ kiện này thiếu câu gốc để đối chiếu.
                                </p>
                              )}
                              <div className="button-group">
                                {fact.quote_text?.trim() && (
                                  <button
                                    type="button"
                                    className="secondary-button compact-button"
                                    onClick={() => onOpenSource(fact.chapter_id, fact.paragraph_id)}
                                  >
                                    Mở đoạn gốc
                                  </button>
                                )}
                                <button
                                  type="button"
                                  className="secondary-button compact-button"
                                  onClick={() => onOpenChapter(fact.chapter_id)}
                                >
                                  Đọc chương
                                </button>
                              </div>
                            </div>
                          </details>
                        </li>
                      ))}
                    </ul>
                  </section>
                ))
            )}

            {detailReady && (
              <>
                <details className="character-open-later">
                  <summary>Các chương có nhắc tên ({selectedDetail.chapters.length})</summary>
                  {selectedDetail.chapters.length === 0 ? (
                    <p className="panel-desc">Chưa thấy lượt nhắc nào.</p>
                  ) : (
                    <ul className="character-summary-list">
                      {selectedDetail.chapters.map((chapter) => (
                        <li key={chapter.chapter_id}>
                          <span>
                            Chương {chapter.number}: {chapter.title} · {chapter.mention_count} lần nhắc
                          </span>
                          <button
                            type="button"
                            className="secondary-button compact-button"
                            onClick={() => onOpenChapter(chapter.chapter_id)}
                          >
                            Đọc chương
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </details>
                <details className="character-open-later">
                  <summary>
                    Liên kết ngược ({selectedDetail.backlinks?.length ?? 0}) — mở khi cần đối chiếu
                  </summary>
                  <div className="character-evidence-toolbar">
                    <p className="panel-desc">
                      {(selectedDetail.backlinks ?? []).filter((item) => item.presence_type === 'present').length}{' '}
                      đoạn có mặt thật ·{' '}
                      {(selectedDetail.backlinks ?? []).filter((item) => item.presence_type !== 'present').length}{' '}
                      đoạn chỉ nhắc tên.
                    </p>
                    <select
                      className="story-select"
                      value={backlinkFilter}
                      onChange={(event) =>
                        setBacklinkFilter(event.target.value as typeof backlinkFilter)
                      }
                      aria-label="Lọc liên kết ngược"
                    >
                      <option value="all">Tất cả</option>
                      <option value="present">Có mặt thật</option>
                      <option value="mentioned_only">Chỉ nhắc tên</option>
                    </select>
                  </div>
                  <ul className="character-evidence-list">
                    {(selectedDetail.backlinks ?? [])
                      .filter((item) => backlinkFilter === 'all' || item.presence_type === backlinkFilter)
                      .slice(0, 100)
                      .map((backlink) => (
                        <li key={backlink.paragraph_id} className="character-backlink-row">
                          <div>
                            <strong>
                              Chương {backlink.chapter_number}, đoạn {backlink.paragraph_position}
                            </strong>{' '}
                            <span className="badge-tag">
                              {backlink.presence_type === 'present' ? 'Có mặt thật' : 'Chỉ nhắc tên'}
                            </span>
                            {backlink.location_name && (
                              <span className="badge-tag">{backlink.location_name}</span>
                            )}
                            <blockquote>“{shorten(backlink.excerpt, 260)}”</blockquote>
                          </div>
                          <button
                            type="button"
                            className="secondary-button compact-button"
                            onClick={() => onOpenSource(backlink.chapter_id, backlink.paragraph_id)}
                          >
                            Mở đoạn gốc
                          </button>
                        </li>
                      ))}
                  </ul>
                  {(selectedDetail.backlinks?.length ?? 0) > 100 && (
                    <p className="character-local-note">
                      Chỉ hiện 100 liên kết đầu theo dữ liệu trả về để tránh đổ toàn bộ văn bản lên trang.
                    </p>
                  )}
                </details>
              </>
            )}
          </div>
        )}
      </section>
    )
  }

  if (profileId) return renderProfile()

  return (
    <>
      <section className="panel-card character-dashboard">
        <div className="character-dashboard-head">
          <div>
            <h2>Nhân vật tính đến chương {cutoff}</h2>
            <p className="panel-desc">
              Thẻ chỉ giữ nhận diện, trạng thái, nơi ở và quan hệ ngắn. Bằng chứng mở trong hồ sơ riêng.
            </p>
          </div>
          <label className="character-cutoff-control">
            <span>Tính đến chương</span>
            <select
              className="story-select"
              value={atChapter === null ? '' : String(atChapter)}
              onChange={(event) =>
                onAtChapterChange(event.target.value ? Number(event.target.value) : null)
              }
            >
              <option value="">Đến cuối{maxChapter > 0 ? ` (Ch. ${maxChapter})` : ''}</option>
              {chapters.map((chapter) => (
                <option key={chapter.id} value={chapter.number}>
                  Chương {chapter.number}
                </option>
              ))}
            </select>
          </label>
        </div>

        <div className="character-dashboard-stats">
          <article>
            <span>Đã được nhắc</span>
            <strong>{visibleAtCutoff}</strong>
            <small>
              Tính đến Ch. {cutoff}
              {unknownFirstChapterCount > 0
                ? ` · ${unknownFirstChapterCount} chưa rõ lần nhắc đầu`
                : ''}
            </small>
          </article>
          <article>
            <span>Cần duyệt</span>
            <strong>{pendingReviewFacts.length + suspectCount}</strong>
            <small>
              {pendingReviewFacts.length} dữ kiện · {suspectCount} nhân vật nghi ngờ
            </small>
          </article>
          <article>
            <span>Câu hỏi mở</span>
            <strong>{openQuestionClues.length}</strong>
            <small>Chỉ tính mục tầng C đang chờ</small>
          </article>
        </div>

        {auxLoading && <p className="panel-desc">Đang cập nhật quan hệ và trạng thái tại mốc chương…</p>}
        {auxError && <div className="error-banner">{auxError}</div>}
        {localError && <div className="error-banner">{localError}</div>}

        <div className="character-dashboard-layout">
          <div className="character-dashboard-main">
            <div className="character-filter-bar">
              <input
                type="search"
                className="search-input"
                value={searchQuery}
                onChange={(event) => setSearchQuery(event.target.value)}
                placeholder="Tìm tên, biệt danh, nhóm/phe, nơi ở, nhãn quan hệ…"
                aria-label="Tìm nhân vật"
              />
              <div className="character-chip-row" aria-label="Lọc nhanh nhân vật">
                {CHIPS.map((item) => (
                  <button
                    key={item.id}
                    type="button"
                    className={chip === item.id ? 'character-chip is-active' : 'character-chip'}
                    aria-pressed={chip === item.id}
                    onClick={() => setChip(item.id)}
                  >
                    {item.label}
                  </button>
                ))}
              </div>
              <div className="character-select-filters">
                <label>
                  <span>Trạng thái</span>
                  <select
                    className="story-select"
                    value={statusFilter}
                    onChange={(event) => setStatusFilter(event.target.value)}
                  >
                    <option value="all">Tất cả trạng thái</option>
                    {statusOptions.map((status) => (
                      <option key={status} value={status}>
                        {LIFE_STATUS_LABELS[status] ?? status}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Nơi ở</span>
                  <select
                    className="story-select"
                    value={locationFilter}
                    onChange={(event) => setLocationFilter(event.target.value)}
                  >
                    <option value="all">Tất cả nơi ở</option>
                    <option value="__unknown__">Chưa rõ ở đâu</option>
                    {locationOptions.map((location) => (
                      <option key={location} value={location}>
                        {location}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  <span>Xuất hiện</span>
                  <select
                    className="story-select"
                    value={appearanceFilter}
                    onChange={(event) =>
                      setAppearanceFilter(event.target.value as AppearanceFilter)
                    }
                  >
                    <option value="all">Tất cả</option>
                    <option value="seen">Đã được nhắc đến chương này</option>
                    <option value="not-seen">Chưa được nhắc đến chương này</option>
                    <option value="unknown">Chưa rõ lần nhắc</option>
                  </select>
                </label>
                <label>
                  <span>Quan hệ với</span>
                  <select
                    className="story-select"
                    value={relationWithFilter}
                    onChange={(event) => setRelationWithFilter(event.target.value)}
                  >
                    <option value="all">Tất cả nhân vật</option>
                    {relationOptions.map((name) => (
                      <option key={name} value={name}>
                        {name}
                      </option>
                    ))}
                  </select>
                </label>
                {hasActiveFilter && (
                  <button type="button" className="secondary-button" onClick={resetFilters}>
                    Xóa lọc
                  </button>
                )}
              </div>
            </div>

            <p className="character-result-count" aria-live="polite">
              Hiện {filteredViews.length} nhân vật
              {hasActiveFilter ? ' theo bộ lọc hiện tại' : ` tính đến chương ${cutoff}`}.
            </p>

            {characters.length === 0 ? (
              <p className="panel-desc">Chưa khai nhân vật nào cho truyện này.</p>
            ) : filteredViews.length === 0 ? (
              <div className="character-empty-filter">
                <p>Không có nhân vật khớp bộ lọc.</p>
                <button type="button" className="secondary-button" onClick={resetFilters}>
                  Xóa bộ lọc
                </button>
              </div>
            ) : (
              <>
                {renderGroup('main', groupedViews.main)}
                {renderGroup('supporting', groupedViews.supporting)}
                {renderGroup('background', groupedViews.background)}
              </>
            )}

            {unregisteredMentions.length > 0 && (
              <details className="character-open-later character-create-box" open>
                <summary>Nhân vật mới nhắc tên chưa có hồ sơ ({unregisteredMentions.length})</summary>
                <ul className="chapter-list" style={{ marginTop: '0.5rem' }}>
                  {unregisteredMentions.map((item) => (
                    <li key={item.name} className="chapter-row">
                      <div className="chapter-meta">
                        <strong>{item.name}</strong>
                        <span className="chapter-sub">
                          {item.mention_count} lần nhắc ·{' '}
                          {item.first_chapter === item.last_chapter
                            ? `Ch.${item.first_chapter}`
                            : `Ch.${item.first_chapter}–${item.last_chapter}`}
                        </span>
                      </div>
                      <button
                        type="button"
                        className="secondary-button compact-button"
                        disabled={localBusy !== null || busyAction !== null}
                        onClick={() => void handleQuickCreateFromMention(item.name)}
                      >
                        {localBusy === `quick-create-${item.name}` ? 'Đang tạo…' : 'Tạo hồ sơ'}
                      </button>
                    </li>
                  ))}
                </ul>
              </details>
            )}

            <details className="character-open-later character-create-box">
              <summary>Thêm nhân vật</summary>
              <form className="char-form" onSubmit={handleCreateCharacter}>
                <input
                  type="text"
                  className="search-input"
                  value={newCharName}
                  onChange={(event) => setNewCharName(event.target.value)}
                  placeholder="Tên chính của nhân vật..."
                  aria-label="Tên chính nhân vật"
                />
                <input
                  type="text"
                  className="search-input"
                  value={newCharAliases}
                  onChange={(event) => setNewCharAliases(event.target.value)}
                  placeholder="Tên gọi khác (cách nhau bằng dấu phẩy)..."
                  aria-label="Tên gọi khác"
                />
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!newCharName.trim() || localBusy !== null || busyAction !== null}
                >
                  {localBusy === 'create-character' ? 'Đang thêm…' : 'Thêm nhân vật'}
                </button>
              </form>
            </details>
          </div>
          {renderQuickPanel()}
        </div>
      </section>

      <details
        className="character-graph-details"
        open={graphOpen}
        onToggle={(event) => setGraphOpen(event.currentTarget.open)}
      >
        <summary>Sơ đồ quan hệ toàn cục — mở khi cần, không hiện mặc định</summary>
        {graphOpen && <CharacterNetworkPanel storyId={storyId} atChapter={atChapter} />}
      </details>
    </>
  )
}
