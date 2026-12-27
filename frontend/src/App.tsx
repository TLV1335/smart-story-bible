import { useCallback, useEffect, useRef, useState, type FormEvent, type MouseEvent } from 'react'
import { flushSync } from 'react-dom'
import {
  addCharacterKnowledge,
  askQuestion,
  batchUpdateClues,
  createClue,
  createStory,
  deleteStory,
  dismissContradiction,
  fetchAuthStatus,
  fetchChapterDetail,
  fetchChapterQueueStatus,
  fetchChapterSummaryCard,
  loginAccount,
  logoutAccount,
  fetchCharacterDetail,
  fetchCharacters,
  fetchChapters,
  fetchClues,
  fetchQaSuggestions,
  fetchContradictions,
  fetchEmbeddingStatus,
  fetchForgottenClues,
  fetchReviewQueue,
  fetchStories,
  fetchStoryOverview,
  importChapters,
  importFactsFile,
  indexStoryVectors,
  isUnauthorizedError,
  previewChapters,
  resolveClue,
  updateClueDueChapter,
  resumeChapterQueue,
  retryChapter,
  reviewFact,
  runContradictionsCheck,
  searchStory,
  seedDemoStories,
  semanticSearchStory,
  updateClueThreshold,
  updateFactTier,
  type AuthStatusResponse,
  type ChapterDetailResponse,
  type ChapterImportResponse,
  type ChapterPreviewResponse,
  type ChapterQueueStatusResponse,
  type ChapterSummaryItem,
  type CharacterDetailResponse,
  type CharacterSummary,
  type ClueItem,
  type ContradictionAlertItem,
  type EmbeddingStatusResponse,
  type FactImportResponse,
  type FactItem,
  type ForgottenCluesResponse,
  type QaAnswerResponse,
  type SearchResponse,
  type SemanticSearchResponse,
  type VectorIndexResponse,
  type StoryOverview,
  type StorySummary,
} from './api/stories'
import { AppConfirmDialog } from './components/AppConfirmDialog'
import { AgentGatewayAndGoalsPanel } from './components/AgentGatewayAndGoalsPanel'
import { ChapterSummarySidebar } from './components/ChapterSummarySidebar'
import { ChapterTreeSidebar } from './components/ChapterTreeSidebar'
import { CharacterDashboardPanel } from './components/CharacterDashboardPanel'
import { ConsistencyAndCandidatesPanel } from './components/ConsistencyAndCandidatesPanel'
import { DeleteStoryConfirmDialog } from './components/DeleteStoryConfirmDialog'
import { DropboxBackupPanel } from './components/DropboxBackupPanel'
import { EntitySlideOverDrawer } from './components/EntitySlideOverDrawer'
import { ExportAndVersionsPanel } from './components/ExportAndVersionsPanel'
import { FastReviewQueuePanel } from './components/FastReviewQueuePanel'
import {
  FileDropzone,
  inspectChapterFile,
  inspectFactsJsonFile,
  type DropzoneFileEntry,
} from './components/FileDropzone'
import { CommandPalette } from './components/CommandPalette'
import { ForeshadowingGapsPanel } from './components/ForeshadowingGapsPanel'
import { FullscreenReader } from './components/FullscreenReader'
import { ImportBatchesPanel } from './components/ImportBatchesPanel'
import { KnowledgeMatrixPanel } from './components/KnowledgeMatrixPanel'
import { SourceQuoteDialog } from './components/SourceQuoteDialog'
import { StoryHealthAndPlotPanel } from './components/StoryHealthAndPlotPanel'
import { SystemSettingsPage } from './components/SystemSettingsPage'
import { Timeline2DView } from './components/Timeline2DView'
import { VisualFactsBoard } from './components/VisualFactsBoard'
import { WorkspaceRail, type WorkspaceTab } from './components/WorkspaceRail'
import { WorldbuildingP2Panel } from './components/WorldbuildingP2Panel'
import './App.css'

const STATUS_LABELS: Record<string, string> = {
  done: 'Đã xử lý',
  queued: 'Đang chờ',
  pending: 'Chưa xử lý',
  error: 'Gặp lỗi',
}

const CONTRADICTION_RULE_LABELS: Record<string, string> = {
  dead_character_reappears: 'Đã chết nhưng xuất hiện lại',
  two_places_same_time: 'Ở hai nơi cùng một mốc chương',
  realm_regression: 'Cảnh giới tụt bất thường',
}

const FACT_TIER_LABELS: Record<string, string> = {
  core: 'Quan trọng · Cốt lõi',
  milestone: 'Quan trọng · Mốc',
  detail: 'Thường · Chi tiết chương',
}
const WATCH_STATUS_LABELS: Record<string, string> = {
  watching: 'Đáng chú ý · chờ dấu hiệu sau',
  promoted: 'Đã nối dấu hiệu sau',
}
const FRONT_CLUE_LIMIT = 20

const TANG_LABELS: Record<string, string> = {
  A: 'Dữ kiện nền',
  B: 'Biến động',
  C: 'Câu hỏi mở',
  D: 'Manh mối gieo',
}

function hasQuoteText(quoteText: string | null | undefined): boolean {
  return Boolean(quoteText?.trim())
}

/**
 * Nhãn chương của thẻ manh mối theo tầng/nguồn thật từ API.
 * Chỉ tầng D (mầm gieo) và mục thêm thủ công mới dùng chữ "Gieo";
 * thiếu dữ liệu thì hiện "Chương X" trung tính, không tự suy là đã gieo.
 */
function clueChapterLabel(clue: ClueItem): string {
  const chapter = clue.planted_chapter
  if (chapter === null || chapter === undefined) {
    return clue.origin === 'manual' ? 'Thêm thủ công · chưa rõ chương' : 'Chưa rõ chương'
  }
  if (clue.tang === 'D') return `Gieo ở chương ${chapter}`
  if (clue.origin === 'manual') return `Gieo thủ công ở chương ${chapter}`
  if (clue.tang && TANG_LABELS[clue.tang]) {
    return `${TANG_LABELS[clue.tang]} · Chương ${chapter}`
  }
  if (clue.origin === 'explicit_fact') return `Từ dữ kiện · Chương ${chapter}`
  if (clue.origin === 'legacy_auto') return `Mục cũ chưa rõ nguồn · Chương ${chapter}`
  return `Chương ${chapter}`
}

function suggestionDismissKey(clue: ClueItem): string {
  const suggestion = clue.resolution_suggestion
  if (!suggestion) return clue.id
  return [
    clue.id,
    suggestion.chapter_number,
    suggestion.paragraph_id ?? suggestion.paragraph_position ?? '',
    suggestion.quote_text,
  ].join(':')
}

const SAFE_STORY_ID_RE = /^[A-Za-z0-9_-]{1,128}$/

export function App() {
  const [stories, setStories] = useState<StorySummary[]>([])
  const [selectedStoryId, setSelectedStoryId] = useState<string>('')

  useEffect(() => {
    const verified = stories.find((s) => s.id === selectedStoryId)
    if (!verified || !SAFE_STORY_ID_RE.test(verified.id)) return
    const cleanId = verified.id.replaceAll(/[^A-Za-z0-9_-]/g, '')
    if (!cleanId) return
    try {
      localStorage.setItem('ssb:selectedStoryId', cleanId)
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }, [selectedStoryId, stories])
  const [overview, setOverview] = useState<StoryOverview | null>(null)
  const [chapters, setChapters] = useState<ChapterSummaryItem[]>([])
  const [chapterEntries, setChapterEntries] = useState<DropzoneFileEntry[]>([])
  const selectedFiles = chapterEntries.map((item) => item.file)
  const [chapterFirst5Only, setChapterFirst5Only] = useState(false)
  const [chapterQueueStatus, setChapterQueueStatus] = useState<ChapterQueueStatusResponse | null>(null)
  const [preview, setPreview] = useState<ChapterPreviewResponse | null>(null)
  const [importResult, setImportResult] = useState<ChapterImportResponse | null>(null)
  const [searchQuery, setSearchQuery] = useState('')
  const [searchResult, setSearchResult] = useState<SearchResponse | null>(null)
  const [semanticQuery, setSemanticQuery] = useState('')
  const [semanticResult, setSemanticResult] = useState<SemanticSearchResponse | null>(null)
  const [vectorIndexInfo, setVectorIndexInfo] = useState<VectorIndexResponse | null>(null)
  const [qaSuggestions, setQaSuggestions] = useState<string[]>([])
  const [qaQuestion, setQaQuestion] = useState('')
  const [qaAnswer, setQaAnswer] = useState<QaAnswerResponse | null>(null)
  const [characters, setCharacters] = useState<CharacterSummary[]>([])
  const [activeCharacter, setActiveCharacter] = useState<CharacterDetailResponse | null>(null)
  const [includeDetailFacts, setIncludeDetailFacts] = useState(false)
  const [clues, setClues] = useState<ClueItem[]>([])
  const [clueFilter, setClueFilter] = useState<'pending' | 'overdue' | 'postponed' | 'resolved'>('pending')
  const [selectedClueIds, setSelectedClueIds] = useState<string[]>([])
  const [showSecondaryClues, setShowSecondaryClues] = useState(false)
  const [dueInputs, setDueInputs] = useState<Record<string, string>>({})
  const [resolveInputs, setResolveInputs] = useState<Record<string, string>>({})
  // Đề xuất trả bị bấm "Không phải": chỉ ẩn ở phiên hiện tại, không gửi lên máy chủ.
  const [dismissedSuggestionKeys, setDismissedSuggestionKeys] = useState<string[]>([])
  const [forgottenClues, setForgottenClues] = useState<ForgottenCluesResponse | null>(null)
  const [thresholdInput, setThresholdInput] = useState('10')
  const [factEntries, setFactEntries] = useState<DropzoneFileEntry[]>([])
  const [onlyFirst5Chapters, setOnlyFirst5Chapters] = useState(true)
  const [replaceExistingFacts, setReplaceExistingFacts] = useState(false)
  const [factsImportResult, setFactsImportResult] = useState<FactImportResponse | null>(null)
  const [pendingImportConfirm, setPendingImportConfirm] = useState<'chapters' | 'facts' | null>(null)
  const [reviewQueue, setReviewQueue] = useState<FactItem[]>([])
  const [approvedFacts, setApprovedFacts] = useState<FactItem[]>([])
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({})
  const [reviewToast, setReviewToast] = useState<{
    factId: string
    label: string
    decision: 'approved' | 'rejected' | 'pending'
    previousStatus: 'approved' | 'rejected' | 'pending'
  } | null>(null)
  const reviewToastTimerRef = useRef<number | null>(null)
  const [chapterFactsViewMode, setChapterFactsViewMode] = useState<'list' | 'board'>('list')
  const [contradictions, setContradictions] = useState<ContradictionAlertItem[]>([])
  const [contradictionFilter, setContradictionFilter] = useState<'open' | 'dismissed'>('open')
  const [contradictionNotice, setContradictionNotice] = useState<string | null>(null)
  const [dismissReasons, setDismissReasons] = useState<Record<string, string>>({})
  const [activeChapter, setActiveChapter] = useState<ChapterDetailResponse | null>(null)
  const [chapterCardTab, setChapterCardTab] = useState<'facts' | 'links' | 'content'>('facts')
  const [chapterListMenu, setChapterListMenu] = useState<{
    id: string
    number: number
    title: string
    x: number
    y: number
  } | null>(null)
  const chapterListMenuRef = useRef<HTMLDivElement | null>(null)
  const [homeChapterSummary, setHomeChapterSummary] = useState<string>('')
  const [selectedInlineEntityId, setSelectedInlineEntityId] = useState<string | null>(null)
  const [highlightedParagraphId, setHighlightedParagraphId] = useState<string | null>(null)
  const [sourcePopup, setSourcePopup] = useState<{
    detail: ChapterDetailResponse
    highlightParagraphId: string | null
  } | null>(null)
  const savedScrollYRef = useRef<number>(0)
  const workspaceScrollRef = useRef<HTMLElement | null>(null)
  const [loadingStories, setLoadingStories] = useState(true)
  const [loadingOverview, setLoadingOverview] = useState(false)
  const [loadingChapter, setLoadingChapter] = useState(false)
  const [retryAction, setRetryAction] = useState<(() => void) | null>(null)
  const [busyAction, setBusyAction] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
const TAB_TITLES: Record<WorkspaceTab, string> = {
  overview: 'Tổng quan & Quản lý',
  characters: 'Nhân vật & Quan hệ',
  clues: 'Manh mối & Dữ kiện',
  search: 'Tìm kiếm & Hỏi đáp',
  timeline: 'Dòng thời gian',
  worldbuilding: 'Sổ tay mở rộng',
  settings: 'Cài đặt hệ thống',
}

const VALID_WORKSPACE_TABS = new Set<WorkspaceTab>([
  'overview',
  'characters',
  'clues',
  'search',
  'timeline',
  'worldbuilding',
  'settings',
])

  const [activeTab, setActiveTab] = useState<WorkspaceTab>(() => {
    try {
      const saved = localStorage.getItem('ssb:activeTab') as WorkspaceTab | null
      return saved && VALID_WORKSPACE_TABS.has(saved) ? saved : 'overview'
    } catch {
      return 'overview'
    }
  })

  useEffect(() => {
    try {
      localStorage.setItem('ssb:activeTab', activeTab)
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }, [activeTab])
  const [milestoneChapter, setMilestoneChapter] = useState<number | null>(null)
  const [embeddingStatus, setEmbeddingStatus] = useState<EmbeddingStatusResponse | null>(null)
  const [authStatus, setAuthStatus] = useState<AuthStatusResponse | null>(null)
  const [loginUsername, setLoginUsername] = useState('tacgia')
  const [loginPassword, setLoginPassword] = useState('')
  const [showCreateStory, setShowCreateStory] = useState(false)
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false)
  const [newStoryTitle, setNewStoryTitle] = useState('')
  const [newStoryAuthor, setNewStoryAuthor] = useState('')
  const [storyPendingDelete, setStoryPendingDelete] = useState<StorySummary | null>(null)
  const [deleteStoryError, setDeleteStoryError] = useState<string | null>(null)
  const [storyDeleteNotice, setStoryDeleteNotice] = useState<string | null>(null)
  const [serverOffline, setServerOffline] = useState(false)
  const [isFullscreenReader, setIsFullscreenReader] = useState(false)
  const [rightPanelOpen, setRightPanelOpen] = useState(false)
  const [treeCollapsed, setTreeCollapsed] = useState(false)
  const [theme, setTheme] = useState<'light' | 'dark'>(() => {
    try {
      return localStorage.getItem('ssb:theme') === 'dark' ? 'dark' : 'light'
    } catch {
      return 'light'
    }
  })

  useEffect(() => {
    const safeTheme = theme === 'dark' ? 'dark' : 'light'
    document.documentElement.dataset.theme = safeTheme
    try {
      localStorage.setItem('ssb:theme', safeTheme)
    } catch {
      // Bỏ qua nếu bị chặn
    }
  }, [theme])

  const handleToggleTheme = useCallback(
    (event?: MouseEvent<HTMLButtonElement>) => {
      const nextTheme = theme === 'dark' ? 'light' : 'dark'
      const prefersReducedMotion =
        typeof window !== 'undefined' &&
        typeof window.matchMedia === 'function' &&
        window.matchMedia('(prefers-reduced-motion: reduce)').matches

      const docWithTransition = document as Document & {
        startViewTransition?: (callback: () => void) => { ready: Promise<void> }
      }

      if (prefersReducedMotion || typeof docWithTransition.startViewTransition !== 'function') {
        setTheme(nextTheme)
        return
      }

      let x = window.innerWidth / 2
      let y = window.innerHeight / 2
      if (event?.currentTarget) {
        const rect = event.currentTarget.getBoundingClientRect()
        const hasPointerCoords = event.clientX !== 0 || event.clientY !== 0
        x = hasPointerCoords ? event.clientX : rect.left + rect.width / 2
        y = hasPointerCoords ? event.clientY : rect.top + rect.height / 2
      }
      const endRadius = Math.hypot(
        Math.max(x, window.innerWidth - x),
        Math.max(y, window.innerHeight - y),
      )

      const transition = docWithTransition.startViewTransition(() => {
        flushSync(() => {
          setTheme(nextTheme)
        })
        document.documentElement.dataset.theme = nextTheme
      })

      void transition.ready.then(() => {
        document.documentElement.animate(
          {
            clipPath: [
              `circle(0px at ${x}px ${y}px)`,
              `circle(${endRadius}px at ${x}px ${y}px)`,
            ],
          },
          {
            duration: 460,
            easing: 'cubic-bezier(0.22, 1, 0.36, 1)',
            pseudoElement: '::view-transition-new(root)',
          },
        )
      })
    },
    [theme],
  )

  const loadStoryDetails = useCallback(async (storyId: string) => {
    setLoadingOverview(true)
    try {
      const [
        ov,
        chapList,
        charList,
        clueList,
        queueList,
        approvedList,
        suggestions,
        forgottenData,
        alertList,
        embStatus,
      ] = await Promise.all([
        fetchStoryOverview(storyId),
        fetchChapters(storyId),
        fetchCharacters(storyId),
        fetchClues(storyId),
        fetchReviewQueue(storyId),
        fetchReviewQueue(storyId, 'approved'),
        fetchQaSuggestions(storyId),
        fetchForgottenClues(storyId),
        fetchContradictions(storyId),
        fetchEmbeddingStatus().catch(() => null),
      ])
      setEmbeddingStatus(embStatus)
      try {
        const qSt = await fetchChapterQueueStatus(storyId)
        setChapterQueueStatus(qSt)
      } catch {
        setChapterQueueStatus(null)
      }
      setOverview(ov)
      setChapters(chapList)
      setCharacters(charList)
      setClues(clueList)
      setReviewQueue(queueList)
      setApprovedFacts(approvedList)
      setQaSuggestions(suggestions)
      setForgottenClues(forgottenData)
      setThresholdInput(String(forgottenData.threshold))
      setContradictions(alertList)
      setRetryAction(null)
      let targetCid: string | null = null
      try {
        const lastCid = localStorage.getItem(`ssb:lastChapter:${storyId}`)
        if (lastCid && chapList.some((c) => c.id === lastCid)) {
          targetCid = lastCid
        }
      } catch {
        // Bỏ qua nếu bộ nhớ cục bộ bị chặn
      }
      if (!targetCid && chapList.length > 0) {
        targetCid = chapList[chapList.length - 1].id
      }
      if (targetCid) {
        void fetchChapterDetail(storyId, targetCid)
          .then((detail) => setActiveChapter((prev) => prev ?? detail))
          .catch(() => {})
        void fetchChapterSummaryCard(storyId, targetCid)
          .then((card) => setHomeChapterSummary(card.summary_lines?.join(' · ') || ''))
          .catch(() => setHomeChapterSummary(''))
      } else {
        setHomeChapterSummary('')
      }
    } catch (err) {
      setErrorMessage(
        err instanceof Error ? err.message : 'Không tải được số liệu của truyện đang chọn.',
      )
      setRetryAction(() => () => void loadStoryDetails(storyId))
    } finally {
      setLoadingOverview(false)
    }
  }, [])

  const loadAllStories = useCallback(async () => {
    setLoadingStories(true)
    setErrorMessage(null)
    setRetryAction(null)
    try {
      const list = await fetchStories()
      setServerOffline(false)
      setStories(list)
      if (list.length > 0) {
        setSelectedStoryId((prev) => {
          if (prev && list.some((s) => s.id === prev)) return prev
          try {
            const saved = localStorage.getItem('ssb:selectedStoryId')
            if (saved && SAFE_STORY_ID_RE.test(saved)) {
              const matched = list.find((s) => s.id === saved)
              if (matched) return matched.id
            }
          } catch {
            // Bỏ qua
          }
          return list[0].id
        })
      }
    } catch (err) {
      if (isUnauthorizedError(err)) {
        setServerOffline(false)
        setAuthStatus({ auth_enabled: true, authenticated: false, username: null })
        setErrorMessage(null)
      } else {
        setServerOffline(true)
        setErrorMessage('Kho truyện trên máy nhà đang đóng hoặc chưa bật đường hầm.')
        setRetryAction(() => () => void loadAllStories())
      }
    } finally {
      setLoadingStories(false)
    }
  }, [])

  const checkConnection = useCallback(async () => {
    setLoadingStories(true)
    setErrorMessage(null)
    try {
      const status = await fetchAuthStatus()
      setServerOffline(false)
      setAuthStatus(status)
      if (!status.auth_enabled || status.authenticated) {
        await loadAllStories()
      } else {
        setLoadingStories(false)
      }
    } catch (err) {
      if (isUnauthorizedError(err)) {
        setServerOffline(false)
        setAuthStatus({ auth_enabled: true, authenticated: false, username: null })
        setErrorMessage(null)
      } else {
        setServerOffline(true)
        setErrorMessage('Kho truyện trên máy nhà đang đóng hoặc chưa bật đường hầm.')
      }
      setLoadingStories(false)
    }
  }, [loadAllStories])

  useEffect(() => {
    void checkConnection()
  }, [checkConnection])

  useEffect(() => {
    if (!selectedStoryId) {
      setOverview(null)
      setChapters([])
      setCharacters([])
      setClues([])
      setReviewQueue([])
      setApprovedFacts([])
      setReviewToast(null)
      setQaSuggestions([])
      setForgottenClues(null)
      setContradictions([])
      return
    }
    setPreview(null)
    setImportResult(null)
    setChapterEntries([])
    setFactEntries([])
    setFactsImportResult(null)
    setSearchResult(null)
    setSemanticResult(null)
    setVectorIndexInfo(null)
    setQaAnswer(null)
    setActiveCharacter(null)
    setSourcePopup(null)
    setHomeChapterSummary('')
    setActiveChapter(null)
    setHighlightedParagraphId(null)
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

  function handleImport() {
    if (!selectedStoryId || selectedFiles.length === 0 || busyAction !== null) return
    setPendingImportConfirm('chapters')
  }

  async function performChapterImport() {
    if (!selectedStoryId || selectedFiles.length === 0) return
    setPendingImportConfirm(null)
    setBusyAction('import')
    setErrorMessage(null)
    try {
      const result = await importChapters(selectedStoryId, selectedFiles, chapterFirst5Only)
      setImportResult(result)
      setPreview(null)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không nhập được chương truyện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleResumeChapterQueue() {
    if (!selectedStoryId) return
    setBusyAction('resume-queue')
    setErrorMessage(null)
    try {
      const result = await resumeChapterQueue(selectedStoryId, 50)
      setImportResult(result)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không chạy tiếp được hàng đợi chương.')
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

  async function handleSearch(event: FormEvent) {
    event.preventDefault()
    if (!selectedStoryId || !searchQuery.trim()) return
    setBusyAction('search')
    setErrorMessage(null)
    try {
      const result = await searchStory(selectedStoryId, searchQuery.trim())
      setSearchResult(result)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tìm kiếm được trong truyện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleOpenChapter(
    chapterId: string,
    paragraphId: string | null = null,
    openFullscreen = true,
  ) {
    if (!selectedStoryId) return
    setLoadingChapter(true)
    setErrorMessage(null)
    setRetryAction(null)
    try {
      const detail = await fetchChapterDetail(selectedStoryId, chapterId)
      setActiveChapter(detail)
      setHighlightedParagraphId(paragraphId)
      setIsFullscreenReader(openFullscreen)
      void fetchChapterSummaryCard(selectedStoryId, chapterId)
        .then((card) => setHomeChapterSummary(card.summary_lines?.join(' · ') || ''))
        .catch(() => setHomeChapterSummary(''))
      if (SAFE_STORY_ID_RE.test(selectedStoryId) && SAFE_STORY_ID_RE.test(chapterId)) {
        const cleanSid = selectedStoryId.replaceAll(/[^A-Za-z0-9_-]/g, '')
        const cleanCid = chapterId.replaceAll(/[^A-Za-z0-9_-]/g, '')
        try {
          localStorage.setItem(`ssb:lastChapter:${cleanSid}`, cleanCid)
        } catch {
          // Bỏ qua nếu trình duyệt chặn bộ nhớ cục bộ
        }
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không mở được nội dung chương.')
      setRetryAction(() => () => void handleOpenChapter(chapterId, paragraphId, openFullscreen))
    } finally {
      setLoadingChapter(false)
    }
  }

  async function handleOpenSourcePopup(
    chapterId: string,
    paragraphId: string | null = null,
  ) {
    if (!selectedStoryId) return
    savedScrollYRef.current = workspaceScrollRef.current?.scrollTop ?? window.scrollY
    setLoadingChapter(true)
    setErrorMessage(null)
    try {
      const detail = await fetchChapterDetail(selectedStoryId, chapterId)
      setSourcePopup({ detail, highlightParagraphId: paragraphId })
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không mở được đoạn gốc.')
    } finally {
      setLoadingChapter(false)
    }
  }

  function handleCloseSourcePopup() {
    setSourcePopup(null)
    const targetY = savedScrollYRef.current
    window.requestAnimationFrame(() => {
      if (workspaceScrollRef.current) {
        workspaceScrollRef.current.scrollTo({ top: targetY })
      } else {
        window.scrollTo({ top: targetY })
      }
    })
  }

  async function handleOpenCharacter(
    characterId: string,
    includeDetail = includeDetailFacts,
  ) {
    if (!selectedStoryId) return
    setIncludeDetailFacts(includeDetail)
    setBusyAction(`char-${characterId}`)
    setErrorMessage(null)
    try {
      const detail = await fetchCharacterDetail(
        selectedStoryId,
        characterId,
        milestoneChapter,
        includeDetail,
      )
      setActiveCharacter(detail)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tải được trang nhân vật.')
    } finally {
      setBusyAction(null)
    }
  }

  function handleMilestoneChapterChange(nextChapter: number | null) {
    setMilestoneChapter(nextChapter)
    if (activeCharacter && selectedStoryId) {
      void fetchCharacterDetail(
        selectedStoryId,
        activeCharacter.id,
        nextChapter,
        includeDetailFacts,
      )
        .then((detail) => setActiveCharacter(detail))
        .catch(() => {})
    }
  }

  async function handleResolveClue(clueId: string) {
    if (!selectedStoryId) return
    const chapterNum = Number.parseInt(resolveInputs[clueId] ?? '', 10)
    if (!Number.isFinite(chapterNum) || chapterNum < 1) {
      setErrorMessage('Vui lòng nhập số chương đã trả manh mối (từ 1 trở lên).')
      return
    }
    setBusyAction(`resolve-${clueId}`)
    setErrorMessage(null)
    try {
      await resolveClue(selectedStoryId, clueId, chapterNum)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không đánh dấu đã trả được.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleUpdateClueLifecycle(clueId: string, dueChapter: number | null, postponeReason: string) {
    if (!selectedStoryId) return
    setBusyAction(`due-${clueId}`)
    setErrorMessage(null)
    try {
      await updateClueDueChapter(selectedStoryId, clueId, dueChapter, postponeReason)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không cập nhật được vòng đời manh mối.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleConfirmSuggestedClue(clueId: string, suggestedChapter: number) {
    if (!selectedStoryId) return
    setBusyAction(`resolve-${clueId}`)
    setErrorMessage(null)
    try {
      await resolveClue(selectedStoryId, clueId, suggestedChapter)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không xác nhận được manh mối đã trả.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleBatchClues(action: 'resolve' | 'postpone' | 'reopen') {
    if (!selectedStoryId || selectedClueIds.length === 0) return
    if (action === 'resolve') {
      const missingQuoteCount = clues.filter(
        (clue) => selectedClueIds.includes(clue.id) && !hasQuoteText(clue.quote_text),
      ).length
      if (missingQuoteCount > 0) {
        setErrorMessage(
          `Có ${missingQuoteCount} manh mối đang chọn thiếu câu gốc nên chưa xác nhận trả hàng loạt được. Hãy bỏ chọn các thẻ đó trước.`,
        )
        return
      }
    }
    setBusyAction(`batch-${action}`)
    setErrorMessage(null)
    try {
      const res = await batchUpdateClues(selectedStoryId, {
        clue_ids: selectedClueIds,
        action,
        // Không tự chấp nhận đề xuất trả chưa đọc; phải gửi false tường minh
        // vì bỏ trống trường này vẫn có thể bị phía máy chủ hiểu là đồng ý.
        use_suggested: false,
      })
      setClues(res.clues)
      setSelectedClueIds([])
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không duyệt hàng loạt được manh mối.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handlePinFactTier(
    factId: string,
    tier: 'core' | 'milestone' | 'detail',
    pin = true,
  ) {
    if (!selectedStoryId) return
    setBusyAction(`tier-${factId}`)
    setErrorMessage(null)
    try {
      await updateFactTier(selectedStoryId, factId, tier, pin)
      if (activeChapter) {
        const refreshedChap = await fetchChapterDetail(selectedStoryId, activeChapter.id)
        setActiveChapter(refreshedChap)
      }
      if (activeCharacter) {
        const refreshedChar = await fetchCharacterDetail(
          selectedStoryId,
          activeCharacter.id,
          milestoneChapter,
          includeDetailFacts,
        )
        setActiveCharacter(refreshedChar)
      }
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không ghim được mức dữ kiện.')
    } finally {
      setBusyAction(null)
    }
  }

  function renderFactTierRow(fact: FactItem, includeChapterLabel: boolean, showOpenSource: boolean) {
    return (
      <li key={fact.id} className="chapter-row fact-row">
        <div className="chapter-meta">
          <strong>
            {fact.subject} — {fact.relation}
            {fact.object ? ` — ${fact.object}` : ''}
          </strong>
          <span className="chapter-sub">
            <span className="badge-tag">
              {fact.fact_tier
                ? (FACT_TIER_LABELS[fact.fact_tier] ?? 'Chưa rõ mức')
                : 'Chưa rõ mức'}
            </span>
            {fact.is_tier_pinned && (
              <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                Đã ghim
              </span>
            )}
            {fact.is_clue && (
              <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                Manh mối
              </span>
            )}
            {fact.watch_status && WATCH_STATUS_LABELS[fact.watch_status] && (
              <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                {WATCH_STATUS_LABELS[fact.watch_status]}
              </span>
            )}
            {(fact.linked_fact_ids?.length ?? 0) > 0 && (
              <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                Đã nối {fact.linked_fact_ids?.length} dữ kiện
              </span>
            )}
            {includeChapterLabel ? ` · Chương ${fact.chapter_number}` : ''}
            {fact.paragraph_position !== null ? `, đoạn ${fact.paragraph_position}` : ''}
          </span>
          {hasQuoteText(fact.quote_text) ? (
            <span className="clue-quote">“{fact.quote_text}”</span>
          ) : (
            <span className="missing-quote-warning" role="alert">
              ⚠ Thiếu câu gốc — dữ kiện này chưa có bằng chứng để đối chiếu.
            </span>
          )}
        </div>
        <div className="button-group fact-row-actions">
          <select
            className="story-select fact-tier-select"
            aria-label={`Chọn mức dữ kiện ${fact.subject}`}
            value={
              fact.fact_tier === 'core' ||
              fact.fact_tier === 'milestone' ||
              fact.fact_tier === 'detail'
                ? fact.fact_tier
                : ''
            }
            disabled={busyAction !== null}
            onChange={(e) =>
              void handlePinFactTier(
                fact.id,
                e.target.value as 'core' | 'milestone' | 'detail',
                true,
              )
            }
          >
            <option value="" disabled>
              Chưa rõ mức — chọn mức
            </option>
            <option value="core">Cốt lõi</option>
            <option value="milestone">Mốc</option>
            <option value="detail">Chi tiết chương</option>
          </select>
          {fact.is_tier_pinned &&
            (fact.fact_tier === 'core' ||
              fact.fact_tier === 'milestone' ||
              fact.fact_tier === 'detail') && (
              <button
                type="button"
                className="secondary-button compact-button"
                disabled={busyAction !== null}
                onClick={() =>
                  void handlePinFactTier(
                    fact.id,
                    fact.fact_tier as 'core' | 'milestone' | 'detail',
                    false,
                  )
                }
              >
                Bỏ ghim
              </button>
            )}
          {showOpenSource && hasQuoteText(fact.quote_text) && (
            <button
              type="button"
              className="secondary-button"
              disabled={busyAction !== null}
              onClick={() => void handleOpenSourcePopup(fact.chapter_id, fact.paragraph_id)}
            >
              Xem câu gốc
            </button>
          )}
          <button
            type="button"
            className="secondary-button compact-button fact-reject-btn"
            disabled={busyAction === `review-${fact.id}`}
            title="Ẩn dữ kiện này khỏi sổ chính (có thể khôi phục trong tab Đã bỏ)"
            onClick={() => void handleReviewFact(fact.id, 'rejected')}
          >
            Bỏ qua
          </button>
        </div>
      </li>
    )
  }

  async function handleSaveClueThreshold(event: FormEvent) {
    event.preventDefault()
    if (!selectedStoryId) return
    const num = Number.parseInt(thresholdInput, 10)
    if (!Number.isFinite(num) || num < 1) {
      setErrorMessage('Ngưỡng cảnh báo phải từ 1 chương trở lên.')
      return
    }
    setBusyAction('save-threshold')
    setErrorMessage(null)
    try {
      const updated = await updateClueThreshold(selectedStoryId, num)
      setForgottenClues(updated)
      setThresholdInput(String(updated.threshold))
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không lưu được ngưỡng cảnh báo.')
    } finally {
      setBusyAction(null)
    }
  }

  function handleImportFacts() {
    if (!selectedStoryId || factEntries.length === 0 || busyAction !== null) return
    setPendingImportConfirm('facts')
  }

  async function performFactsImport() {
    if (!selectedStoryId || factEntries.length === 0) return
    setPendingImportConfirm(null)
    setBusyAction('import-facts')
    setErrorMessage(null)
    try {
      let combined: FactImportResponse | null = null
      for (let i = 0; i < factEntries.length; i += 1) {
        const res = await importFactsFile(
          selectedStoryId,
          factEntries[i].file,
          onlyFirst5Chapters,
          i === 0 ? replaceExistingFacts : false,
        )
        if (!combined) {
          combined = { ...res, rejected: [...res.rejected] }
        } else {
          combined = {
            ...res,
            accepted_count: combined.accepted_count + res.accepted_count,
            skipped_count: combined.skipped_count + res.skipped_count,
            rejected_count: combined.rejected_count + res.rejected_count,
            deferred_count: combined.deferred_count + res.deferred_count,
            replaced_count: (combined.replaced_count ?? 0) + (res.replaced_count ?? 0),
            removed_compound_entities:
              (combined.removed_compound_entities ?? 0) + (res.removed_compound_entities ?? 0),
            rejected: [...combined.rejected, ...res.rejected],
          }
        }
      }
      setFactsImportResult(combined)
      await loadStoryDetails(selectedStoryId)
      if (activeCharacter) {
        const detail = await fetchCharacterDetail(
          selectedStoryId,
          activeCharacter.id,
          milestoneChapter,
          includeDetailFacts,
        )
        setActiveCharacter(detail)
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không nạp được tệp dữ kiện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleReviewFact(factId: string, decision: 'approved' | 'rejected' | 'pending') {
    if (!selectedStoryId) return
    const prevQueue = reviewQueue
    const prevApproved = approvedFacts
    const prevChapter = activeChapter
    const targetFact =
      reviewQueue.find((f) => f.id === factId) ??
      approvedFacts.find((f) => f.id === factId) ??
      activeChapter?.facts?.find((f) => f.id === factId) ??
      activeChapter?.linked_facts?.find((f) => f.id === factId) ??
      null
    const previousStatus: 'approved' | 'rejected' | 'pending' =
      targetFact?.review_status === 'approved' ||
      targetFact?.review_status === 'rejected' ||
      targetFact?.review_status === 'pending'
        ? targetFact.review_status
        : 'pending'
    const label =
      (targetFact?.short_title ?? '').trim() ||
      (targetFact ? `${targetFact.subject} — ${targetFact.relation}` : 'dữ kiện')

    // Cập nhật optimistic ngay để mục biến mất khỏi hàng chờ / bảng tức thì
    setReviewQueue((prev) =>
      prev.map((f) => (f.id === factId ? { ...f, review_status: decision } : f)),
    )
    if (decision === 'rejected') {
      setApprovedFacts((prev) => prev.filter((f) => f.id !== factId))
      setActiveChapter((prev) =>
        prev
          ? {
              ...prev,
              facts: (prev.facts ?? []).filter((f) => f.id !== factId),
              linked_facts: (prev.linked_facts ?? []).filter((f) => f.id !== factId),
            }
          : prev,
      )
    } else if (decision === 'approved' && targetFact) {
      setApprovedFacts((prev) =>
        prev.some((f) => f.id === factId)
          ? prev.map((f) => (f.id === factId ? { ...f, review_status: 'approved' } : f))
          : [...prev, { ...targetFact, review_status: 'approved' }],
      )
    } else if (decision === 'pending') {
      setApprovedFacts((prev) => prev.filter((f) => f.id !== factId))
    }

    if (reviewToastTimerRef.current !== null) {
      window.clearTimeout(reviewToastTimerRef.current)
    }
    setReviewToast({ factId, label, decision, previousStatus })
    reviewToastTimerRef.current = window.setTimeout(() => {
      setReviewToast(null)
      reviewToastTimerRef.current = null
    }, 6000)

    setBusyAction(`review-${factId}`)
    setErrorMessage(null)
    try {
      await reviewFact(selectedStoryId, factId, decision, reviewNotes[factId] ?? '')
      await loadStoryDetails(selectedStoryId)
      if (activeChapter) {
        const refreshedChapter = await fetchChapterDetail(selectedStoryId, activeChapter.id).catch(
          () => null,
        )
        if (refreshedChapter) setActiveChapter(refreshedChapter)
      }
      if (activeCharacter) {
        const detail = await fetchCharacterDetail(
          selectedStoryId,
          activeCharacter.id,
          milestoneChapter,
          includeDetailFacts,
        )
        setActiveCharacter(detail)
      }
    } catch (err) {
      setReviewQueue(prevQueue)
      setApprovedFacts(prevApproved)
      setActiveChapter(prevChapter)
      setReviewToast(null)
      setErrorMessage(err instanceof Error ? err.message : 'Không lưu được quyết định duyệt.')
    } finally {
      setBusyAction(null)
    }
  }

  async function submitQaQuestion(questionText: string) {
    if (!selectedStoryId || !questionText.trim()) return
    setBusyAction('qa-ask')
    setErrorMessage(null)
    try {
      const res = await askQuestion(selectedStoryId, questionText.trim())
      setQaAnswer(res)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không trả lời được câu hỏi.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleAskQa(event: FormEvent) {
    event.preventDefault()
    await submitQaQuestion(qaQuestion)
  }

  async function handleIndexVectors() {
    if (!selectedStoryId) return
    setBusyAction('index-vectors')
    setErrorMessage(null)
    try {
      const info = await indexStoryVectors(selectedStoryId)
      setVectorIndexInfo(info)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tạo được chỉ mục ý nghĩa.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleSemanticSearch(event: FormEvent) {
    event.preventDefault()
    if (!selectedStoryId || !semanticQuery.trim()) return
    setBusyAction('semantic-search')
    setErrorMessage(null)
    try {
      const res = await semanticSearchStory(selectedStoryId, semanticQuery.trim())
      setSemanticResult(res)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tìm kiếm được theo ý nghĩa.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleCheckContradictions() {
    if (!selectedStoryId) return
    setBusyAction('check-contradictions')
    setErrorMessage(null)
    setContradictionNotice('Đang rà soát mâu thuẫn trên các dữ kiện đã duyệt...')
    try {
      const alerts = await runContradictionsCheck(selectedStoryId)
      setContradictions(alerts)
      const openCount = alerts.filter((a) => a.status === 'open').length
      if (openCount === 0) {
        setContradictionNotice('Đã kiểm tra xong: không có cảnh báo mâu thuẫn nào đang mở.')
      } else {
        setContradictionNotice(`Đã kiểm tra xong: có ${openCount} cảnh báo mâu thuẫn đang mở.`)
      }
    } catch (err) {
      setContradictionNotice(null)
      setErrorMessage(err instanceof Error ? err.message : 'Không kiểm tra được mâu thuẫn.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleDismissContradiction(alertId: string, overrideReason?: string) {
    if (!selectedStoryId) return
    const reason = (overrideReason ?? dismissReasons[alertId] ?? '').trim()
    if (!reason) {
      setErrorMessage('Vui lòng nhập lý do trước khi bỏ qua cảnh báo.')
      return
    }
    setBusyAction(`dismiss-${alertId}`)
    setErrorMessage(null)
    try {
      await dismissContradiction(selectedStoryId, alertId, reason)
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không lưu được lý do bỏ qua.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleCreateStory(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!newStoryTitle.trim()) {
      setErrorMessage('Vui lòng nhập tên truyện.')
      return
    }
    setBusyAction('create-story')
    setErrorMessage(null)
    setStoryDeleteNotice(null)
    try {
      const created = await createStory(newStoryTitle.trim(), newStoryAuthor.trim())
      const updated = await fetchStories()
      setStories(updated)
      setSelectedStoryId(created.id)
      setNewStoryTitle('')
      setNewStoryAuthor('')
      setShowCreateStory(false)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tạo được truyện mới.')
    } finally {
      setBusyAction(null)
    }
  }

  function handleRequestDeleteStory(story: StorySummary) {
    setDeleteStoryError(null)
    setStoryPendingDelete(story)
  }

  async function handleConfirmDeleteStory() {
    if (!storyPendingDelete) return
    const target = storyPendingDelete
    setBusyAction('delete-story')
    setDeleteStoryError(null)
    setErrorMessage(null)
    try {
      const res = await deleteStory(target.id)
      const remaining = await fetchStories()
      if (SAFE_STORY_ID_RE.test(target.id)) {
        const cleanId = target.id.replaceAll(/[^A-Za-z0-9_-]/g, '')
        try {
          localStorage.removeItem(`ssb:lastChapter:${cleanId}`)
          if (selectedStoryId === target.id) {
            localStorage.removeItem('ssb:selectedStoryId')
          }
        } catch {
          // Bỏ qua nếu bị chặn
        }
      }
      setStories(remaining)
      if (selectedStoryId === target.id) {
        setActiveChapter(null)
        setSelectedInlineEntityId(null)
        setIsFullscreenReader(false)
        setSelectedStoryId(remaining[0]?.id ?? '')
      }
      setStoryPendingDelete(null)
      setStoryDeleteNotice(
        `Đã xóa truyện "${res.title}" (${res.deleted_chapter_count} chương) khỏi kho.`,
      )
    } catch (err) {
      setDeleteStoryError(err instanceof Error ? err.message : 'Không xóa được truyện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    setBusyAction('login')
    setErrorMessage(null)
    try {
      const next = await loginAccount(loginUsername, loginPassword)
      setAuthStatus(next)
      setLoginPassword('')
      await loadAllStories()
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Đăng nhập không thành công.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleLogout() {
    setBusyAction('logout')
    try {
      const next = await logoutAccount()
      setAuthStatus(next)
      setStories([])
      setSelectedStoryId('')
    } finally {
      setBusyAction(null)
    }
  }

  function handleToggleRightPanel() {
    if (rightPanelOpen) {
      setRightPanelOpen(false)
      return
    }
    setRightPanelOpen(true)
    if (!activeChapter && chapters.length > 0 && selectedStoryId) {
      let targetCid: string | null = null
      try {
        const lastCid = localStorage.getItem(`ssb:lastChapter:${selectedStoryId}`)
        if (lastCid && chapters.some((c) => c.id === lastCid)) {
          targetCid = lastCid
        }
      } catch {
        // Bỏ qua nếu bộ nhớ cục bộ bị chặn
      }
      const fallbackCid = targetCid ?? chapters[chapters.length - 1].id
      void handleOpenChapter(fallbackCid, null, false)
    }
  }

  useEffect(() => {
    if (!chapterListMenu) return
    const handleOutside = (ev: globalThis.MouseEvent) => {
      if (chapterListMenuRef.current && !chapterListMenuRef.current.contains(ev.target as Node)) {
        setChapterListMenu(null)
      }
    }
    const handleEsc = (ev: KeyboardEvent) => {
      if (ev.key === 'Escape') setChapterListMenu(null)
    }
    const close = () => setChapterListMenu(null)
    window.addEventListener('mousedown', handleOutside)
    window.addEventListener('keydown', handleEsc)
    window.addEventListener('resize', close)
    window.addEventListener('scroll', close, true)
    return () => {
      window.removeEventListener('mousedown', handleOutside)
      window.removeEventListener('keydown', handleEsc)
      window.removeEventListener('resize', close)
      window.removeEventListener('scroll', close, true)
    }
  }, [chapterListMenu])

  useEffect(() => {
    const onGlobalKey = (event: KeyboardEvent) => {
      if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === 'k') {
        event.preventDefault()
        setCommandPaletteOpen((prev) => !prev)
      }
    }
    window.addEventListener('keydown', onGlobalKey)
    return () => window.removeEventListener('keydown', onGlobalKey)
  }, [])

  return (
    <div className="app-shell">
      <header className="top-bar">
        <div className="brand">
          <span className="brand-mark" aria-hidden="true">
            <svg viewBox="0 0 24 24" width="20" height="20" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round">
              <path d="M4 5.5A2.5 2.5 0 0 1 6.5 3H19v17.5H6.5A2.5 2.5 0 0 1 4 18V5.5z" />
              <path d="M4 18a2.5 2.5 0 0 1 2.5-2.5H19" />
              <path d="M9 7.5h6" />
            </svg>
          </span>
          <div className="brand-text">
            <span className="brand-title">Smart Story Bible</span>
            <span className="brand-subtitle">Sổ truyện thông minh</span>
          </div>
        </div>

        <div className="story-picker">
          <label htmlFor="story-select" className="story-picker-label">
            Truyện đang xem
          </label>
          <select
            id="story-select"
            className="story-select"
            value={selectedStoryId}
            disabled={loadingStories || stories.length === 0 || Boolean(authStatus?.auth_enabled && !authStatus.authenticated)}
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
          <button
            type="button"
            className="secondary-button"
            onClick={() => setCommandPaletteOpen(true)}
            title="Tìm nhanh dữ kiện, nhân vật, manh mối (Ctrl+K)"
          >
            Tìm nhanh (Ctrl+K)
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={() => setShowCreateStory((prev) => !prev)}
            disabled={busyAction !== null}
          >
            + Tạo truyện mới
          </button>
          <button
            type="button"
            className="secondary-button"
            onClick={handleToggleTheme}
            aria-label="Chuyển chế độ sáng tối"
          >
            {theme === 'dark' ? 'Chế độ sáng' : 'Chế độ tối'}
          </button>
          {authStatus?.auth_enabled && authStatus.authenticated && (
            <button
              type="button"
              className="secondary-button"
              onClick={handleLogout}
              disabled={busyAction !== null}
            >
              Đăng xuất
            </button>
          )}
        </div>
      </header>

      <main className={stories.length > 0 && !serverOffline && (!authStatus?.auth_enabled || authStatus.authenticated) && !loadingStories ? 'main-content main-content--workspace' : 'main-content main-content--standalone'}>
        {(errorMessage || storyDeleteNotice || (showCreateStory && !serverOffline && (!authStatus?.auth_enabled || authStatus.authenticated))) && (
          <div className="top-alerts-strip">
        {errorMessage && (
          <div className="status-banner status-error" role="alert" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap' }}>
            <span>{errorMessage}</span>
            {retryAction && (
              <button
                type="button"
                className="secondary-btn"
                onClick={() => {
                  const fn = retryAction
                  setErrorMessage(null)
                  setRetryAction(null)
                  fn()
                }}
              >
                Thử lại
              </button>
            )}
          </div>
        )}

        {storyDeleteNotice && (
          <div className="status-banner status-success" role="status" style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: '0.75rem', flexWrap: 'wrap' }}>
            <span>{storyDeleteNotice}</span>
            <button
              type="button"
              className="secondary-button compact-button"
              onClick={() => setStoryDeleteNotice(null)}
            >
              Đóng
            </button>
          </div>
        )}

        {showCreateStory && !serverOffline && (!authStatus?.auth_enabled || authStatus.authenticated) && (
          <section className="panel" style={{ marginBottom: '1rem' }}>
            <h2>Tạo truyện thật mới</h2>
            <p className="muted-text">
              Truyện mới bắt đầu với kho trống để nạp chương và dữ kiện riêng, không trộn với truyện mẫu.
            </p>
            <form onSubmit={handleCreateStory} style={{ display: 'flex', gap: '8px', flexWrap: 'wrap', alignItems: 'center' }}>
              <input
                type="text"
                className="text-input"
                placeholder="Tên truyện (bắt buộc)"
                value={newStoryTitle}
                onChange={(e) => setNewStoryTitle(e.target.value)}
              />
              <input
                type="text"
                className="text-input"
                placeholder="Tác giả (tùy chọn)"
                value={newStoryAuthor}
                onChange={(e) => setNewStoryAuthor(e.target.value)}
              />
              <button type="submit" className="primary-button" disabled={busyAction !== null}>
                {busyAction === 'create-story' ? 'Đang tạo...' : 'Tạo truyện'}
              </button>
              <button
                type="button"
                className="secondary-button"
                onClick={() => setShowCreateStory(false)}
              >
                Hủy
              </button>
            </form>
          </section>
        )}
          </div>
        )}

        {serverOffline ? (
          <section className="empty-card">
            <h1>Kho truyện trên máy nhà đang đóng</h1>
            <p>
              Không kết nối được tới máy chủ trên máy tác giả (có thể máy nhà đang tắt hoặc đường
              hầm bảo mật chưa mở). Giao diện web trên Vercel không lưu văn bản truyện hay cơ sở dữ
              liệu.
            </p>
            <button
              type="button"
              className="primary-button"
              onClick={() => void checkConnection()}
              disabled={loadingStories}
            >
              {loadingStories ? 'Đang kiểm tra kết nối...' : 'Thử kết nối lại'}
            </button>
          </section>
        ) : authStatus?.auth_enabled && !authStatus.authenticated ? (
          <div className="login-stage">
            <section className="login-card">
              <h1>Đăng nhập tài khoản tác giả</h1>
              <p className="login-desc">
                Chỉ tài khoản tác giả đã đăng nhập mới có thể xem và chỉnh sửa kho truyện.
              </p>
              <form className="login-form" onSubmit={handleLogin}>
                <label className="login-field">
                  <span>Tên đăng nhập</span>
                  <input
                    type="text"
                    className="login-input"
                    value={loginUsername}
                    onChange={(e) => setLoginUsername(e.target.value)}
                    placeholder="tacgia"
                    required
                  />
                </label>
                <label className="login-field">
                  <span>Mật khẩu</span>
                  <input
                    type="password"
                    className="login-input"
                    value={loginPassword}
                    onChange={(e) => setLoginPassword(e.target.value)}
                    placeholder="Nhập mật khẩu"
                    required
                  />
                </label>
                <button type="submit" className="primary-button login-submit" disabled={busyAction !== null}>
                  {busyAction === 'login' ? 'Đang đăng nhập...' : 'Đăng nhập'}
                </button>
              </form>
            </section>
          </div>
        ) : loadingStories ? (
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
        ) : (() => {
          const supportsRightPanel =
            activeTab !== 'timeline' && activeTab !== 'worldbuilding' && activeTab !== 'settings'
          const isRightPanelVisible = supportsRightPanel && rightPanelOpen && activeChapter !== null
          const shellClasses = [
            'workspace-with-tree',
            activeTab === 'timeline' ? 'timeline-active' : '',
            treeCollapsed ? 'tree-collapsed' : '',
            isRightPanelVisible ? 'right-open' : '',
          ]
            .filter(Boolean)
            .join(' ')

          return (
          <div className={shellClasses}>
            <WorkspaceRail
              activeTab={activeTab}
              onSelectTab={setActiveTab}
              pendingReviewCount={reviewQueue.length}
            />
            <ChapterTreeSidebar
              storyId={selectedStoryId}
              storyTitle={
                overview?.title ?? stories.find((s) => s.id === selectedStoryId)?.title ?? 'Truyện đang chọn'
              }
              activeChapterId={activeChapter?.id ?? null}
              onSelectChapter={(cid) => {
                setActiveTab('overview')
                setChapterCardTab('facts')
                void handleOpenChapter(cid, null, false)
              }}
              onReadChapter={(cid) => void handleOpenChapter(cid, null, true)}
              onOpenChapterLinks={(cid) => {
                setActiveTab('overview')
                setChapterCardTab('links')
                void handleOpenChapter(cid, null, false)
              }}
              onCollapsedChange={setTreeCollapsed}
            />
            <section ref={workspaceScrollRef} aria-live="polite" className="story-workspace">
            <div className="section-header">
              <div className="section-header-title">
                <h1>{overview?.title ?? 'Tổng quan truyện'}</h1>
                <span className="workspace-tab-subtitle">{TAB_TITLES[activeTab]}</span>
                {(loadingOverview || loadingChapter) && (
                  <span className="loading-note">
                    {loadingChapter ? 'Đang tải nội dung chương...' : 'Đang cập nhật số liệu...'}
                  </span>
                )}
              </div>
              {supportsRightPanel && (chapters.length > 0 || activeChapter !== null) && (
                <button
                  type="button"
                  className={isRightPanelVisible ? 'quick-lookup-toggle active' : 'quick-lookup-toggle'}
                  aria-expanded={isRightPanelVisible}
                  onClick={handleToggleRightPanel}
                  title={isRightPanelVisible ? 'Đóng panel tra nhanh để mở rộng khung giữa' : 'Mở panel tra nhanh chương & nhân vật'}
                >
                  <svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" strokeWidth="1.9" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
                    <rect x="3" y="4" width="18" height="16" rx="3" />
                    <path d="M15 4v16" />
                  </svg>
                  <span>{isRightPanelVisible ? 'Đóng tra nhanh' : 'Tra nhanh'}</span>
                </button>
              )}
            </div>

            {activeTab !== 'settings' && chapters.length > 0 && (
              <div className="milestone-bar" role="region" aria-label="Mốc chương hiệu lực">
                <label htmlFor="milestone-slider" className="milestone-label">
                  <strong>Mốc chương hiệu lực:</strong>{' '}
                  {milestoneChapter !== null ? `Đến Chương ${milestoneChapter}` : 'Toàn bộ truyện'}
                </label>
                <input
                  id="milestone-slider"
                  type="range"
                  min={1}
                  max={Math.max(1, ...chapters.map((c) => c.number))}
                  value={milestoneChapter ?? Math.max(1, ...chapters.map((c) => c.number))}
                  onChange={(e) => handleMilestoneChapterChange(Number(e.target.value))}
                />
                {milestoneChapter !== null && (
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => handleMilestoneChapterChange(null)}
                  >
                    Xem đến cuối
                  </button>
                )}
              </div>
            )}

            {activeTab === 'timeline' ? (
              <Timeline2DView storyId={selectedStoryId} chapters={chapters} milestoneChapter={milestoneChapter} />
            ) : activeTab === 'worldbuilding' ? (
              <WorldbuildingP2Panel
                storyId={selectedStoryId}
                storyTitle={stories.find((s) => s.id === selectedStoryId)?.title ?? selectedStoryId}
                characters={characters}
              />
            ) : activeTab === 'settings' ? (
              <SystemSettingsPage
                stories={stories}
                selectedStoryId={selectedStoryId}
                onRequestDeleteStory={handleRequestDeleteStory}
                onStorageMoved={() => void checkConnection()}
                onPasswordChanged={(loggedOut) => {
                  if (loggedOut) {
                    void checkConnection()
                  }
                }}
              />
            ) : (
              <>

            {activeTab === 'overview' && (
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
                <span className="stat-label">Manh mối chưa trả</span>
                <strong className="stat-value">
                  {overview ? overview.pending_clue_count : '—'}
                </strong>
                <span className="stat-hint">Gồm đang treo, quá hạn và tạm gác lại</span>
              </article>
            </div>
            )}

            {activeTab === 'search' && (
              <>
            <section className="panel-card">
              <h2>Hỏi đáp trên dữ kiện đã lưu</h2>
              <p className="panel-desc">
                Tra cứu trực tiếp trên dữ kiện đã kiểm chứng và toàn văn truyện (chạy tại máy, không
                tự suy diễn).
              </p>

              {qaSuggestions.length > 0 && (
                <div className="button-group" style={{ marginBottom: '0.75rem' }}>
                  {qaSuggestions.map((item) => (
                    <button
                      key={item}
                      type="button"
                      className="secondary-button compact-button"
                      disabled={busyAction !== null}
                      onClick={() => {
                        setQaQuestion(item)
                        void submitQaQuestion(item)
                      }}
                    >
                      {item}
                    </button>
                  ))}
                </div>
              )}

              <form className="search-form" onSubmit={handleAskQa}>
                <input
                  type="text"
                  className="search-input"
                  value={qaQuestion}
                  onChange={(e) => setQaQuestion(e.target.value)}
                  placeholder="Đặt câu hỏi tiếng Việt (ví dụ: Ai biết kho báu ở núi Bắc?)..."
                  aria-label="Câu hỏi trên dữ kiện"
                />
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!qaQuestion.trim() || busyAction !== null}
                >
                  {busyAction === 'qa-ask' ? 'Đang tra cứu...' : 'Hỏi'}
                </button>
              </form>

              {qaAnswer && (
                <div className="report-box">
                  <p>
                    <strong>Kết luận:</strong> {qaAnswer.conclusion || qaAnswer.answer}
                  </p>
                  {qaAnswer.evidence_summary && qaAnswer.evidence_summary.length > 0 && (
                    <div style={{ marginBottom: '0.5rem' }}>
                      <strong>Căn cứ đối chiếu:</strong>
                      <ul style={{ margin: '0.25rem 0 0', paddingLeft: '1.2rem' }}>
                        {qaAnswer.evidence_summary.map((ev, i) => (
                          <li key={`ev-${i}`}>{ev}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {qaAnswer.inferences && qaAnswer.inferences.length > 0 && (
                    <div style={{ marginBottom: '0.5rem' }}>
                      <strong>Suy luận tổng hợp (tách riêng với sự thật):</strong>
                      <ul style={{ margin: '0.25rem 0 0', paddingLeft: '1.2rem' }}>
                        {qaAnswer.inferences.map((inf, i) => (
                          <li key={`inf-${i}`}>{inf}</li>
                        ))}
                      </ul>
                    </div>
                  )}
                  {qaAnswer.missing_data && qaAnswer.missing_data.length > 0 && (
                    <p className="muted-text" style={{ margin: '0.25rem 0 0.5rem' }}>
                      <strong>Thiếu dữ kiện:</strong> {qaAnswer.missing_data.join(' · ')}
                    </p>
                  )}
                  {qaAnswer.source_manifest && qaAnswer.source_manifest.length > 0 && (
                    <details style={{ marginBottom: '0.6rem' }}>
                      <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
                        Manifest nguồn nội bộ ({qaAnswer.source_manifest.length} nguồn)
                      </summary>
                      <ul style={{ margin: '0.35rem 0 0', paddingLeft: '1.2rem', fontSize: '0.88rem' }}>
                        {qaAnswer.source_manifest.map((src, idx) => (
                          <li key={`mf-${src.source_id}-${idx}`}>
                            [{src.source_kind} · Ch.{src.chapter_number}
                            {src.paragraph_position ? `, đoạn ${src.paragraph_position}` : ''} · {src.evidence_type}] “
                            {src.quote_text.slice(0, 90)}
                            {src.quote_text.length > 90 ? '…' : ''}”
                          </li>
                        ))}
                      </ul>
                    </details>
                  )}
                  {qaAnswer.citations.length > 0 && (
                    <ul className="search-results-list">
                      {qaAnswer.citations.map((cit, idx) => (
                        <li key={`${cit.chapter_id}-${cit.paragraph_id ?? idx}`} className="search-hit-row">
                          <div className="search-hit-meta">
                            <strong>
                              {cit.summary} (Ch. {cit.chapter_number}
                              {cit.paragraph_position !== null
                                ? `, đoạn ${cit.paragraph_position}`
                                : ''}
                              )
                            </strong>
                            <p className="search-hit-snippet">“{cit.quote_text}”</p>
                          </div>
                          {cit.chapter_id && (
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={busyAction !== null}
                              onClick={() => void handleOpenSourcePopup(cit.chapter_id, cit.paragraph_id)}
                            >
                              Xem câu gốc
                            </button>
                          )}
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>

            <section className="panel-card">
              <div className="reader-header">
                <h2>Tìm kiếm theo ý nghĩa (chạy trên máy)</h2>
                <button
                  type="button"
                  className="secondary-button"
                  disabled={busyAction !== null}
                  onClick={handleIndexVectors}
                >
                  {busyAction === 'index-vectors'
                    ? 'Đang tạo chỉ mục...'
                    : 'Cập nhật chỉ mục ý nghĩa'}
                </button>
              </div>
              <p className="panel-desc">
                Tìm đoạn văn có ý nghĩa liên quan ngay cả khi dùng từ khác với văn bản gốc (chạy
                ngoại tuyến trên máy, không gửi truyện ra ngoài).
              </p>

              {vectorIndexInfo && (
                <div className="status-banner status-success">
                  Đã tạo xong chỉ mục ý nghĩa tại máy cho {vectorIndexInfo.indexed_count} đoạn văn.
                </div>
              )}

              <form className="search-form" onSubmit={handleSemanticSearch}>
                <input
                  type="search"
                  className="search-input"
                  value={semanticQuery}
                  onChange={(e) => setSemanticQuery(e.target.value)}
                  placeholder="Nhập ý cần tìm (ví dụ: nhân vật nào đã chết)..."
                  aria-label="Tìm kiếm theo ý nghĩa"
                />
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!semanticQuery.trim() || busyAction !== null}
                >
                  {busyAction === 'semantic-search' ? 'Đang tìm...' : 'Tìm theo ý nghĩa'}
                </button>
              </form>
              {embeddingStatus && (
                <p className="panel-desc" style={{ marginTop: '0.5rem' }}>
                  Mô hình cục bộ: <strong>{embeddingStatus.model_name}</strong> ({embeddingStatus.size_label}, {embeddingStatus.license}) —{' '}
                  {embeddingStatus.ready ? 'Đã sẵn sàng ngoại tuyến.' : embeddingStatus.message}
                </p>
              )}

              {semanticResult && (
                <div className="report-box">
                  {semanticResult.results.length === 0 ? (
                    <p className="panel-desc">
                      Chưa thấy đoạn phù hợp. Nếu bạn mới nhập chương, hãy bấm “Cập nhật chỉ mục ý
                      nghĩa” trước.
                    </p>
                  ) : (
                    <ul className="search-results-list">
                      {semanticResult.results.map((hit) => (
                        <li key={hit.paragraph_id} className="search-hit-row">
                          <div className="search-hit-meta">
                            <strong>
                              {hit.chapter_title} (Đoạn {hit.paragraph_position}) · Độ liên quan{' '}
                              {Math.round(hit.score * 100)}%
                            </strong>
                            <p className="search-hit-snippet">{hit.content}</p>
                          </div>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() => void handleOpenSourcePopup(hit.chapter_id, hit.paragraph_id)}
                          >
                            Mở tại đoạn này
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>

            <section className="panel-card">
              <h2>Tìm kiếm trong truyện</h2>
              <form className="search-form" onSubmit={handleSearch}>
                <input
                  type="search"
                  className="search-input"
                  value={searchQuery}
                  onChange={(e) => setSearchQuery(e.target.value)}
                  placeholder="Nhập cụm từ cần tìm trong truyện đang chọn..."
                  aria-label="Cụm từ tìm kiếm"
                />
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!searchQuery.trim() || busyAction !== null}
                >
                  {busyAction === 'search' ? 'Đang tìm...' : 'Tìm kiếm'}
                </button>
              </form>

              {searchResult && (
                <div className="report-box">
                  <p>
                    Tìm thấy <strong>{searchResult.total_matches}</strong> đoạn chứa cụm từ{' '}
                    <strong>“{searchResult.query}”</strong>:
                  </p>
                  {searchResult.results.length === 0 ? (
                    <p className="panel-desc">Không có đoạn nào khớp trong truyện này.</p>
                  ) : (
                    <ul className="search-results-list">
                      {searchResult.results.map((hit) => (
                        <li key={hit.paragraph_id} className="search-hit-row">
                          <div className="search-hit-meta">
                            <strong>
                              {hit.chapter_title} (Đoạn {hit.paragraph_position})
                            </strong>
                            <p className="search-hit-snippet">{hit.content}</p>
                          </div>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() => void handleOpenSourcePopup(hit.chapter_id, hit.paragraph_id)}
                          >
                            Mở tại đoạn này
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              )}
            </section>
            <AgentGatewayAndGoalsPanel storyId={selectedStoryId} />
              </>
            )}

            {activeTab === 'overview' && activeChapter && (
              <section className="panel-card writing-snapshot-card">
                <div className="reader-header">
                  <div>
                    <span className="muted-text">Chương đang xem · Chương {activeChapter.number}</span>
                    <h2>{activeChapter.title}</h2>
                  </div>
                  <div className="button-group">
                    <button
                      type="button"
                      className="primary-button"
                      onClick={() => setIsFullscreenReader(true)}
                    >
                      Đọc toàn văn
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={!activeChapter.prev_chapter_id || busyAction !== null}
                      onClick={() => {
                        if (!activeChapter.prev_chapter_id) return
                        setChapterCardTab('facts')
                        void handleOpenChapter(activeChapter.prev_chapter_id, null, false)
                      }}
                    >
                      ← Chương trước
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={!activeChapter.next_chapter_id || busyAction !== null}
                      onClick={() => {
                        if (!activeChapter.next_chapter_id) return
                        setChapterCardTab('facts')
                        void handleOpenChapter(activeChapter.next_chapter_id, null, false)
                      }}
                    >
                      Chương sau →
                    </button>
                  </div>
                </div>

                {(() => {
                  const chapterFacts = activeChapter.facts ?? []
                  const linkedFacts = activeChapter.linked_facts ?? []
                  const showLinksTab = linkedFacts.length > 0 || chapterCardTab === 'links'
                  return (
                    <>
                      <div className="chapter-detail-tabs" role="tablist" aria-label="Chế độ xem chương">
                        <button
                          type="button"
                          role="tab"
                          aria-selected={chapterCardTab === 'facts'}
                          className={chapterCardTab === 'facts' ? 'chapter-detail-tab active' : 'chapter-detail-tab'}
                          onClick={() => setChapterCardTab('facts')}
                        >
                          Dữ kiện chương ({chapterFacts.length})
                        </button>
                        {showLinksTab && (
                          <button
                            type="button"
                            role="tab"
                            aria-selected={chapterCardTab === 'links'}
                            className={chapterCardTab === 'links' ? 'chapter-detail-tab active' : 'chapter-detail-tab'}
                            onClick={() => setChapterCardTab('links')}
                          >
                            Liên kết ({linkedFacts.length})
                          </button>
                        )}
                        <button
                          type="button"
                          role="tab"
                          aria-selected={chapterCardTab === 'content'}
                          className={chapterCardTab === 'content' ? 'chapter-detail-tab active' : 'chapter-detail-tab'}
                          onClick={() => setChapterCardTab('content')}
                        >
                          Tóm tắt &amp; đoạn gần nhất
                        </button>
                      </div>

                      {chapterCardTab === 'facts' && (
                        <div className="chapter-detail-panel" role="tabpanel">
                          {chapterFacts.length === 0 ? (
                            <p className="panel-desc" style={{ margin: '0.5rem 0 0' }}>
                              Chương này chưa có dữ kiện được lọc.
                            </p>
                          ) : (
                            <>
                              <div className="chapter-facts-view-bar">
                                <span className="muted-text">Hiển thị:</span>
                                <div className="vfb-layout-toggle" role="group" aria-label="Chế độ xem dữ kiện chương">
                                  <button
                                    type="button"
                                    className={chapterFactsViewMode === 'list' ? 'vfb-mode-btn active' : 'vfb-mode-btn'}
                                    onClick={() => setChapterFactsViewMode('list')}
                                  >
                                    Danh sách
                                  </button>
                                  <button
                                    type="button"
                                    className={chapterFactsViewMode === 'board' ? 'vfb-mode-btn active' : 'vfb-mode-btn'}
                                    onClick={() => setChapterFactsViewMode('board')}
                                  >
                                    Bảng thẻ
                                  </button>
                                </div>
                              </div>
                              {chapterFactsViewMode === 'board' ? (
                                <VisualFactsBoard
                                  facts={chapterFacts}
                                  latestChapterNumber={
                                    chapters.length > 0
                                      ? chapters[chapters.length - 1].number
                                      : activeChapter.number
                                  }
                                  title={`Thẻ dữ kiện Chương ${activeChapter.number}`}
                                  compact
                                  busyAction={busyAction}
                                  onOpenSource={(chapId, paraId) =>
                                    void handleOpenSourcePopup(chapId, paraId)
                                  }
                                  onReviewFact={(factId, decision) =>
                                    void handleReviewFact(factId, decision)
                                  }
                                />
                              ) : (
                                <ul className="chapter-list" style={{ marginTop: '0.5rem' }}>
                                  {chapterFacts.map((fact) => renderFactTierRow(fact, false, true))}
                                </ul>
                              )}
                            </>
                          )}
                        </div>
                      )}

                      {chapterCardTab === 'links' && (
                        <div className="chapter-detail-panel" role="tabpanel">
                          {linkedFacts.length === 0 ? (
                            <p className="panel-desc" style={{ margin: '0.5rem 0 0' }}>
                              Chưa có dữ kiện liên kết sang chương khác.
                            </p>
                          ) : (
                            <ul className="chapter-list" style={{ marginTop: '0.5rem' }}>
                              {linkedFacts.map((fact) => (
                                <li key={`linked-${fact.id}`} className="linked-fact-item">
                                  <div className="linked-fact-head">
                                    <span className="badge-tag">Chương {fact.chapter_number}</span>
                                    <button
                                      type="button"
                                      className="secondary-button compact-button"
                                      onClick={() => {
                                        setChapterCardTab('facts')
                                        void handleOpenChapter(fact.chapter_id, fact.paragraph_id ?? null, false)
                                      }}
                                    >
                                      Mở Ch.{fact.chapter_number}
                                    </button>
                                  </div>
                                  {renderFactTierRow(fact, false, false)}
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}

                      {chapterCardTab === 'content' && (
                        <div className="chapter-detail-panel" role="tabpanel">
                          <div className="snapshot-summary">
                            <strong>Tóm tắt nhanh:</strong>{' '}
                            {homeChapterSummary ||
                              (activeChapter.paragraphs[0]
                                ? `${activeChapter.paragraphs[0].content.slice(0, 180)}${
                                    activeChapter.paragraphs[0].content.length > 180 ? '…' : ''
                                  }`
                                : 'Chương này chưa có nội dung.')}{' '}
                            <span className="muted-text">({activeChapter.paragraphs.length} đoạn)</span>
                          </div>
                          {activeChapter.paragraphs.length > 0 && (
                            <div className="snapshot-recent-paras">
                              <strong>Vài đoạn gần nhất:</strong>
                              {activeChapter.paragraphs.slice(-3).map((para) => (
                                <p key={para.id} className="snapshot-recent-para">
                                  <span className="para-num">[{para.position}]</span>{' '}
                                  {para.content.length > 220
                                    ? `${para.content.slice(0, 217)}…`
                                    : para.content}
                                </p>
                              ))}
                            </div>
                          )}
                        </div>
                      )}
                    </>
                  )
                })()}
              </section>
            )}

            {activeTab === 'clues' && (
              <>
            <VisualFactsBoard
              facts={approvedFacts}
              latestChapterNumber={
                chapters.length > 0 ? chapters[chapters.length - 1].number : 0
              }
              busyAction={busyAction}
              onOpenSource={(chapId, paraId) => void handleOpenSourcePopup(chapId, paraId)}
              onReviewFact={(factId, decision) => void handleReviewFact(factId, decision)}
            />
            <KnowledgeMatrixPanel
              facts={approvedFacts}
              characters={characters}
              maxChapter={chapters.length > 0 ? chapters[chapters.length - 1].number : 1}
              onOpenSource={(chapId, paraId) => void handleOpenSourcePopup(chapId, paraId)}
            />

            <section className="panel-card">
              <div className="reader-header">
                <h2>
                  Cảnh báo manh mối bị quên ({forgottenClues?.forgotten_clues.length ?? 0})
                </h2>
                <form className="button-group" onSubmit={handleSaveClueThreshold}>
                  <label htmlFor="clue-threshold-input" className="story-picker-label">
                    Ngưỡng (chương):
                  </label>
                  <input
                    id="clue-threshold-input"
                    type="number"
                    min={1}
                    className="chapter-num-input"
                    value={thresholdInput}
                    onChange={(e) => setThresholdInput(e.target.value)}
                  />
                  <button
                    type="submit"
                    className="secondary-button"
                    disabled={busyAction !== null}
                  >
                    {busyAction === 'save-threshold' ? 'Đang lưu...' : 'Lưu ngưỡng'}
                  </button>
                </form>
              </div>

              {!forgottenClues || forgottenClues.forgotten_clues.length === 0 ? (
                <p className="panel-desc">
                  Chưa có manh mối nào quá ngưỡng {forgottenClues?.threshold ?? 10} chương mà chưa
                  trả.
                </p>
              ) : (
                <ul className="chapter-list">
                  {forgottenClues.forgotten_clues.map((clue) => (
                    <li key={clue.id} className="chapter-row">
                      <div className="chapter-meta">
                        <strong>{clue.content}</strong>
                        <span className="chapter-sub">
                          Đã qua {clue.chapters_elapsed} chương ({clueChapterLabel(clue)} /
                          mới nhất Ch. {clue.current_chapter})
                        </span>
                        {clue.evidence_status === 'needs_review' && (
                          <span className="missing-quote-warning" role="alert">
                            ⚠ Không xác định được đoạn chứa câu gốc sau khi nhập lại chương. Cần kiểm tra bằng chứng.
                          </span>
                        )}
                        {hasQuoteText(clue.quote_text) ? (
                          <span className="clue-quote">“{clue.quote_text}”</span>
                        ) : (
                          <span className="missing-quote-warning" role="alert">
                            ⚠ Thiếu câu gốc — manh mối này chưa có bằng chứng để đối chiếu.
                          </span>
                        )}
                      </div>
                      {clue.chapter_id && hasQuoteText(clue.quote_text) && (
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() => void handleOpenSourcePopup(clue.chapter_id!, clue.paragraph_id)}
                        >
                          Xem câu gốc
                        </button>
                      )}
                    </li>
                  ))}
                </ul>
              )}
            </section>

            <section className="panel-card">
              <div className="reader-header">
                <h2>
                  {clueFilter === 'pending'
                    ? 'Manh mối đang treo'
                    : clueFilter === 'overdue'
                      ? 'Manh mối quá hạn'
                      : clueFilter === 'postponed'
                        ? 'Manh mối tạm gác lại'
                        : 'Manh mối đã trả'}{' '}
                  ({clues.filter((c) => (c.lifecycle_state ?? c.status) === clueFilter).length})
                </h2>
                <div className="button-group">
                  <button
                    type="button"
                    className={clueFilter === 'pending' ? 'primary-button' : 'secondary-button'}
                    onClick={() => setClueFilter('pending')}
                  >
                    Treo ({clues.filter((c) => (c.lifecycle_state ?? c.status) === 'pending').length})
                  </button>
                  <button
                    type="button"
                    className={clueFilter === 'overdue' ? 'primary-button' : 'secondary-button'}
                    onClick={() => setClueFilter('overdue')}
                  >
                    Quá hạn ({clues.filter((c) => (c.lifecycle_state ?? c.status) === 'overdue').length})
                  </button>
                  <button
                    type="button"
                    className={clueFilter === 'postponed' ? 'primary-button' : 'secondary-button'}
                    onClick={() => setClueFilter('postponed')}
                  >
                    Gác lại ({clues.filter((c) => (c.lifecycle_state ?? c.status) === 'postponed').length})
                  </button>
                  <button
                    type="button"
                    className={clueFilter === 'resolved' ? 'primary-button' : 'secondary-button'}
                    onClick={() => setClueFilter('resolved')}
                  >
                    Đã trả ({clues.filter((c) => (c.lifecycle_state ?? c.status) === 'resolved').length})
                  </button>
                </div>
              </div>

              {(() => {
                const filteredClues = clues.filter(
                  (c) => (c.lifecycle_state ?? c.status) === clueFilter,
                )
                const frontClues = filteredClues.slice(0, FRONT_CLUE_LIMIT)
                const secondaryClues = filteredClues.slice(FRONT_CLUE_LIMIT)

                const groupByThread = (items: ClueItem[]) => {
                  const map = new Map<string, ClueItem[]>()
                  for (const item of items) {
                    const label = item.thread_name?.trim() || 'Chưa gắn tuyến'
                    const existing = map.get(label) ?? []
                    existing.push(item)
                    map.set(label, existing)
                  }
                  return Array.from(map.entries())
                }

                const renderClueRow = (clue: ClueItem) => (
                  <li key={clue.id} className="chapter-row">
                    <div className="chapter-meta">
                      <label style={{ display: 'flex', alignItems: 'center', gap: '0.45rem', cursor: 'pointer' }}>
                        <input
                          type="checkbox"
                          checked={selectedClueIds.includes(clue.id)}
                          onChange={(e) => {
                            if (e.target.checked) {
                              setSelectedClueIds((prev) => (prev.includes(clue.id) ? prev : [...prev, clue.id]))
                            } else {
                              setSelectedClueIds((prev) => prev.filter((id) => id !== clue.id))
                            }
                          }}
                        />
                        <strong>{clue.content}</strong>
                      </label>
                      <span className="chapter-sub">
                        {clueChapterLabel(clue)}
                        {clue.paragraph_position !== null
                          ? `, đoạn ${clue.paragraph_position}`
                          : ''}
                        {clue.due_chapter !== null && clue.due_chapter !== undefined
                          ? ` · Dự kiến trả Ch. ${clue.due_chapter}`
                          : ''}
                        {clue.postpone_reason
                          ? ` · Gác lại: ${clue.postpone_reason}`
                          : ''}
                        {clue.resolved_chapter !== null
                          ? ` · Đã trả ở chương ${clue.resolved_chapter}`
                          : ''}
                      </span>
                      {clue.evidence_status === 'needs_review' && (
                        <span className="missing-quote-warning" role="alert">
                          ⚠ Không xác định được đoạn chứa câu gốc sau khi nhập lại chương. Cần kiểm tra bằng chứng.
                        </span>
                      )}
                      {hasQuoteText(clue.quote_text) ? (
                        <span className="clue-quote">“{clue.quote_text}”</span>
                      ) : (
                        <span className="missing-quote-warning" role="alert">
                          ⚠ Thiếu câu gốc — manh mối này chưa có bằng chứng nên chưa xác nhận
                          trả được.
                        </span>
                      )}
                      {clue.status === 'pending' &&
                        clue.resolution_suggestion &&
                        !dismissedSuggestionKeys.includes(suggestionDismissKey(clue)) && (
                          <div className="clue-suggestion-box">
                            <strong>
                              Đề xuất chưa xác nhận — có thể đã trả ở Chương{' '}
                              {clue.resolution_suggestion.chapter_number}
                              {clue.resolution_suggestion.paragraph_position !== null &&
                              clue.resolution_suggestion.paragraph_position !== undefined
                                ? `, đoạn ${clue.resolution_suggestion.paragraph_position}`
                                : ', chưa rõ đoạn'}
                              :
                            </strong>{' '}
                            <span>{clue.resolution_suggestion.reason}</span>
                            {hasQuoteText(clue.resolution_suggestion.quote_text) ? (
                              <div className="clue-quote" style={{ marginTop: '0.2rem' }}>
                                “{clue.resolution_suggestion.quote_text}”
                              </div>
                            ) : (
                              <div
                                className="missing-quote-warning"
                                role="alert"
                                style={{ marginTop: '0.2rem' }}
                              >
                                ⚠ Thiếu câu gốc của đề xuất — chưa có bằng chứng để xác nhận trả.
                              </div>
                            )}
                            <div className="button-group" style={{ marginTop: '0.35rem' }}>
                              {hasQuoteText(clue.quote_text) &&
                                hasQuoteText(clue.resolution_suggestion.quote_text) && (
                                  <button
                                    type="button"
                                    className="primary-button compact-button"
                                    disabled={busyAction !== null}
                                    onClick={() =>
                                      void handleConfirmSuggestedClue(
                                        clue.id,
                                        clue.resolution_suggestion!.chapter_number,
                                      )
                                    }
                                  >
                                    Xác nhận đã trả (Ch.{' '}
                                    {clue.resolution_suggestion.chapter_number})
                                  </button>
                                )}
                              {hasQuoteText(clue.resolution_suggestion.quote_text) && (
                                <button
                                  type="button"
                                  className="secondary-button compact-button"
                                  disabled={busyAction !== null}
                                  onClick={() =>
                                    void handleOpenSourcePopup(
                                      clue.resolution_suggestion!.chapter_id,
                                      clue.resolution_suggestion!.paragraph_id ?? null,
                                    )
                                  }
                                >
                                  Xem bằng chứng đề xuất
                                </button>
                              )}
                              <button
                                type="button"
                                className="secondary-button compact-button"
                                disabled={busyAction !== null}
                                onClick={() =>
                                  setDismissedSuggestionKeys((prev) =>
                                    prev.includes(suggestionDismissKey(clue))
                                      ? prev
                                      : [...prev, suggestionDismissKey(clue)],
                                  )
                                }
                              >
                                Không phải
                              </button>
                            </div>
                          </div>
                        )}
                    </div>
                    <div className="button-group">
                      {clue.chapter_id && hasQuoteText(clue.quote_text) && (
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() =>
                            void handleOpenSourcePopup(clue.chapter_id!, clue.paragraph_id)
                          }
                        >
                          Xem câu gốc
                        </button>
                      )}
                      {clue.status === 'pending' && (
                        <>
                          {hasQuoteText(clue.quote_text) && (
                            <>
                              <input
                                type="number"
                                min={1}
                                className="chapter-num-input"
                                placeholder="Ch. trả"
                                aria-label="Số chương trả manh mối"
                                value={resolveInputs[clue.id] ?? ''}
                                onChange={(e) =>
                                  setResolveInputs((prev) => ({
                                    ...prev,
                                    [clue.id]: e.target.value,
                                  }))
                                }
                              />
                              <button
                                type="button"
                                className="primary-button"
                                disabled={busyAction !== null}
                                onClick={() => handleResolveClue(clue.id)}
                              >
                                Đánh dấu đã trả
                              </button>
                            </>
                          )}
                          <input
                            type="number"
                            min={1}
                            className="chapter-num-input"
                            placeholder="Hạn ch."
                            aria-label="Chương dự kiến trả"
                            value={dueInputs[clue.id] ?? (clue.due_chapter ? String(clue.due_chapter) : '')}
                            onChange={(e) =>
                              setDueInputs((prev) => ({ ...prev, [clue.id]: e.target.value }))
                            }
                          />
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() => {
                              const rawDue = dueInputs[clue.id] ?? ''
                              const numDue = rawDue.trim() ? Math.max(1, Math.trunc(Number(rawDue))) : null
                              void handleUpdateClueLifecycle(
                                clue.id,
                                Number.isFinite(numDue) ? numDue : null,
                                clue.postpone_reason ?? '',
                              )
                            }}
                          >
                            Đặt hạn
                          </button>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() =>
                              void handleUpdateClueLifecycle(
                                clue.id,
                                clue.due_chapter ?? null,
                                clue.postpone_reason ? '' : 'Tạm gác lại',
                              )
                            }
                          >
                            {clue.postpone_reason ? 'Mở lại treo' : 'Gác lại'}
                          </button>
                        </>
                      )}
                    </div>
                  </li>
                )

                if (filteredClues.length === 0) {
                  return <p className="panel-desc">Không có manh mối nào trong trạng thái này.</p>
                }

                return (
                  <>
                    <div className="button-group" style={{ marginTop: '0.5rem', flexWrap: 'wrap' }}>
                      <button
                        type="button"
                        className="secondary-button compact-button"
                        onClick={() => setSelectedClueIds(frontClues.map((c) => c.id))}
                      >
                        Chọn mặt tiền ({frontClues.length})
                      </button>
                      {selectedClueIds.length > 0 && (
                        <>
                          <button
                            type="button"
                            className="secondary-button compact-button"
                            onClick={() => setSelectedClueIds([])}
                          >
                            Bỏ chọn ({selectedClueIds.length})
                          </button>
                          <button
                            type="button"
                            className="primary-button compact-button"
                            disabled={busyAction !== null}
                            onClick={() => void handleBatchClues('resolve')}
                          >
                            Xác nhận đã trả hàng loạt ({selectedClueIds.length})
                          </button>
                          <button
                            type="button"
                            className="secondary-button compact-button"
                            disabled={busyAction !== null}
                            onClick={() => void handleBatchClues('postpone')}
                          >
                            Gác lại hàng loạt
                          </button>
                        </>
                      )}
                    </div>

                    {groupByThread(frontClues).map(([threadName, items]) => (
                      <div key={threadName} className="clue-thread-group">
                        <h3 style={{ margin: '0 0 0.45rem', fontSize: '0.98rem' }}>
                          Tuyến: {threadName} ({items.length})
                        </h3>
                        <ul className="chapter-list">{items.map(renderClueRow)}</ul>
                      </div>
                    ))}

                    {secondaryClues.length > 0 && (
                      <details
                        open={showSecondaryClues}
                        onToggle={(e) => setShowSecondaryClues(e.currentTarget.open)}
                        style={{ marginTop: '0.85rem' }}
                      >
                        <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
                          Hàng chờ phụ ({secondaryClues.length} manh mối ngoài mặt tiền tối đa {FRONT_CLUE_LIMIT})
                        </summary>
                        <ul className="chapter-list" style={{ marginTop: '0.5rem' }}>
                          {secondaryClues.map(renderClueRow)}
                        </ul>
                      </details>
                    )}
                  </>
                )
              })()}
            </section>
              </>
            )}

            {activeTab === 'characters' && (
              <CharacterDashboardPanel
                key={selectedStoryId}
                storyId={selectedStoryId}
                characters={characters}
                chapters={chapters}
                clues={clues}
                reviewQueue={reviewQueue}
                atChapter={milestoneChapter}
                onAtChapterChange={handleMilestoneChapterChange}
                detail={activeCharacter}
                busyAction={busyAction}
                onLoadCharacter={handleOpenCharacter}
                onClearDetail={() => setActiveCharacter(null)}
                onCharactersChanged={() => loadStoryDetails(selectedStoryId)}
                onOpenChapter={(chapterId) => void handleOpenChapter(chapterId)}
                onOpenSource={(chapterId, paragraphId) =>
                  void handleOpenSourcePopup(chapterId, paragraphId)
                }
              />
            )}

            {activeTab === 'clues' && (
              <>
            <section className="panel-card">
              <div className="reader-header">
                <h2>
                  Kiểm tra mâu thuẫn (
                  {contradictions.filter((a) => a.status === contradictionFilter).length})
                </h2>
                <div className="button-group">
                  <button
                    type="button"
                    className="primary-button"
                    disabled={busyAction !== null}
                    onClick={handleCheckContradictions}
                  >
                    {busyAction === 'check-contradictions'
                      ? 'Đang kiểm tra...'
                      : 'Chạy kiểm tra mâu thuẫn'}
                  </button>
                  <button
                    type="button"
                    className={contradictionFilter === 'open' ? 'primary-button' : 'secondary-button'}
                    onClick={() => setContradictionFilter('open')}
                  >
                    Cần xem ({contradictions.filter((a) => a.status === 'open').length})
                  </button>
                  <button
                    type="button"
                    className={
                      contradictionFilter === 'dismissed' ? 'primary-button' : 'secondary-button'
                    }
                    onClick={() => setContradictionFilter('dismissed')}
                  >
                    Đã bỏ qua ({contradictions.filter((a) => a.status === 'dismissed').length})
                  </button>
                </div>
              </div>

              {contradictionNotice && (
                <p className="panel-desc" role="status" style={{ fontWeight: 600 }}>
                  {contradictionNotice}
                </p>
              )}

              {contradictions.filter((a) => a.status === contradictionFilter).length === 0 ? (
                <p className="panel-desc">
                  {contradictionFilter === 'open'
                    ? 'Chưa phát hiện mâu thuẫn nào cần xem.'
                    : 'Chưa có cảnh báo nào được bỏ qua.'}
                </p>
              ) : (
                <ul className="chapter-list">
                  {contradictions
                    .filter((a) => a.status === contradictionFilter)
                    .map((alert) => {
                      const [olderEv, newerEv] =
                        alert.evidence_a.chapter_number <= alert.evidence_b.chapter_number
                          ? [alert.evidence_a, alert.evidence_b]
                          : [alert.evidence_b, alert.evidence_a]
                      return (
                        <li key={alert.id} className="chapter-row contradiction-card-row">
                          <div className="chapter-meta" style={{ width: '100%' }}>
                            <div style={{ display: 'flex', flexWrap: 'wrap', gap: '0.5rem', alignItems: 'center' }}>
                              <span className="badge-tag contradiction-type-badge">
                                Loại lỗi: {CONTRADICTION_RULE_LABELS[alert.rule_type] ?? alert.rule_type}
                              </span>
                              <strong>{alert.title}</strong>
                            </div>
                            <div className="contradiction-compare-grid">
                              <div className="contradiction-quote-box">
                                <div className="contradiction-quote-head">
                                  <strong>Câu cũ (Ch. {olderEv.chapter_number}, đoạn {olderEv.paragraph_position ?? '?'})</strong>
                                  <button
                                    type="button"
                                    className="secondary-button"
                                    disabled={busyAction !== null}
                                    onClick={() => void handleOpenSourcePopup(olderEv.chapter_id, olderEv.paragraph_id)}
                                  >
                                    Mở câu cũ
                                  </button>
                                </div>
                                <blockquote className="network-step-quote">“{olderEv.quote_text}”</blockquote>
                              </div>
                              <div className="contradiction-quote-box">
                                <div className="contradiction-quote-head">
                                  <strong>Câu mới (Ch. {newerEv.chapter_number}, đoạn {newerEv.paragraph_position ?? '?'})</strong>
                                  <button
                                    type="button"
                                    className="secondary-button"
                                    disabled={busyAction !== null}
                                    onClick={() => void handleOpenSourcePopup(newerEv.chapter_id, newerEv.paragraph_id)}
                                  >
                                    Mở câu mới
                                  </button>
                                </div>
                                <blockquote className="network-step-quote">“{newerEv.quote_text}”</blockquote>
                              </div>
                            </div>
                            {alert.dismiss_reason && (
                              <span className="chapter-sub">Lý do bỏ qua: {alert.dismiss_reason}</span>
                            )}
                          </div>
                          {alert.status === 'open' && (
                            <div className="button-group" style={{ flexWrap: 'wrap', width: '100%' }}>
                              <input
                                type="text"
                                className="search-input"
                                placeholder="Lý do hợp lý (hồi tưởng, giả chết...)"
                                aria-label="Lý do bỏ qua cảnh báo"
                                value={dismissReasons[alert.id] ?? ''}
                                onChange={(e) =>
                                  setDismissReasons((prev) => ({
                                    ...prev,
                                    [alert.id]: e.target.value,
                                  }))
                                }
                              />
                              <button
                                type="button"
                                className="secondary-button"
                                disabled={busyAction !== null}
                                onClick={() => handleDismissContradiction(alert.id)}
                              >
                                Bỏ qua (hợp lý)
                              </button>
                              <button
                                type="button"
                                className="primary-button"
                                disabled={busyAction !== null}
                                onClick={() => handleDismissContradiction(alert.id, 'Cố ý phục bút')}
                              >
                                Cố ý bỏ qua (phục bút)
                              </button>
                            </div>
                          )}
                        </li>
                      )
                    })}
                </ul>
              )}
            </section>

            <FastReviewQueuePanel
              storyId={selectedStoryId}
              reviewQueue={reviewQueue}
              characters={characters}
              busyAction={busyAction}
              reviewNotes={reviewNotes}
              onChangeNote={(factId, note) =>
                setReviewNotes((prev) => ({
                  ...prev,
                  [factId]: note,
                }))
              }
              onReviewFact={(factId, decision) => void handleReviewFact(factId, decision)}
              onOpenChapter={(chapId, paraId) => void handleOpenSourcePopup(chapId, paraId)}
              onReloadStory={() => loadStoryDetails(selectedStoryId)}
            />
            <ForeshadowingGapsPanel storyId={selectedStoryId} />
            <ConsistencyAndCandidatesPanel
              storyId={selectedStoryId}
              characters={characters}
              onReloadStory={() => loadStoryDetails(selectedStoryId)}
            />
              </>
            )}

            {activeTab === 'overview' && (
              <div className="overview-folds-group">
                <details className="overview-fold">
                  <summary className="overview-fold-summary">
                    <span className="overview-fold-title">Nhập chương &amp; Nạp dữ kiện</span>
                    <span className="overview-fold-badges">
                      {chapterQueueStatus && (chapterQueueStatus.queued + chapterQueueStatus.pending) > 0 && (
                        <span className="overview-fold-badge overview-fold-badge--warn">
                          {chapterQueueStatus.queued + chapterQueueStatus.pending} đang chờ
                        </span>
                      )}
                      <span className="overview-fold-badge">JSON · TXT · DOCX</span>
                    </span>
                  </summary>
                  <div className="overview-fold-body">
            <section className="panel-card">
              <h2>Nạp dữ kiện do Muse rút (tệp JSON)</h2>
              <p className="panel-desc">
                Mỗi dữ kiện phải khớp chính xác câu trích trong đoạn đã chỉ định. Bạn nên chạy
                thử 5 chương đầu trước khi nạp hàng loạt.
              </p>

              <div className="upload-controls">
                <FileDropzone
                  ariaLabel="Chọn tệp dữ kiện JSON"
                  accept=".json,application/json"
                  allowedExtensions={['.json']}
                  maxBytes={15 * 1024 * 1024}
                  multiple
                  helperText="Hỗ trợ nhiều tệp .json · tối đa 15 MB/tệp"
                  items={factEntries}
                  onItemsChange={(next) => {
                    setFactEntries(next)
                    setFactsImportResult(null)
                  }}
                  inspectFile={inspectFactsJsonFile}
                  disabled={busyAction !== null}
                />

                <label className="story-picker-label">
                  <input
                    type="checkbox"
                    checked={onlyFirst5Chapters}
                    onChange={(e) => setOnlyFirst5Chapters(e.target.checked)}
                  />{' '}
                  Chỉ nạp 5 chương đầu để duyệt chất lượng
                </label>

                <label className="story-picker-label">
                  <input
                    type="checkbox"
                    checked={replaceExistingFacts}
                    onChange={(e) => setReplaceExistingFacts(e.target.checked)}
                  />{' '}
                  Nạp thay thế bộ dữ kiện cũ &amp; dọn nhân vật cụm ghép
                </label>

                <button
                  type="button"
                  className="primary-button"
                  disabled={factEntries.length === 0 || busyAction !== null}
                  onClick={handleImportFacts}
                >
                  {busyAction === 'import-facts' ? 'Đang kiểm chứng...' : 'Nạp dữ kiện'}
                </button>
              </div>

              {factsImportResult && (
                <div className="report-box">
                  <p>
                    <strong>Kết quả kiểm chứng:</strong> lưu{' '}
                    <strong>{factsImportResult.accepted_count}</strong> dữ kiện hợp lệ, bỏ qua
                    trùng {factsImportResult.skipped_count}, loại{' '}
                    <strong>{factsImportResult.rejected_count}</strong> dữ kiện không khớp bằng
                    chứng
                    {factsImportResult.deferred_count > 0 &&
                      `, tạm hoãn ${factsImportResult.deferred_count} dữ kiện từ chương 6 trở đi để duyệt sau`}
                    {factsImportResult.replaced_count ? `, đã thay ${factsImportResult.replaced_count} dữ kiện cũ` : ''}
                    {factsImportResult.removed_compound_entities
                      ? `, đã dọn ${factsImportResult.removed_compound_entities} nhân vật cụm ghép`
                      : ''}
                    .
                  </p>
                  {factsImportResult.rejected.length > 0 && (
                    <div className="suspect-list">
                      <p className="suspect-title">Các dữ kiện bị loại:</p>
                      <ul>
                        {factsImportResult.rejected.map((item) => (
                          <li key={`${item.index}-${item.subject}`}>
                            Dòng #{item.index} ({item.subject} — {item.relation}): {item.reason}
                          </li>
                        ))}
                      </ul>
                    </div>
                  )}
                </div>
              )}
            </section>

            <section className="panel-card">
              <h2>Nhập truyện và tách chương</h2>
              <p className="panel-desc">
                Chọn một tệp chứa cả bộ truyện hoặc nhiều tệp chương lẻ (.txt, .docx, .md). Nên
                kiểm tra báo cáo tách trước khi nhập vào kho.
              </p>

              <div className="upload-controls">
                <FileDropzone
                  ariaLabel="Chọn tệp truyện"
                  accept=".txt,.md,.docx"
                  allowedExtensions={['.txt', '.md', '.docx']}
                  maxBytes={25 * 1024 * 1024}
                  multiple
                  helperText="Hỗ trợ kéo thả nhiều tệp .txt, .md, .docx · tối đa 25 MB/tệp"
                  items={chapterEntries}
                  onItemsChange={(next) => {
                    setChapterEntries(next)
                    setPreview(null)
                    setImportResult(null)
                  }}
                  inspectFile={inspectChapterFile}
                  disabled={busyAction !== null}
                />

                <label style={{ display: 'inline-flex', alignItems: 'center', gap: '0.45rem', fontSize: '0.92rem' }}>
                  <input
                    type="checkbox"
                    checked={chapterFirst5Only}
                    onChange={(e) => setChapterFirst5Only(e.target.checked)}
                  />
                  <span>Chạy thử 5 chương đầu trước (phần còn lại giữ trong hàng đợi)</span>
                </label>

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

              {chapterQueueStatus && (chapterQueueStatus.queued > 0 || chapterQueueStatus.pending > 0 || chapterQueueStatus.error > 0) && (
                <div className="report-box" style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: '0.75rem', flexWrap: 'wrap' }}>
                  <span>
                    <strong>Hàng đợi xử lý chương (lưu bền vững):</strong> Đã xong{' '}
                    <strong>{chapterQueueStatus.done}</strong>/{chapterQueueStatus.total} · Đang chờ{' '}
                    <strong>{chapterQueueStatus.queued + chapterQueueStatus.pending}</strong> · Lỗi{' '}
                    <strong>{chapterQueueStatus.error}</strong>
                  </span>
                  {(chapterQueueStatus.queued > 0 || chapterQueueStatus.pending > 0) && (
                    <button
                      type="button"
                      className="primary-button"
                      disabled={busyAction !== null}
                      onClick={() => void handleResumeChapterQueue()}
                    >
                      {busyAction === 'resume-queue' ? 'Đang chạy tiếp...' : 'Tiếp tục chạy hàng đợi'}
                    </button>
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
                  </div>
                </details>

                <details className="overview-fold">
                  <summary className="overview-fold-summary">
                    <span className="overview-fold-title">Danh sách chương trong kho</span>
                    <span className="overview-fold-badges">
                      <span className="overview-fold-badge">{chapters.length} chương</span>
                    </span>
                  </summary>
                  <div className="overview-fold-body">
            <section className="panel-card">
              <h2>Danh sách chương trong kho ({chapters.length})</h2>
              {chapters.length === 0 ? (
                <p className="panel-desc">Chưa có chương nào được nhập cho truyện này.</p>
              ) : (
                <ul className="chapter-list">
                  {chapters.map((chap) => (
                    <li
                      key={chap.id}
                      className="chapter-row chapter-row-clickable"
                      title="Bấm để xem dữ kiện chương · Chuột phải để đọc toàn văn"
                      onContextMenu={(e) => {
                        e.preventDefault()
                        e.stopPropagation()
                        const maxX = Math.max(8, window.innerWidth - 238)
                        const maxY = Math.max(8, window.innerHeight - 168)
                        setChapterListMenu({
                          id: chap.id,
                          number: chap.number,
                          title: chap.title,
                          x: Math.min(Math.max(8, e.clientX), maxX),
                          y: Math.min(Math.max(8, e.clientY), maxY),
                        })
                      }}
                    >
                      <button
                        type="button"
                        className="chapter-meta chapter-meta-btn"
                        disabled={busyAction !== null}
                        onClick={() => {
                          setChapterCardTab('facts')
                          void handleOpenChapter(chap.id, null, false)
                        }}
                      >
                        <strong>{chap.title}</strong>
                        <span className="chapter-sub">
                          {chap.paragraph_count} đoạn · {STATUS_LABELS[chap.status] ?? chap.status}
                          {chap.needs_review_count > 0 &&
                            ` · ${chap.needs_review_count} bằng chứng cần kiểm tra lại`}
                        </span>
                        {chap.error_message && (
                          <span className="chapter-error">{chap.error_message}</span>
                        )}
                      </button>
                      <div className="button-group">
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() => {
                            setChapterCardTab('facts')
                            void handleOpenChapter(chap.id, null, false)
                          }}
                        >
                          Xem dữ kiện
                        </button>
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
                      </div>
                    </li>
                  ))}
                </ul>
              )}
              {chapterListMenu && (
                <div
                  ref={chapterListMenuRef}
                  role="menu"
                  aria-label={`Tùy chọn Chương ${chapterListMenu.number}`}
                  className="chapter-context-menu"
                  style={{ left: `${chapterListMenu.x}px`, top: `${chapterListMenu.y}px` }}
                >
                  <div className="chapter-context-head">
                    Ch.{chapterListMenu.number}: {chapterListMenu.title}
                  </div>
                  <button
                    type="button"
                    role="menuitem"
                    className="chapter-context-item"
                    onClick={() => {
                      const cid = chapterListMenu.id
                      setChapterListMenu(null)
                      void handleOpenChapter(cid, null, true)
                    }}
                  >
                    Đọc toàn văn chương
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="chapter-context-item"
                    onClick={() => {
                      const cid = chapterListMenu.id
                      setChapterListMenu(null)
                      setChapterCardTab('facts')
                      void handleOpenChapter(cid, null, false)
                    }}
                  >
                    Xem dữ kiện chương
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    className="chapter-context-item"
                    onClick={() => {
                      const cid = chapterListMenu.id
                      setChapterListMenu(null)
                      setChapterCardTab('links')
                      void handleOpenChapter(cid, null, false)
                    }}
                  >
                    Xem liên kết nhiều chương
                  </button>
                </div>
              )}
            </section>
                  </div>
                </details>

                <details className="overview-fold">
                  <summary className="overview-fold-summary">
                    <span className="overview-fold-title">Nhật ký ghi theo lô &amp; Quay lui</span>
                    <span className="overview-fold-badges">
                      <span className="overview-fold-badge">Lịch sử nhập</span>
                    </span>
                  </summary>
                  <div className="overview-fold-body">
            <ImportBatchesPanel storyId={selectedStoryId} onRolledBack={() => void loadStoryDetails(selectedStoryId)} />
                  </div>
                </details>

                <details className="overview-fold">
                  <summary className="overview-fold-summary">
                    <span className="overview-fold-title">Sức khỏe truyện &amp; Lưới tuyến</span>
                    <span className="overview-fold-badges">
                      <span className="overview-fold-badge">{overview ? overview.pending_clue_count : 0} manh mối treo</span>
                    </span>
                  </summary>
                  <div className="overview-fold-body">
            <StoryHealthAndPlotPanel
              storyId={selectedStoryId}
              activeChapterId={activeChapter?.id ?? null}
              onOpenChapter={(chapId) => void handleOpenChapter(chapId)}
            />
                  </div>
                </details>

                <details className="overview-fold">
                  <summary className="overview-fold-summary">
                    <span className="overview-fold-title">Xuất dữ liệu, Phiên bản &amp; Quản lý kho</span>
                    <span className="overview-fold-badges">
                      <span className="overview-fold-badge">Sao lưu · Xóa</span>
                    </span>
                  </summary>
                  <div className="overview-fold-body">
            <ExportAndVersionsPanel
              storyId={selectedStoryId}
              onRolledBack={() => loadStoryDetails(selectedStoryId)}
            />
            <DropboxBackupPanel />
            {(() => {
              const currentStory = stories.find((s) => s.id === selectedStoryId)
              if (!currentStory) return null
              const chapterTotal = overview?.chapter_count ?? currentStory.chapter_count ?? 0
              return (
                <section className="panel-card danger-zone-card">
                  <div className="danger-zone-row">
                    <div>
                      <h2 style={{ marginBottom: '0.25rem' }}>Quản lý truyện đang xem</h2>
                      <p className="panel-desc" style={{ marginBottom: 0 }}>
                        Truyện <strong>{currentStory.title}</strong> hiện có <strong>{chapterTotal} chương</strong>. Xóa truyện sẽ xóa toàn bộ chương, dữ kiện và manh mối thuộc truyện này.
                      </p>
                    </div>
                    <button
                      type="button"
                      className="danger-button"
                      disabled={busyAction !== null}
                      onClick={() =>
                        handleRequestDeleteStory({
                          ...currentStory,
                          chapter_count: chapterTotal,
                        })
                      }
                    >
                      Xóa truyện này
                    </button>
                  </div>
                </section>
              )
            })()}
                  </div>
                </details>
              </div>
            )}
              </>
            )}
          </section>
          {isRightPanelVisible && activeChapter && (
            <ChapterSummarySidebar
              storyId={selectedStoryId}
              chapter={activeChapter}
              onOpenFullscreen={() => setIsFullscreenReader(true)}
              onSelectEntity={(entityId) => setSelectedInlineEntityId(entityId)}
              onClose={() => setRightPanelOpen(false)}
            />
          )}
          </div>
          )
        })()}
        {selectedInlineEntityId && activeChapter && (
          <EntitySlideOverDrawer
            storyId={selectedStoryId}
            entityId={selectedInlineEntityId}
            atChapter={activeChapter.number}
            onClose={() => setSelectedInlineEntityId(null)}
          />
        )}
      </main>

      <AppConfirmDialog
        open={pendingImportConfirm !== null}
        title={pendingImportConfirm === 'facts' ? 'Xác nhận nạp dữ kiện' : 'Xác nhận nhập chương'}
        message={
          pendingImportConfirm === 'facts'
            ? replaceExistingFacts
              ? `Thay thế toàn bộ dữ kiện cũ của truyện "${stories.find((story) => story.id === selectedStoryId)?.title ?? selectedStoryId}" bằng dữ kiện trong ${factEntries.length} tệp đã chọn? Chương truyện vẫn được giữ nguyên.`
              : `Nạp dữ kiện từ ${factEntries.length} tệp đã chọn vào truyện "${stories.find((story) => story.id === selectedStoryId)?.title ?? selectedStoryId}"?`
            : `Nhập ${selectedFiles.length} tệp chương vào truyện "${stories.find((story) => story.id === selectedStoryId)?.title ?? selectedStoryId}"?`
        }
        details={
          <ul className="app-confirm-file-list">
            {(pendingImportConfirm === 'facts' ? factEntries : chapterEntries).map((entry) => (
              <li key={entry.id}>{entry.name}</li>
            ))}
          </ul>
        }
        confirmLabel={pendingImportConfirm === 'facts' ? 'Xác nhận nạp dữ kiện' : 'Xác nhận nhập chương'}
        busy={busyAction === 'import' || busyAction === 'import-facts'}
        busyLabel="Đang nạp..."
        danger={pendingImportConfirm === 'facts' && replaceExistingFacts}
        onCancel={() => setPendingImportConfirm(null)}
        onConfirm={() => {
          if (pendingImportConfirm === 'facts') {
            void performFactsImport()
          } else {
            void performChapterImport()
          }
        }}
      />

      <CommandPalette
        open={commandPaletteOpen}
        onClose={() => setCommandPaletteOpen(false)}
        chapters={chapters}
        characters={characters}
        facts={approvedFacts}
        clues={clues}
        onSelectChapter={(cid) => {
          setActiveTab('overview')
          setChapterCardTab('facts')
          void handleOpenChapter(cid, null, false)
        }}
        onSelectCharacter={(charId) => {
          setActiveTab('characters')
          void handleOpenCharacter(charId)
        }}
        onSelectSource={(chapId, paraId) => {
          void handleOpenSourcePopup(chapId, paraId)
        }}
      />
      <DeleteStoryConfirmDialog
        story={storyPendingDelete}
        chapterCount={
          storyPendingDelete
            ? storyPendingDelete.id === selectedStoryId && overview
              ? overview.chapter_count
              : (storyPendingDelete.chapter_count ?? 0)
            : 0
        }
        deleting={busyAction === 'delete-story'}
        errorMessage={deleteStoryError}
        onCancel={() => {
          if (busyAction !== 'delete-story') {
            setStoryPendingDelete(null)
            setDeleteStoryError(null)
          }
        }}
        onConfirm={() => void handleConfirmDeleteStory()}
      />

      <SourceQuoteDialog
        detail={sourcePopup?.detail ?? null}
        highlightParagraphId={sourcePopup?.highlightParagraphId ?? null}
        onClose={handleCloseSourcePopup}
        onOpenDedicatedReader={(cid, pid) => {
          setSourcePopup(null)
          void handleOpenChapter(cid, pid, true)
        }}
      />

      {isFullscreenReader && activeChapter && (
        <FullscreenReader
          storyTitle={
            overview?.title ?? stories.find((s) => s.id === selectedStoryId)?.title ?? 'Truyện đang chọn'
          }
          chapter={activeChapter}
          highlightedParagraphId={highlightedParagraphId}
          theme={theme}
          hasOpenDrawer={Boolean(selectedInlineEntityId)}
          characters={characters}
          onToggleTheme={handleToggleTheme}
          onNavigateChapter={(cid) => void handleOpenChapter(cid, null, true)}
          onSelectEntity={(entityId) => setSelectedInlineEntityId(entityId)}
          onClose={() => setIsFullscreenReader(false)}
          onCreateClue={async (paraId, content, quoteText) => {
            if (!selectedStoryId || !activeChapter) return
            await createClue(selectedStoryId, {
              chapter_id: activeChapter.id,
              paragraph_id: paraId,
              content,
              quote_text: quoteText,
            })
            await loadStoryDetails(selectedStoryId)
          }}
          onAddKnowledge={async (charId, paraId, content, quoteText) => {
            if (!selectedStoryId || !activeChapter) return
            await addCharacterKnowledge(selectedStoryId, charId, {
              knowledge_content: content,
              chapter_id: activeChapter.id,
              paragraph_id: paraId,
              quote_text: quoteText,
            })
            await loadStoryDetails(selectedStoryId)
          }}
        />
      )}
      {reviewToast && (
        <div className="review-action-toast" role="status" aria-live="polite">
          <span className="review-action-toast-text">
            {reviewToast.decision === 'approved'
              ? `Đã duyệt: “${reviewToast.label}”`
              : reviewToast.decision === 'rejected'
                ? `Đã bỏ qua: “${reviewToast.label}”`
                : `Đã hoàn tác: “${reviewToast.label}”`}
          </span>
          {reviewToast.decision !== 'pending' && (
            <button
              type="button"
              className="secondary-button compact-button review-toast-undo-btn"
              onClick={() => {
                const { factId, previousStatus } = reviewToast
                setReviewToast(null)
                void handleReviewFact(factId, previousStatus)
              }}
            >
              Hoàn tác
            </button>
          )}
          <button
            type="button"
            className="review-toast-close"
            aria-label="Đóng thông báo"
            onClick={() => setReviewToast(null)}
          >
            ✕
          </button>
        </div>
      )}
    </div>
  )
}

export default App
