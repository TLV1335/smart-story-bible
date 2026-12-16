import { useCallback, useEffect, useState, type FormEvent, type MouseEvent } from 'react'
import { flushSync } from 'react-dom'
import {
  addCharacterKnowledge,
  askQuestion,
  batchUpdateClues,
  createCharacter,
  createClue,
  createStory,
  dismissContradiction,
  fetchAuthStatus,
  fetchChapterDetail,
  fetchChapterQueueStatus,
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
  updateCharacterAliases,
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
import { AgentGatewayAndGoalsPanel } from './components/AgentGatewayAndGoalsPanel'
import { ChapterSummarySidebar } from './components/ChapterSummarySidebar'
import { ChapterTreeSidebar } from './components/ChapterTreeSidebar'
import { CharacterNetworkPanel } from './components/CharacterNetworkPanel'
import { ConsistencyAndCandidatesPanel } from './components/ConsistencyAndCandidatesPanel'
import { DropboxBackupPanel } from './components/DropboxBackupPanel'
import { EntitySlideOverDrawer } from './components/EntitySlideOverDrawer'
import { ExportAndVersionsPanel } from './components/ExportAndVersionsPanel'
import { FastReviewQueuePanel } from './components/FastReviewQueuePanel'
import { ForeshadowingGapsPanel } from './components/ForeshadowingGapsPanel'
import { FullscreenReader } from './components/FullscreenReader'
import { ImportBatchesPanel } from './components/ImportBatchesPanel'
import { LinkedParagraphText } from './components/LinkedParagraphText'
import { StoryHealthAndPlotPanel } from './components/StoryHealthAndPlotPanel'
import { SystemSettingsPage } from './components/SystemSettingsPage'
import { Timeline2DView } from './components/Timeline2DView'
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
  core: 'Cốt lõi',
  milestone: 'Mốc',
  detail: 'Chi tiết chương',
}
const FRONT_CLUE_LIMIT = 20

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
  const [selectedFiles, setSelectedFiles] = useState<File[]>([])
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
  const [newCharName, setNewCharName] = useState('')
  const [newCharAliases, setNewCharAliases] = useState('')
  const [activeCharacter, setActiveCharacter] = useState<CharacterDetailResponse | null>(null)
  const [backlinkFilter, setBacklinkFilter] = useState<'all' | 'present' | 'mentioned_only'>('all')
  const [backlinkViewMode, setBacklinkViewMode] = useState<'summary' | 'important' | 'all'>('summary')
  const [includeDetailFacts, setIncludeDetailFacts] = useState(false)
  const [editAliasesInput, setEditAliasesInput] = useState('')
  const [clues, setClues] = useState<ClueItem[]>([])
  const [clueFilter, setClueFilter] = useState<'pending' | 'overdue' | 'postponed' | 'resolved'>('pending')
  const [selectedClueIds, setSelectedClueIds] = useState<string[]>([])
  const [showSecondaryClues, setShowSecondaryClues] = useState(false)
  const [dueInputs, setDueInputs] = useState<Record<string, string>>({})
  const [resolveInputs, setResolveInputs] = useState<Record<string, string>>({})
  const [forgottenClues, setForgottenClues] = useState<ForgottenCluesResponse | null>(null)
  const [thresholdInput, setThresholdInput] = useState('10')
  const [markingParagraphId, setMarkingParagraphId] = useState<string | null>(null)
  const [clueContentInput, setClueContentInput] = useState('')
  const [clueQuoteInput, setClueQuoteInput] = useState('')
  const [knowledgeParaId, setKnowledgeParaId] = useState<string | null>(null)
  const [knowledgeCharId, setKnowledgeCharId] = useState('')
  const [knowledgeContentInput, setKnowledgeContentInput] = useState('')
  const [knowledgeQuoteInput, setKnowledgeQuoteInput] = useState('')
  const [factsFile, setFactsFile] = useState<File | null>(null)
  const [onlyFirst5Chapters, setOnlyFirst5Chapters] = useState(true)
  const [replaceExistingFacts, setReplaceExistingFacts] = useState(false)
  const [factsImportResult, setFactsImportResult] = useState<FactImportResponse | null>(null)
  const [reviewQueue, setReviewQueue] = useState<FactItem[]>([])
  const [reviewNotes, setReviewNotes] = useState<Record<string, string>>({})
  const [contradictions, setContradictions] = useState<ContradictionAlertItem[]>([])
  const [contradictionFilter, setContradictionFilter] = useState<'open' | 'dismissed'>('open')
  const [contradictionNotice, setContradictionNotice] = useState<string | null>(null)
  const [dismissReasons, setDismissReasons] = useState<Record<string, string>>({})
  const [activeChapter, setActiveChapter] = useState<ChapterDetailResponse | null>(null)
  const [selectedInlineEntityId, setSelectedInlineEntityId] = useState<string | null>(null)
  const [highlightedParagraphId, setHighlightedParagraphId] = useState<string | null>(null)
  const [loadingStories, setLoadingStories] = useState(true)
  const [loadingOverview, setLoadingOverview] = useState(false)
  const [loadingChapter, setLoadingChapter] = useState(false)
  const [retryAction, setRetryAction] = useState<(() => void) | null>(null)
  const [busyAction, setBusyAction] = useState<string | null>(null)
  const [errorMessage, setErrorMessage] = useState<string | null>(null)
type WorkspaceTab = 'overview' | 'characters' | 'clues' | 'search' | 'timeline' | 'worldbuilding' | 'settings'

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
  const [newStoryTitle, setNewStoryTitle] = useState('')
  const [newStoryAuthor, setNewStoryAuthor] = useState('')
  const [serverOffline, setServerOffline] = useState(false)
  const [isFullscreenReader, setIsFullscreenReader] = useState(false)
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
      const [ov, chapList, charList, clueList, queueList, suggestions, forgottenData, alertList, embStatus] =
        await Promise.all([
          fetchStoryOverview(storyId),
          fetchChapters(storyId),
          fetchCharacters(storyId),
          fetchClues(storyId),
          fetchReviewQueue(storyId),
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
      setQaSuggestions(suggestions)
      setForgottenClues(forgottenData)
      setThresholdInput(String(forgottenData.threshold))
      setContradictions(alertList)
      setRetryAction(null)
      try {
        const lastCid = localStorage.getItem(`ssb:lastChapter:${storyId}`)
        if (lastCid && chapList.some((c) => c.id === lastCid)) {
          void fetchChapterDetail(storyId, lastCid)
            .then((detail) => setActiveChapter((prev) => prev ?? detail))
            .catch(() => {})
        }
      } catch {
        // Bỏ qua nếu bộ nhớ cục bộ bị chặn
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
    } catch {
      setServerOffline(true)
      setErrorMessage('Kho truyện trên máy nhà đang đóng hoặc chưa bật đường hầm.')
      setRetryAction(() => () => void loadAllStories())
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
    } catch {
      setServerOffline(true)
      setErrorMessage('Kho truyện trên máy nhà đang đóng hoặc chưa bật đường hầm.')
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
      setQaSuggestions([])
      setForgottenClues(null)
      setContradictions([])
      return
    }
    setPreview(null)
    setImportResult(null)
    setFactsImportResult(null)
    setSearchResult(null)
    setSemanticResult(null)
    setVectorIndexInfo(null)
    setQaAnswer(null)
    setActiveCharacter(null)
    setMarkingParagraphId(null)
    setKnowledgeParaId(null)
    setActiveChapter(null)
    setHighlightedParagraphId(null)
    setErrorMessage(null)
    void loadStoryDetails(selectedStoryId)
  }, [selectedStoryId, loadStoryDetails])

  useEffect(() => {
    if (!highlightedParagraphId || !activeChapter) return
    const target = document.getElementById(`para-${highlightedParagraphId}`)
    if (target) {
      target.scrollIntoView({ behavior: 'smooth', block: 'center' })
    }
  }, [highlightedParagraphId, activeChapter])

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
    const storyTitle = stories.find((s) => s.id === selectedStoryId)?.title ?? selectedStoryId
    if (!window.confirm(`Xác nhận nhập ${selectedFiles.length} tệp chương vào truyện "${storyTitle}"?`)) {
      return
    }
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
    openFullscreen = false,
  ) {
    if (!selectedStoryId) return
    setLoadingChapter(true)
    setErrorMessage(null)
    setRetryAction(null)
    try {
      const detail = await fetchChapterDetail(selectedStoryId, chapterId)
      if (paragraphId || activeTab === 'timeline' || activeTab === 'worldbuilding' || activeTab === 'settings') {
        setActiveTab('overview')
      }
      setActiveChapter(detail)
      setHighlightedParagraphId(paragraphId)
      setIsFullscreenReader(openFullscreen)
      try {
        localStorage.setItem(`ssb:lastChapter:${selectedStoryId}`, chapterId)
      } catch {
        // Bỏ qua nếu trình duyệt chặn bộ nhớ cục bộ
      }
      if (!openFullscreen) {
        window.setTimeout(() => {
          if (paragraphId) {
            document.getElementById(`para-${paragraphId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
          } else {
            document.getElementById('chapter-reader-section')?.scrollIntoView({ behavior: 'smooth', block: 'start' })
          }
        }, 60)
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không mở được nội dung chương.')
      setRetryAction(() => () => void handleOpenChapter(chapterId, paragraphId, openFullscreen))
    } finally {
      setLoadingChapter(false)
    }
  }

  function parseAliasesText(raw: string): string[] {
    return raw
      .split(',')
      .map((s) => s.trim())
      .filter(Boolean)
  }

  async function handleCreateCharacter(event: FormEvent) {
    event.preventDefault()
    if (!selectedStoryId || !newCharName.trim()) return
    setBusyAction('create-char')
    setErrorMessage(null)
    try {
      const created = await createCharacter(
        selectedStoryId,
        newCharName.trim(),
        parseAliasesText(newCharAliases),
      )
      setNewCharName('')
      setNewCharAliases('')
      await loadStoryDetails(selectedStoryId)
      const detail = await fetchCharacterDetail(selectedStoryId, created.id)
      setActiveCharacter(detail)
      setEditAliasesInput(detail.aliases.join(', '))
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không thêm được nhân vật.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleOpenCharacter(characterId: string) {
    if (!selectedStoryId) return
    setBusyAction(`char-${characterId}`)
    setErrorMessage(null)
    try {
      const detail = await fetchCharacterDetail(selectedStoryId, characterId, milestoneChapter, includeDetailFacts)
      setActiveCharacter(detail)
      setBacklinkViewMode('summary')
      setEditAliasesInput(detail.aliases.join(', '))
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tải được trang nhân vật.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleSaveAliases(event: FormEvent) {
    event.preventDefault()
    if (!selectedStoryId || !activeCharacter) return
    setBusyAction('save-aliases')
    setErrorMessage(null)
    try {
      await updateCharacterAliases(
        selectedStoryId,
        activeCharacter.id,
        parseAliasesText(editAliasesInput),
      )
      await loadStoryDetails(selectedStoryId)
      const detail = await fetchCharacterDetail(selectedStoryId, activeCharacter.id)
      setActiveCharacter(detail)
      setEditAliasesInput(detail.aliases.join(', '))
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không cập nhật được tên gọi khác.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleCreateClue(event: FormEvent, paragraphId: string) {
    event.preventDefault()
    if (!selectedStoryId || !activeChapter || !clueContentInput.trim()) return
    setBusyAction(`clue-${paragraphId}`)
    setErrorMessage(null)
    try {
      await createClue(selectedStoryId, {
        chapter_id: activeChapter.id,
        paragraph_id: paragraphId,
        content: clueContentInput.trim(),
        quote_text: clueQuoteInput.trim(),
      })
      setMarkingParagraphId(null)
      setClueContentInput('')
      setClueQuoteInput('')
      setClueFilter('pending')
      await loadStoryDetails(selectedStoryId)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tạo được manh mối.')
    } finally {
      setBusyAction(null)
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
    setBusyAction(`batch-${action}`)
    setErrorMessage(null)
    try {
      const res = await batchUpdateClues(selectedStoryId, {
        clue_ids: selectedClueIds,
        action,
        use_suggested: true,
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

  async function handleToggleIncludeDetailFacts(nextInclude: boolean) {
    setIncludeDetailFacts(nextInclude)
    if (!selectedStoryId || !activeCharacter) return
    setBusyAction('toggle-detail-facts')
    try {
      const detail = await fetchCharacterDetail(
        selectedStoryId,
        activeCharacter.id,
        milestoneChapter,
        nextInclude,
      )
      setActiveCharacter(detail)
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không tải được chi tiết chương.')
    } finally {
      setBusyAction(null)
    }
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

  async function handleImportFacts() {
    if (!selectedStoryId || !factsFile) return
    const storyTitle = stories.find((s) => s.id === selectedStoryId)?.title ?? selectedStoryId
    const confirmMsg = replaceExistingFacts
      ? `Xác nhận thay thế toàn bộ dữ kiện cũ của truyện "${storyTitle}" bằng tệp "${factsFile.name}"?`
      : `Xác nhận nạp dữ kiện từ tệp "${factsFile.name}" vào truyện "${storyTitle}"?`
    if (!window.confirm(confirmMsg)) {
      return
    }
    setBusyAction('import-facts')
    setErrorMessage(null)
    try {
      const result = await importFactsFile(
        selectedStoryId,
        factsFile,
        onlyFirst5Chapters,
        replaceExistingFacts,
      )
      setFactsImportResult(result)
      await loadStoryDetails(selectedStoryId)
      if (activeCharacter) {
        const detail = await fetchCharacterDetail(selectedStoryId, activeCharacter.id)
        setActiveCharacter(detail)
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không nạp được tệp dữ kiện.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleReviewFact(factId: string, decision: 'approved' | 'rejected') {
    if (!selectedStoryId) return
    setBusyAction(`review-${factId}`)
    setErrorMessage(null)
    try {
      await reviewFact(selectedStoryId, factId, decision, reviewNotes[factId] ?? '')
      await loadStoryDetails(selectedStoryId)
      if (activeCharacter) {
        const detail = await fetchCharacterDetail(selectedStoryId, activeCharacter.id)
        setActiveCharacter(detail)
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không lưu được quyết định duyệt.')
    } finally {
      setBusyAction(null)
    }
  }

  async function handleAddKnowledge(event: FormEvent, paragraphId: string) {
    event.preventDefault()
    if (!selectedStoryId || !activeChapter || !knowledgeCharId || !knowledgeContentInput.trim()) {
      return
    }
    setBusyAction(`know-${paragraphId}`)
    setErrorMessage(null)
    try {
      await addCharacterKnowledge(selectedStoryId, knowledgeCharId, {
        knowledge_content: knowledgeContentInput.trim(),
        chapter_id: activeChapter.id,
        paragraph_id: paragraphId,
        quote_text: knowledgeQuoteInput.trim(),
      })
      setKnowledgeParaId(null)
      setKnowledgeContentInput('')
      setKnowledgeQuoteInput('')
      if (activeCharacter && activeCharacter.id === knowledgeCharId) {
        const detail = await fetchCharacterDetail(selectedStoryId, activeCharacter.id)
        setActiveCharacter(detail)
      }
    } catch (err) {
      setErrorMessage(err instanceof Error ? err.message : 'Không lưu được tri thức nhân vật.')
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

      <main className="main-content">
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
        ) : (
          <div className={activeTab === 'timeline' ? 'workspace-with-tree timeline-active' : 'workspace-with-tree'}>
            <ChapterTreeSidebar
              storyId={selectedStoryId}
              storyTitle={
                overview?.title ?? stories.find((s) => s.id === selectedStoryId)?.title ?? 'Truyện đang chọn'
              }
              activeChapterId={activeChapter?.id ?? null}
              onSelectChapter={(cid) => void handleOpenChapter(cid)}
            />
            <section aria-live="polite" className="story-workspace">
            <div className="section-header">
              <h1>{overview?.title ?? 'Tổng quan truyện'}</h1>
              {(loadingOverview || loadingChapter) && (
                <span className="loading-note">
                  {loadingChapter ? 'Đang tải nội dung chương...' : 'Đang cập nhật số liệu...'}
                </span>
              )}
            </div>

            <div className="workspace-tabs" role="tablist" aria-label="Chuyển trang chức năng">
              {(
                [
                  { id: 'overview', label: 'Tổng quan & Quản lý' },
                  { id: 'characters', label: 'Nhân vật & Quan hệ' },
                  { id: 'clues', label: 'Manh mối & Dữ kiện' },
                  { id: 'search', label: 'Tìm kiếm & Hỏi đáp' },
                  { id: 'timeline', label: 'Dòng thời gian' },
                  { id: 'worldbuilding', label: 'Sổ tay mở rộng' },
                  { id: 'settings', label: 'Cài đặt' },
                ] as const
              ).map((tab) => (
                <button
                  key={tab.id}
                  type="button"
                  role="tab"
                  aria-selected={activeTab === tab.id}
                  className={activeTab === tab.id ? 'workspace-tab active' : 'workspace-tab'}
                  onClick={() => setActiveTab(tab.id)}
                >
                  {tab.label}
                </button>
              ))}
            </div>

            {chapters.length > 0 && (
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
                  onChange={(e) => {
                    const val = Number(e.target.value)
                    setMilestoneChapter(val)
                    if (activeCharacter && selectedStoryId) {
                      void fetchCharacterDetail(selectedStoryId, activeCharacter.id, val)
                        .then((d) => setActiveCharacter(d))
                        .catch(() => {})
                    }
                  }}
                />
                {milestoneChapter !== null && (
                  <button
                    type="button"
                    className="secondary-btn"
                    onClick={() => {
                      setMilestoneChapter(null)
                      if (activeCharacter && selectedStoryId) {
                        void fetchCharacterDetail(selectedStoryId, activeCharacter.id, null)
                          .then((d) => setActiveCharacter(d))
                          .catch(() => {})
                      }
                    }}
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
                <span className="stat-hint">Manh mối đã gieo chưa trả</span>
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
                              onClick={() => handleOpenChapter(cit.chapter_id, cit.paragraph_id)}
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
                            onClick={() => handleOpenChapter(hit.chapter_id, hit.paragraph_id)}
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
                            onClick={() => handleOpenChapter(hit.chapter_id, hit.paragraph_id)}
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
              <section id="chapter-reader-section" className="panel-card chapter-reader reader-prose">
                <div className="reader-header">
                  <div>
                    <span className="muted-text">Chương {activeChapter.number}</span>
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
                      onClick={() =>
                        activeChapter.prev_chapter_id &&
                        void handleOpenChapter(activeChapter.prev_chapter_id, null, false)
                      }
                    >
                      ← Chương trước
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      disabled={!activeChapter.next_chapter_id || busyAction !== null}
                      onClick={() => activeChapter.next_chapter_id && void handleOpenChapter(activeChapter.next_chapter_id)}
                    >
                      Chương sau →
                    </button>
                    <button
                      type="button"
                      className="secondary-button"
                      onClick={() => {
                        setActiveChapter(null)
                        setHighlightedParagraphId(null)
                      }}
                    >
                      Đóng chương
                    </button>
                  </div>
                </div>
                {activeChapter.paragraphs.length === 0 ? (
                  <p className="panel-desc">Chương này chưa có đoạn văn nào.</p>
                ) : (
                  <div className="reader-body">
                    {activeChapter.paragraphs.map((para) => {
                      const isTarget = para.id === highlightedParagraphId
                      const isMarking = markingParagraphId === para.id
                      return (
                        <div
                          key={para.id}
                          id={`para-${para.id}`}
                          className={isTarget ? 'reader-para paragraph-highlight' : 'reader-para'}
                        >
                          <div className="reader-para-row">
                            <p className="reader-para-text">
                              <span className="para-num">[{para.position}]</span>{' '}
                              <LinkedParagraphText
                                text={para.content}
                                entityLinks={activeChapter.entity_links ?? []}
                                onSelectEntity={(entityId) => setSelectedInlineEntityId(entityId)}
                              />
                              {para.has_clue && <span className="para-tag clue">Manh mối</span>}
                              {para.has_fact && <span className="para-tag fact">Dữ kiện</span>}
                            </p>
                            <div className="button-group">
                              <button
                                type="button"
                                className="secondary-button compact-button"
                                onClick={() => {
                                  if (isMarking) {
                                    setMarkingParagraphId(null)
                                  } else {
                                    setMarkingParagraphId(para.id)
                                    setKnowledgeParaId(null)
                                    setClueContentInput('')
                                    setClueQuoteInput(para.content)
                                  }
                                }}
                              >
                                {isMarking ? 'Hủy' : 'Đánh dấu manh mối'}
                              </button>
                              {characters.length > 0 && (
                                <button
                                  type="button"
                                  className="secondary-button compact-button"
                                  onClick={() => {
                                    if (knowledgeParaId === para.id) {
                                      setKnowledgeParaId(null)
                                    } else {
                                      setKnowledgeParaId(para.id)
                                      setMarkingParagraphId(null)
                                      setKnowledgeCharId(activeCharacter?.id ?? characters[0].id)
                                      setKnowledgeContentInput('')
                                      setKnowledgeQuoteInput(para.content)
                                    }
                                  }}
                                >
                                  {knowledgeParaId === para.id ? 'Hủy' : 'Ghi điều nhân vật biết'}
                                </button>
                              )}
                            </div>
                          </div>

                          {knowledgeParaId === para.id && (
                            <form
                              className="clue-mark-form"
                              onSubmit={(e) => handleAddKnowledge(e, para.id)}
                            >
                              <select
                                className="story-select"
                                aria-label="Chọn nhân vật biết thông tin"
                                value={knowledgeCharId}
                                onChange={(e) => setKnowledgeCharId(e.target.value)}
                              >
                                {characters.map((ch) => (
                                  <option key={ch.id} value={ch.id}>
                                    {ch.primary_name}
                                  </option>
                                ))}
                              </select>
                              <input
                                type="text"
                                className="search-input"
                                value={knowledgeContentInput}
                                onChange={(e) => setKnowledgeContentInput(e.target.value)}
                                placeholder="Điều nhân vật đã biết từ đoạn này..."
                                aria-label="Điều nhân vật đã biết"
                              />
                              <input
                                type="text"
                                className="search-input"
                                value={knowledgeQuoteInput}
                                onChange={(e) => setKnowledgeQuoteInput(e.target.value)}
                                placeholder="Câu gốc bằng chứng..."
                                aria-label="Câu gốc tri thức"
                              />
                              <button
                                type="submit"
                                className="primary-button"
                                disabled={!knowledgeContentInput.trim() || busyAction !== null}
                              >
                                {busyAction === `know-${para.id}` ? 'Đang lưu...' : 'Lưu tri thức'}
                              </button>
                            </form>
                          )}

                          {isMarking && (
                            <form
                              className="clue-mark-form"
                              onSubmit={(e) => handleCreateClue(e, para.id)}
                            >
                              <input
                                type="text"
                                className="search-input"
                                value={clueContentInput}
                                onChange={(e) => setClueContentInput(e.target.value)}
                                placeholder="Nội dung manh mối cần theo dõi..."
                                aria-label="Nội dung manh mối"
                              />
                              <input
                                type="text"
                                className="search-input"
                                value={clueQuoteInput}
                                onChange={(e) => setClueQuoteInput(e.target.value)}
                                placeholder="Câu gốc bằng chứng trong đoạn..."
                                aria-label="Câu gốc bằng chứng"
                              />
                              <button
                                type="submit"
                                className="primary-button"
                                disabled={!clueContentInput.trim() || busyAction !== null}
                              >
                                {busyAction === `clue-${para.id}` ? 'Đang lưu...' : 'Lưu manh mối'}
                              </button>
                            </form>
                          )}
                        </div>
                      )
                    })}
                  </div>
                )}

                {activeChapter.facts && activeChapter.facts.length > 0 && (
                  <div className="char-facts-section" style={{ marginTop: '1rem' }}>
                    <h3>Dữ kiện trong chương ({activeChapter.facts.length})</h3>
                    <p className="panel-desc">
                      Hiển thị cả dữ kiện cốt lõi, mốc và chi tiết chương. Tác giả có thể ghim mức để không bị ghi đè khi nạp lại.
                    </p>
                    <ul className="chapter-list">
                      {activeChapter.facts.map((fact) => (
                        <li key={fact.id} className="chapter-row">
                          <div className="chapter-meta">
                            <strong>
                              {fact.subject} — {fact.relation}
                              {fact.object ? ` — ${fact.object}` : ''}
                            </strong>
                            <span className="chapter-sub">
                              <span className="badge-tag">
                                {FACT_TIER_LABELS[fact.fact_tier ?? 'core'] ?? 'Cốt lõi'}
                              </span>
                              {fact.is_tier_pinned && (
                                <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                                  Đã ghim
                                </span>
                              )}
                              {fact.paragraph_position !== null ? ` · Đoạn ${fact.paragraph_position}` : ''}
                            </span>
                            <span className="clue-quote">“{fact.quote_text}”</span>
                          </div>
                          <div className="button-group">
                            <select
                              className="story-select"
                              aria-label={`Chọn mức dữ kiện ${fact.subject}`}
                              value={fact.fact_tier ?? 'core'}
                              disabled={busyAction !== null}
                              onChange={(e) =>
                                void handlePinFactTier(
                                  fact.id,
                                  e.target.value as 'core' | 'milestone' | 'detail',
                                  true,
                                )
                              }
                            >
                              <option value="core">Cốt lõi</option>
                              <option value="milestone">Mốc</option>
                              <option value="detail">Chi tiết chương</option>
                            </select>
                            {fact.is_tier_pinned && (
                              <button
                                type="button"
                                className="secondary-button compact-button"
                                disabled={busyAction !== null}
                                onClick={() =>
                                  void handlePinFactTier(
                                    fact.id,
                                    (fact.fact_tier as 'core' | 'milestone' | 'detail') ?? 'core',
                                    false,
                                  )
                                }
                              >
                                Bỏ ghim
                              </button>
                            )}
                          </div>
                        </li>
                      ))}
                    </ul>
                  </div>
                )}
              </section>
            )}

            {activeTab === 'clues' && (
              <>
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
                          Đã qua {clue.chapters_elapsed} chương (gieo Ch. {clue.planted_chapter} /
                          mới nhất Ch. {clue.current_chapter})
                        </span>
                        {clue.quote_text && (
                          <span className="clue-quote">“{clue.quote_text}”</span>
                        )}
                      </div>
                      {clue.chapter_id && (
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() => handleOpenChapter(clue.chapter_id!, clue.paragraph_id)}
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
                        {clue.planted_chapter !== null
                          ? `Gieo ở chương ${clue.planted_chapter}`
                          : 'Gieo thủ công'}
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
                      {clue.quote_text && (
                        <span className="clue-quote">“{clue.quote_text}”</span>
                      )}
                      {clue.status === 'pending' && clue.resolution_suggestion && (
                        <div className="clue-suggestion-box">
                          <strong>
                            Đề xuất đã trả ở Chương {clue.resolution_suggestion.chapter_number}:
                          </strong>{' '}
                          <span>{clue.resolution_suggestion.reason}</span>
                          <div className="clue-quote" style={{ marginTop: '0.2rem' }}>
                            “{clue.resolution_suggestion.quote_text}”
                          </div>
                          <div className="button-group" style={{ marginTop: '0.35rem' }}>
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
                              Xác nhận đã trả (Ch. {clue.resolution_suggestion.chapter_number})
                            </button>
                            <button
                              type="button"
                              className="secondary-button compact-button"
                              disabled={busyAction !== null}
                              onClick={() =>
                                void handleOpenChapter(
                                  clue.resolution_suggestion!.chapter_id,
                                  clue.resolution_suggestion!.paragraph_id ?? null,
                                )
                              }
                            >
                              Xem bằng chứng đề xuất
                            </button>
                          </div>
                        </div>
                      )}
                    </div>
                    <div className="button-group">
                      {clue.chapter_id && (
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() =>
                            handleOpenChapter(clue.chapter_id!, clue.paragraph_id)
                          }
                        >
                          Xem câu gốc
                        </button>
                      )}
                      {clue.status === 'pending' && (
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
              <>
            <section className="panel-card">
              <h2>Nhân vật và tên gọi khác ({characters.length})</h2>
              <form className="char-form" onSubmit={handleCreateCharacter}>
                <input
                  type="text"
                  className="search-input"
                  value={newCharName}
                  onChange={(e) => setNewCharName(e.target.value)}
                  placeholder="Tên chính của nhân vật..."
                  aria-label="Tên chính nhân vật"
                />
                <input
                  type="text"
                  className="search-input"
                  value={newCharAliases}
                  onChange={(e) => setNewCharAliases(e.target.value)}
                  placeholder="Tên gọi khác (cách nhau bằng dấu phẩy)..."
                  aria-label="Tên gọi khác"
                />
                <button
                  type="submit"
                  className="primary-button"
                  disabled={!newCharName.trim() || busyAction !== null}
                >
                  {busyAction === 'create-char' ? 'Đang thêm...' : 'Thêm nhân vật'}
                </button>
              </form>

              {characters.length === 0 ? (
                <p className="panel-desc">Chưa khai nhân vật nào cho truyện này.</p>
              ) : (
                <>
                  <ul className="chapter-list">
                    {characters
                      .filter((char) => !char.is_suspect)
                      .map((char) => (
                        <li key={char.id} className="chapter-row">
                          <div className="chapter-meta">
                            <strong>{char.primary_name}</strong>
                            <span className="chapter-sub">
                              {char.aliases.length > 0
                                ? `Tên gọi khác: ${char.aliases.join(', ')} · `
                                : ''}
                              <button
                                type="button"
                                className="inline-entity-link"
                                onClick={() => handleOpenCharacter(char.id)}
                                title="Bấm để xem các chương và câu gốc nhắc tới"
                              >
                                Được nhắc {char.total_mentions} lần
                              </button>
                              {char.first_chapter !== null && char.last_chapter !== null
                                ? ` · Chương ${char.first_chapter} → ${char.last_chapter}`
                                : ''}
                            </span>
                          </div>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() => handleOpenCharacter(char.id)}
                          >
                            Trang nhân vật
                          </button>
                        </li>
                      ))}
                  </ul>
                  {characters.some((char) => char.is_suspect) && (
                    <details style={{ marginTop: '0.85rem' }}>
                      <summary style={{ cursor: 'pointer', fontWeight: 600 }}>
                        Hàng chờ nhân vật nghi ngờ / 0 lần nhắc (
                        {characters.filter((char) => char.is_suspect).length})
                      </summary>
                      <ul className="chapter-list" style={{ marginTop: '0.5rem' }}>
                        {characters
                          .filter((char) => char.is_suspect)
                          .map((char) => (
                            <li key={char.id} className="chapter-row">
                              <div className="chapter-meta">
                                <strong>{char.primary_name}</strong>
                                <span className="chapter-sub">
                                  {char.suspect_reason || 'Nghi ngờ'} · Được nhắc {char.total_mentions} lần
                                </span>
                              </div>
                              <button
                                type="button"
                                className="secondary-button"
                                disabled={busyAction !== null}
                                onClick={() => handleOpenCharacter(char.id)}
                              >
                                Xem chi tiết
                              </button>
                            </li>
                          ))}
                      </ul>
                    </details>
                  )}
                </>
              )}
            </section>

            {activeCharacter && (
              <section className="panel-card">
                <div className="reader-header">
                  <h2>Trang nhân vật: {activeCharacter.primary_name}</h2>
                  <button
                    type="button"
                    className="secondary-button"
                    onClick={() => setActiveCharacter(null)}
                  >
                    Đóng
                  </button>
                </div>

                <p className="panel-desc">
                  Thống kê theo lượt nhắc tên (bao gồm tên gọi khác). Một lần được nhắc tên chưa
                  tự xác nhận nhân vật có mặt thực sự trong cảnh.
                </p>

                <div className="stats-grid">
                  <article className="stat-card">
                    <span className="stat-label">Chương đầu được nhắc</span>
                    <strong className="stat-value">
                      {activeCharacter.first_chapter !== null
                        ? `Ch. ${activeCharacter.first_chapter}`
                        : '—'}
                    </strong>
                  </article>
                  <article className="stat-card">
                    <span className="stat-label">Chương gần nhất</span>
                    <strong className="stat-value">
                      {activeCharacter.last_chapter !== null
                        ? `Ch. ${activeCharacter.last_chapter}`
                        : '—'}
                    </strong>
                  </article>
                  <article className="stat-card">
                    <span className="stat-label">Tổng số lần được nhắc</span>
                    <strong className="stat-value">{activeCharacter.total_mentions}</strong>
                  </article>
                </div>

                <form className="char-form alias-edit-form" onSubmit={handleSaveAliases}>
                  <input
                    type="text"
                    className="search-input"
                    value={editAliasesInput}
                    onChange={(e) => setEditAliasesInput(e.target.value)}
                    placeholder="Tên gọi khác (cách nhau bằng dấu phẩy)..."
                    aria-label="Sửa tên gọi khác"
                  />
                  <button
                    type="submit"
                    className="secondary-button"
                    disabled={busyAction !== null}
                  >
                    {busyAction === 'save-aliases' ? 'Đang lưu...' : 'Lưu tên gọi khác'}
                  </button>
                </form>

                <div className="char-detail-cols">
                  <div>
                    <h3>Các chương có nhắc tên ({activeCharacter.chapters.length})</h3>
                    {activeCharacter.chapters.length === 0 ? (
                      <p className="panel-desc">Chưa thấy lượt nhắc nào.</p>
                    ) : (
                      <ul className="chapter-list">
                        {activeCharacter.chapters.map((ch) => (
                          <li key={ch.chapter_id} className="chapter-row">
                            <span>
                              <strong>{ch.title}</strong> ({ch.mention_count} lần)
                            </span>
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={busyAction !== null}
                              onClick={() => handleOpenChapter(ch.chapter_id)}
                            >
                              Đọc chương
                            </button>
                          </li>
                        ))}
                      </ul>
                    )}

                  </div>

                  <div>
                    <h3>Nhân vật hay được nhắc cùng ({activeCharacter.co_mentions.length})</h3>
                    {activeCharacter.co_mentions.length === 0 ? (
                      <p className="panel-desc">Chưa có nhân vật nào được nhắc cùng.</p>
                    ) : (
                      <ul className="chapter-list">
                        {activeCharacter.co_mentions.map((co) => (
                          <li key={co.character_id} className="chapter-row">
                            <span>
                              <strong>{co.primary_name}</strong>
                            </span>
                            <span className="chapter-sub">
                              {co.shared_paragraphs} đoạn chung · {co.shared_chapters} chương chung
                            </span>
                          </li>
                        ))}
                      </ul>
                    )}
                  </div>
                </div>

                {(() => {
                  const allBacklinks = activeCharacter.backlinks ?? []
                  const presentCount = allBacklinks.filter((b) => b.presence_type === 'present').length
                  const mentionedCount = allBacklinks.length - presentCount
                  const importantList = allBacklinks.filter(
                    (b) => b.is_important || b.presence_type === 'present',
                  )
                  const visibleList =
                    backlinkViewMode === 'important'
                      ? importantList.filter((b) => backlinkFilter === 'all' || b.presence_type === backlinkFilter)
                      : allBacklinks.filter((b) => backlinkFilter === 'all' || b.presence_type === backlinkFilter)

                  return (
                    <div className="char-facts-section">
                      <h3>Liên kết ngược ({allBacklinks.length})</h3>
                      <div className="backlink-summary-bar">
                        <span>
                          Tóm tắt: <strong>{presentCount}</strong> đoạn có mặt thật ·{' '}
                          <strong>{mentionedCount}</strong> đoạn chỉ nhắc tên ·{' '}
                          <strong>{importantList.length}</strong> đoạn quan trọng
                        </span>
                        <div className="button-group">
                          <button
                            type="button"
                            className={backlinkViewMode === 'important' ? 'primary-button compact-button' : 'secondary-button compact-button'}
                            onClick={() => setBacklinkViewMode('important')}
                          >
                            Mở đoạn quan trọng ({importantList.length})
                          </button>
                          <button
                            type="button"
                            className={backlinkViewMode === 'all' ? 'primary-button compact-button' : 'secondary-button compact-button'}
                            onClick={() => setBacklinkViewMode('all')}
                          >
                            Xem tất cả ({allBacklinks.length})
                          </button>
                          {backlinkViewMode !== 'summary' && (
                            <button
                              type="button"
                              className="secondary-button compact-button"
                              onClick={() => setBacklinkViewMode('summary')}
                            >
                              Thu gọn
                            </button>
                          )}
                        </div>
                      </div>

                      {backlinkViewMode !== 'summary' && (
                        <div style={{ marginTop: '0.6rem' }}>
                          <div className="button-group" style={{ marginBottom: '0.5rem' }}>
                            <button
                              type="button"
                              className={backlinkFilter === 'all' ? 'primary-button compact-button' : 'secondary-button compact-button'}
                              onClick={() => setBacklinkFilter('all')}
                            >
                              Tất cả
                            </button>
                            <button
                              type="button"
                              className={backlinkFilter === 'present' ? 'primary-button compact-button' : 'secondary-button compact-button'}
                              onClick={() => setBacklinkFilter('present')}
                            >
                              Có mặt thật
                            </button>
                            <button
                              type="button"
                              className={backlinkFilter === 'mentioned_only' ? 'primary-button compact-button' : 'secondary-button compact-button'}
                              onClick={() => setBacklinkFilter('mentioned_only')}
                            >
                              Chỉ nhắc tên
                            </button>
                          </div>
                          {visibleList.length === 0 ? (
                            <p className="panel-desc">Chưa có liên kết ngược nào khớp bộ lọc.</p>
                          ) : (
                            <ul className="backlinks-grid">
                              {visibleList.map((b) => (
                                <li key={`${b.paragraph_id}`} className="chapter-row">
                                  <div className="chapter-meta">
                                    <span>
                                      <strong>
                                        Chương {b.chapter_number}, đoạn {b.paragraph_position}
                                      </strong>{' '}
                                      <span className="badge-tag">
                                        {b.presence_type === 'present' ? 'Có mặt thật' : 'Chỉ nhắc tên'}
                                      </span>
                                      {b.location_name && (
                                        <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                                          {b.location_name}
                                        </span>
                                      )}
                                    </span>
                                    <span className="clue-quote">“{b.excerpt}”</span>
                                  </div>
                                  <button
                                    type="button"
                                    className="secondary-button compact-button"
                                    disabled={busyAction !== null}
                                    onClick={() => void handleOpenChapter(b.chapter_id, b.paragraph_id)}
                                  >
                                    Mở đoạn gốc
                                  </button>
                                </li>
                              ))}
                            </ul>
                          )}
                        </div>
                      )}
                    </div>
                  )
                })()}

                <div className="char-facts-section">
                  <h3>Điều nhân vật đã biết ({activeCharacter.knowledge.length})</h3>
                  {activeCharacter.knowledge.length === 0 ? (
                    <p className="panel-desc">
                      Chưa ghi nhận điều nào nhân vật này biết. Mở một chương gốc và bấm "Ghi điều
                      nhân vật biết" ở đoạn liên quan.
                    </p>
                  ) : (
                    <ul className="chapter-list">
                      {activeCharacter.knowledge.map((item) => (
                        <li key={item.id} className="chapter-row">
                          <div className="chapter-meta">
                            <strong>{item.knowledge_content}</strong>
                            <span className="chapter-sub">
                              Biết từ chương {item.known_from_chapter}
                              {item.paragraph_position !== null
                                ? `, đoạn ${item.paragraph_position}`
                                : ''}
                            </span>
                            <span className="clue-quote">“{item.quote_text}”</span>
                          </div>
                          <button
                            type="button"
                            className="secondary-button"
                            disabled={busyAction !== null}
                            onClick={() =>
                              handleOpenChapter(item.chapter_id, item.paragraph_id)
                            }
                          >
                            Xem câu gốc
                          </button>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>

                <div className="char-facts-section">
                  <div className="reader-header">
                    <h3>Dữ kiện cốt lõi &amp; mốc ({activeCharacter.facts.length})</h3>
                    <button
                      type="button"
                      className={includeDetailFacts ? 'primary-button compact-button' : 'secondary-button compact-button'}
                      disabled={busyAction !== null}
                      onClick={() => void handleToggleIncludeDetailFacts(!includeDetailFacts)}
                    >
                      {includeDetailFacts ? 'Ẩn chi tiết chương' : 'Hiện thêm chi tiết chương'}
                    </button>
                  </div>
                  {activeCharacter.facts.length === 0 ? (
                    <p className="panel-desc">Chưa có dữ kiện cốt lõi/mốc nào cho nhân vật này.</p>
                  ) : (
                    <ul className="chapter-list">
                      {activeCharacter.facts.map((fact) => (
                        <li key={fact.id} className="chapter-row">
                          <div className="chapter-meta">
                            <strong>
                              {fact.subject} — {fact.relation}
                              {fact.object ? ` — ${fact.object}` : ''}
                            </strong>
                            <span className="chapter-sub">
                              <span className="badge-tag">
                                {FACT_TIER_LABELS[fact.fact_tier ?? 'core'] ?? 'Cốt lõi'}
                              </span>
                              {fact.is_tier_pinned && (
                                <span className="badge-tag" style={{ marginLeft: '0.3rem' }}>
                                  Đã ghim
                                </span>
                              )}{' '}
                              · Chương {fact.chapter_number}
                              {fact.paragraph_position !== null
                                ? `, đoạn ${fact.paragraph_position}`
                                : ''}
                            </span>
                            <span className="clue-quote">“{fact.quote_text}”</span>
                          </div>
                          <div className="button-group">
                            <select
                              className="story-select"
                              aria-label={`Chọn mức dữ kiện ${fact.subject}`}
                              value={fact.fact_tier ?? 'core'}
                              disabled={busyAction !== null}
                              onChange={(e) =>
                                void handlePinFactTier(
                                  fact.id,
                                  e.target.value as 'core' | 'milestone' | 'detail',
                                  true,
                                )
                              }
                            >
                              <option value="core">Cốt lõi</option>
                              <option value="milestone">Mốc</option>
                              <option value="detail">Chi tiết chương</option>
                            </select>
                            <button
                              type="button"
                              className="secondary-button"
                              disabled={busyAction !== null}
                              onClick={() =>
                                handleOpenChapter(fact.chapter_id, fact.paragraph_id)
                              }
                            >
                              Xem câu gốc
                            </button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                </div>
              </section>
            )}
            <CharacterNetworkPanel storyId={selectedStoryId} atChapter={milestoneChapter} />
              </>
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
                                    onClick={() => handleOpenChapter(olderEv.chapter_id, olderEv.paragraph_id)}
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
                                    onClick={() => handleOpenChapter(newerEv.chapter_id, newerEv.paragraph_id)}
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
              onOpenChapter={(chapId, paraId) => void handleOpenChapter(chapId, paraId)}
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
              <>
            <section className="panel-card">
              <h2>Nạp dữ kiện do Muse rút (tệp JSON)</h2>
              <p className="panel-desc">
                Mỗi dữ kiện phải khớp chính xác câu trích trong đoạn đã chỉ định. Bạn nên chạy
                thử 5 chương đầu trước khi nạp hàng loạt.
              </p>

              <div className="upload-controls">
                <input
                  type="file"
                  accept=".json,application/json"
                  aria-label="Chọn tệp dữ kiện JSON"
                  onChange={(e) => {
                    setFactsFile(e.target.files?.[0] ?? null)
                    setFactsImportResult(null)
                  }}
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
                  disabled={!factsFile || busyAction !== null}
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
                      <div className="button-group">
                        <button
                          type="button"
                          className="secondary-button"
                          disabled={busyAction !== null}
                          onClick={() => handleOpenChapter(chap.id)}
                        >
                          Đọc chương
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
            </section>
            <ImportBatchesPanel storyId={selectedStoryId} onRolledBack={() => void loadStoryDetails(selectedStoryId)} />
            <StoryHealthAndPlotPanel
              storyId={selectedStoryId}
              activeChapterId={activeChapter?.id ?? null}
              onOpenChapter={(chapId) => void handleOpenChapter(chapId)}
            />
            <ExportAndVersionsPanel
              storyId={selectedStoryId}
              onRolledBack={() => loadStoryDetails(selectedStoryId)}
            />
            <DropboxBackupPanel />
              </>
            )}
              </>
            )}
          </section>
          {activeTab !== 'timeline' && activeTab !== 'worldbuilding' && activeTab !== 'settings' && (
            activeChapter ? (
              <ChapterSummarySidebar
                storyId={selectedStoryId}
                chapter={activeChapter}
                onOpenFullscreen={() => setIsFullscreenReader(true)}
                onSelectEntity={(entityId) => setSelectedInlineEntityId(entityId)}
                onClose={() => setActiveChapter(null)}
              />
            ) : (
              <div className="workspace-spacer" aria-hidden="true" />
            )
          )}
          </div>
        )}
        {selectedInlineEntityId && activeChapter && (
          <EntitySlideOverDrawer
            storyId={selectedStoryId}
            entityId={selectedInlineEntityId}
            atChapter={activeChapter.number}
            onClose={() => setSelectedInlineEntityId(null)}
          />
        )}
      </main>

      {isFullscreenReader && activeChapter && (
        <FullscreenReader
          storyTitle={
            overview?.title ?? stories.find((s) => s.id === selectedStoryId)?.title ?? 'Truyện đang chọn'
          }
          chapter={activeChapter}
          highlightedParagraphId={highlightedParagraphId}
          theme={theme}
          hasOpenDrawer={Boolean(selectedInlineEntityId)}
          onToggleTheme={handleToggleTheme}
          onNavigateChapter={(cid) => void handleOpenChapter(cid, null, true)}
          onSelectEntity={(entityId) => setSelectedInlineEntityId(entityId)}
          onClose={() => setIsFullscreenReader(false)}
          onMarkClue={(paraId, content) => {
            setMarkingParagraphId(paraId)
            setClueContentInput('')
            setClueQuoteInput(content)
            window.setTimeout(() => {
              document.getElementById(`para-${paraId}`)?.scrollIntoView({ behavior: 'smooth', block: 'center' })
            }, 60)
          }}
        />
      )}
    </div>
  )
}

export default App
