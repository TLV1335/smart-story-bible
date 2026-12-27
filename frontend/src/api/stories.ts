export function chapterSubtitle(number: number, title: string): string {
  let subtitle = (title ?? '').trim()
  const prefix = /^\s*(?:#{1,6}\s*)?(?:Chương|CHƯƠNG|Hồi|HỒI)\s+(\d+)\s*(?:[:.\-–—]\s*)?(.*)$/
  while (true) {
    const match = subtitle.match(prefix)
    if (!match || Number(match[1]) !== number) return subtitle
    subtitle = (match[2] ?? '').trim()
  }
}

export function formatChapterTitle(number: number, title: string): string {
  const subtitle = chapterSubtitle(number, title)
  return subtitle ? `Chương ${number}: ${subtitle}` : `Chương ${number}`
}

export interface StorySummary {
  id: string
  title: string
  author: string
  chapter_count?: number
}

export interface StoryDeleteResponse {
  deleted: boolean
  story_id: string
  title: string
  deleted_chapter_count: number
}

export interface StoryOverview {
  story_id: string
  title: string
  chapter_count: number
  character_count: number
  pending_clue_count: number
}

export interface ChapterPreviewItem {
  number: number
  title: string
  paragraph_count: number
  sentence_count: number
  char_count: number
}

export interface SuspectChapterItem {
  number: number
  title: string
  reason: string
}

export interface ChapterPreviewResponse {
  story_id: string
  total_chapters: number
  chapters: ChapterPreviewItem[]
  suspects: SuspectChapterItem[]
}

export interface ChapterSummaryItem {
  id: string
  number: number
  title: string
  status: string
  paragraph_count: number
  process_count: number
  error_message: string
  needs_review_count: number
}

export interface ChapterImportResponse {
  story_id: string
  total_chapters: number
  imported_chapters: number
  skipped_chapters: number
  processed_chapters: number
  needs_review_count: number
  suspects: SuspectChapterItem[]
}

export interface ParagraphItem {
  id: string
  position: number
  content: string
  has_clue?: boolean
  has_fact?: boolean
}

export interface ChapterEntityMatchItem {
  entity_id: string
  primary_name: string
  kind: string
  aliases: string[]
  mention_count?: number
  is_present?: boolean
}

export interface EntityProfileFactItem {
  subject_name: string
  predicate: string
  object_name: string
  start_chapter: number
  quote_text: string
}

export interface ChapterEntityProfileResponse {
  story_id: string
  entity_id: string
  primary_name: string
  kind: string
  aliases: string[]
  faction: string
  life_status: string
  current_location: string | null
  at_chapter: number
  latest_quote: string | null
  latest_quote_chapter: number | null
  recent_facts: EntityProfileFactItem[]
}

export interface ChapterDetailResponse {
  id: string
  story_id: string
  number: number
  title: string
  status: string
  prev_chapter_id?: string | null
  next_chapter_id?: string | null
  paragraphs: ParagraphItem[]
  entity_links?: ChapterEntityMatchItem[]
  facts?: FactItem[]
  linked_facts?: FactItem[]
}

export interface SearchHit {
  chapter_id: string
  chapter_number: number
  chapter_title: string
  paragraph_id: string
  paragraph_position: number
  content: string
}

export interface SearchResponse {
  story_id: string
  query: string
  total_matches: number
  results: SearchHit[]
}

export interface CharacterSummary {
  id: string
  primary_name: string
  aliases: string[]
  total_mentions: number
  first_chapter: number | null
  last_chapter: number | null
  identity_summary?: string
  is_suspect?: boolean
  suspect_reason?: string | null
}

export interface CharacterChapterHit {
  chapter_id: string
  number: number
  title: string
  mention_count: number
}

export interface CoMentionItem {
  character_id: string
  primary_name: string
  shared_paragraphs: number
  shared_chapters: number
}

export interface FactItem {
  id: string
  subject: string
  relation: string
  object: string
  start_chapter: number
  end_chapter: number | null
  scene_context: string
  certainty: string
  chapter_id: string
  chapter_number: number
  paragraph_id: string | null
  paragraph_position: number | null
  quote_text: string
  evidence_status: string
  review_status: 'pending' | 'approved' | 'rejected' | string
  fact_tier?: 'core' | 'milestone' | 'detail' | string | null
  // Trường tầng A/B/C/D do backend bổ sung dần; thiếu thì giao diện hiện trung tính, không tự suy.
  tang?: 'A' | 'B' | 'C' | 'D' | string | null
  thao_tac?: string | null
  xac_thuc?: string | null
  do_tin?: string | null
  ly_do?: string | null
  truoc?: string | null
  sau?: string | null
  lien_quan?: string[]
  client_key?: string
  chu_the?: string[]
  short_title?: string
  origin?: 'manual' | 'explicit_fact' | 'legacy_auto' | string | null
  clue_key?: string | null
  importance_level?: 'normal' | 'important' | string
  is_clue?: boolean
  clue_content?: string
  clue_thread_id?: string
  watch_status?: 'none' | 'watching' | 'promoted' | string
  linked_fact_ids?: string[]
  location_name?: string
  is_tier_pinned?: boolean
  evidence_type?: 'narrator' | 'dialogue' | 'action' | 'ai_inferred' | string
  review_note: string
  reviewed_at: string
  world_truth?: string
  character_knowledge_note?: string
  reader_seen_note?: string
  reader_seen_chapter?: number | null
  has_foreshadowing_gap?: boolean
  character_states?: CharacterSecretStateItem[]
}

export interface CharacterSecretStateItem {
  character_name: string
  knowledge_state: 'known' | 'unknown' | 'suspected' | 'false_belief' | 'unknown_unspecified' | string
  since_chapter: number | null
  note: string
  quote_text: string
}

export interface ForeshadowingGapResponse {
  story_id: string
  total_gaps: number
  items: FactItem[]
}

export interface RejectedFactItem {
  index: number
  subject: string
  relation: string
  reason: string
}

export interface FactImportResponse {
  story_id: string
  accepted_count: number
  skipped_count: number
  rejected_count: number
  deferred_count: number
  replaced_count?: number
  removed_compound_entities?: number
  accepted: FactItem[]
  rejected: RejectedFactItem[]
}

export interface KnowledgeItem {
  id: string
  story_id: string
  character_id: string
  knowledge_content: string
  known_from_chapter: number
  chapter_id: string
  paragraph_id: string | null
  paragraph_position: number | null
  quote_text: string
  evidence_status: string
}

export interface QaCitation {
  source_type: string
  summary: string
  chapter_id: string
  chapter_number: number
  paragraph_id: string | null
  paragraph_position: number | null
  quote_text: string
  due_chapter?: number | null
  postpone_reason?: string
  lifecycle_state?: 'pending' | 'overdue' | 'postponed' | 'resolved' | string
}

export interface SourceManifestEntry {
  source_kind: string
  source_id: string
  chapter_number: number
  paragraph_position: number | null
  evidence_type: string
  quote_text: string
}

export interface QaAnswerResponse {
  story_id: string
  question: string
  found: boolean
  answer: string
  citations: QaCitation[]
  conclusion?: string
  evidence_summary?: string[]
  inferences?: string[]
  missing_data?: string[]
  source_manifest?: SourceManifestEntry[]
  retrieval_mode?: string
}

export interface ThreadBriefReportItem {
  scope_kind: string
  scope_id: string
  title: string
  current_state: string
  recent_changes: string[]
  hanging_clues: string[]
  fact_count: number
}

export async function fetchThreadReports(storyId: string): Promise<{ story_id: string; reports: ThreadBriefReportItem[] }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ story_id: string; reports: ThreadBriefReportItem[] }>(
    `/api/stories/${safeStoryId}/thread-reports`,
  )
}

export interface VectorIndexResponse {
  story_id: string
  indexed_count: number
  model_name: string
  offline: boolean
}

export interface SemanticHit {
  chapter_id: string
  chapter_number: number
  chapter_title: string
  paragraph_id: string
  paragraph_position: number
  content: string
  score: number
}

export interface SemanticSearchResponse {
  story_id: string
  query: string
  model_name: string
  results: SemanticHit[]
}

export interface EvidenceRef {
  id: string
  chapter_id: string
  chapter_number: number
  paragraph_id: string | null
  paragraph_position: number | null
  quote_text: string
  due_chapter?: number | null
  postpone_reason?: string
  lifecycle_state?: 'pending' | 'overdue' | 'postponed' | 'resolved' | string
}

export interface ContradictionAlertItem {
  id: string
  story_id: string
  rule_type: string
  title: string
  status: 'open' | 'dismissed' | string
  dismiss_reason: string
  evidence_a: EvidenceRef
  evidence_b: EvidenceRef
}

export interface CharacterBacklinkItem {
  chapter_id: string
  chapter_number: number
  chapter_title: string
  paragraph_id: string
  paragraph_position: number
  excerpt: string
  presence_type: 'present' | 'mentioned_only'
  location_name?: string | null
  is_important?: boolean
}

export interface CharacterDetailResponse {
  id: string
  story_id: string
  primary_name: string
  aliases: string[]
  first_chapter: number | null
  last_chapter: number | null
  total_mentions: number
  chapters: CharacterChapterHit[]
  co_mentions: CoMentionItem[]
  facts: FactItem[]
  knowledge: KnowledgeItem[]
  backlinks?: CharacterBacklinkItem[]
}

export interface ClueResolutionSuggestion {
  chapter_number: number
  chapter_id: string
  paragraph_id?: string | null
  paragraph_position?: number | null
  quote_text: string
  reason: string
}

export interface ClueItem {
  id: string
  story_id: string
  content: string
  planted_chapter: number | null
  resolved_chapter: number | null
  status: 'pending' | 'resolved' | string
  chapter_id: string | null
  paragraph_id: string | null
  paragraph_position: number | null
  quote_text: string
  evidence_status?: string
  due_chapter?: number | null
  postpone_reason?: string
  lifecycle_state?: 'pending' | 'overdue' | 'postponed' | 'resolved' | string
  thread_id?: string
  thread_name?: string
  source_fact_id?: string | null
  is_explicit?: boolean
  // Trường tầng A/B/C/D do backend bổ sung dần; thiếu thì giao diện hiện trung tính, không tự suy.
  tang?: 'A' | 'B' | 'C' | 'D' | string | null
  thao_tac?: string | null
  xac_thuc?: string | null
  do_tin?: string | null
  ly_do?: string | null
  truoc?: string | null
  sau?: string | null
  lien_quan?: string[]
  client_key?: string
  chu_the?: string[]
  short_title?: string
  origin?: 'manual' | 'explicit_fact' | 'legacy_auto' | string | null
  clue_key?: string | null
  resolution_suggestion?: ClueResolutionSuggestion | null
}

export interface ClueBatchActionResponse {
  story_id: string
  updated_count: number
  clues: ClueItem[]
}

export interface ForgottenClueItem extends ClueItem {
  chapters_elapsed: number
  current_chapter: number
}

export interface ForgottenCluesResponse {
  story_id: string
  threshold: number
  current_chapter: number
  forgotten_clues: ForgottenClueItem[]
}

const SAFE_ID_PATTERN = /^[A-Za-z0-9_-]{1,128}$/

function resolveSafeApiBase(rawBase: string | undefined): string {
  const trimmed = (rawBase ?? '').trim().replace(/\/$/, '')
  if (!trimmed) return ''

  let parsed: URL
  try {
    parsed = new URL(trimmed)
  } catch {
    throw new Error('Địa chỉ máy chủ không hợp lệ.')
  }

  const isLocalHttp =
    parsed.protocol === 'http:' &&
    (parsed.hostname === 'localhost' || parsed.hostname === '127.0.0.1')
  if (parsed.protocol !== 'https:' && !isLocalHttp) {
    throw new Error('Địa chỉ máy chủ phải dùng HTTPS hoặc chạy trên máy cá nhân.')
  }

  return `${parsed.origin}${parsed.pathname}`.replace(/\/$/, '')
}

function assertSafeIdentifier(value: string, label: string): string {
  if (!SAFE_ID_PATTERN.test(value)) {
    throw new Error(`Mã ${label} không hợp lệ.`)
  }
  return value
}

export function getApiOrigin(): string {
  const safeBase = resolveSafeApiBase(import.meta.env.VITE_API_BASE_URL)
  if (!safeBase) return window.location.origin
  return new URL(safeBase).origin
}

function buildApiUrl(path: string): string {
  const safeBase = resolveSafeApiBase(import.meta.env.VITE_API_BASE_URL)
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  if (!normalizedPath.startsWith('/api/') || normalizedPath.includes('..') || normalizedPath.includes('//')) {
    throw new Error('Đường dẫn máy chủ không hợp lệ.')
  }
  return safeBase ? `${safeBase}${normalizedPath}` : normalizedPath
}

export class ApiError extends Error {
  readonly status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

export function isUnauthorizedError(err: unknown): boolean {
  return err instanceof ApiError && err.status === 401
}

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const targetUrl = buildApiUrl(path)
  const response = await fetch(targetUrl, { credentials: 'include', ...init })
  if (!response.ok) {
    let detail = 'Không thể kết nối tới máy chủ trên máy tác giả.'
    try {
      const payload = (await response.json()) as { detail?: string }
      if (payload.detail) detail = payload.detail
    } catch {
      // Giữ thông báo mặc định bằng tiếng Việt
    }
    throw new ApiError(detail, response.status)
  }
  return (await response.json()) as T
}

export async function fetchStories(): Promise<StorySummary[]> {
  const data = await requestJson<{ stories: StorySummary[] }>('/api/stories')
  return data.stories
}

export async function createStory(title: string, author = ''): Promise<StorySummary> {
  return requestJson<StorySummary>('/api/stories', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, author }),
  })
}

export async function deleteStory(storyId: string): Promise<StoryDeleteResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryDeleteResponse>(`/api/stories/${safeStoryId}`, {
    method: 'DELETE',
  })
}

export async function fetchStoryOverview(storyId: string): Promise<StoryOverview> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryOverview>(`/api/stories/${safeStoryId}/overview`)
}

export async function seedDemoStories(): Promise<StorySummary[]> {
  const data = await requestJson<{ stories: StorySummary[] }>('/api/stories/demo-seed', {
    method: 'POST',
  })
  return data.stories
}

export async function fetchChapters(storyId: string): Promise<ChapterSummaryItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ chapters: ChapterSummaryItem[] }>(
    `/api/stories/${safeStoryId}/chapters`,
  )
  return data.chapters
}

function buildFilesFormData(files: File[]): FormData {
  const formData = new FormData()
  for (const file of files) {
    formData.append('files', file)
  }
  return formData
}

export async function previewChapters(
  storyId: string,
  files: File[],
): Promise<ChapterPreviewResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ChapterPreviewResponse>(`/api/stories/${safeStoryId}/chapters/preview`, {
    method: 'POST',
    body: buildFilesFormData(files),
  })
}

export interface ChapterQueueStatusResponse {
  story_id: string
  total: number
  done: number
  queued: number
  pending: number
  error: number
}

export async function importChapters(
  storyId: string,
  files: File[],
  onlyFirst5 = false,
): Promise<ChapterImportResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const suffix = onlyFirst5 ? '?only_first_5=true' : ''
  return requestJson<ChapterImportResponse>(`/api/stories/${safeStoryId}/chapters/import${suffix}`, {
    method: 'POST',
    body: buildFilesFormData(files),
  })
}

export async function fetchChapterQueueStatus(storyId: string): Promise<ChapterQueueStatusResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ChapterQueueStatusResponse>(`/api/stories/${safeStoryId}/chapters/queue-status`)
}

export async function resumeChapterQueue(
  storyId: string,
  limit = 50,
): Promise<ChapterImportResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeLimit = Math.max(1, Math.min(300, Math.trunc(Number(limit) || 50)))
  return requestJson<ChapterImportResponse>(
    `/api/stories/${safeStoryId}/chapters/resume-queue?limit=${safeLimit}`,
    { method: 'POST' },
  )
}

export async function retryChapter(
  storyId: string,
  chapterId: string,
): Promise<ChapterSummaryItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeChapterId = assertSafeIdentifier(chapterId, 'chương')
  return requestJson<ChapterSummaryItem>(
    `/api/stories/${safeStoryId}/chapters/${safeChapterId}/retry`,
    {
      method: 'POST',
    },
  )
}

export async function fetchChapterDetail(
  storyId: string,
  chapterId: string,
): Promise<ChapterDetailResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeChapterId = assertSafeIdentifier(chapterId, 'chương')
  return requestJson<ChapterDetailResponse>(
    `/api/stories/${safeStoryId}/chapters/${safeChapterId}`,
  )
}

export async function searchStory(storyId: string, query: string): Promise<SearchResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const encodedQuery = encodeURIComponent(query)
  return requestJson<SearchResponse>(`/api/stories/${safeStoryId}/search?q=${encodedQuery}`)
}

export interface UnregisteredCharacterMention {
  name: string
  mention_count: number
  first_chapter: number
  last_chapter: number
}

export async function fetchUnregisteredCharacters(
  storyId: string,
): Promise<UnregisteredCharacterMention[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ mentions: UnregisteredCharacterMention[] }>(
    `/api/stories/${safeStoryId}/characters/unregistered`,
  )
  return data.mentions ?? []
}

export async function fetchCharacters(storyId: string): Promise<CharacterSummary[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ characters: CharacterSummary[] }>(
    `/api/stories/${safeStoryId}/characters`,
  )
  return data.characters
}

export async function createCharacter(
  storyId: string,
  primaryName: string,
  aliases: string[],
): Promise<CharacterSummary> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CharacterSummary>(`/api/stories/${safeStoryId}/characters`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ primary_name: primaryName, aliases }),
  })
}

export async function updateCharacterAliases(
  storyId: string,
  characterId: string,
  aliases: string[],
): Promise<CharacterSummary> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  return requestJson<CharacterSummary>(
    `/api/stories/${safeStoryId}/characters/${safeCharId}/aliases`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ aliases }),
    },
  )
}

function normalizePositiveChapter(value?: number | null): number | null {
  if (value === null || value === undefined) return null
  const num = Number(value)
  if (!Number.isFinite(num)) return null
  return Math.max(1, Math.trunc(num))
}

export async function fetchCharacterDetail(
  storyId: string,
  characterId: string,
  atChapter?: number | null,
  includeDetail = false,
): Promise<CharacterDetailResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  const safeChapter = normalizePositiveChapter(atChapter)
  const params = new URLSearchParams()
  if (safeChapter !== null) params.set('at_chapter', String(safeChapter))
  if (includeDetail) params.set('include_detail', 'true')
  const qs = params.toString()
  const suffix = qs ? `?${qs}` : ''
  return requestJson<CharacterDetailResponse>(
    `/api/stories/${safeStoryId}/characters/${safeCharId}${suffix}`,
  )
}

export async function fetchClues(storyId: string): Promise<ClueItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ clues: ClueItem[] }>(`/api/stories/${safeStoryId}/clues`)
  return data.clues
}

export async function createClue(
  storyId: string,
  payload: { chapter_id: string; paragraph_id: string; content: string; quote_text: string },
): Promise<ClueItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  assertSafeIdentifier(payload.chapter_id, 'chương')
  assertSafeIdentifier(payload.paragraph_id, 'đoạn')
  return requestJson<ClueItem>(`/api/stories/${safeStoryId}/clues`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function resolveClue(
  storyId: string,
  clueId: string,
  resolvedChapter: number,
): Promise<ClueItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeClueId = assertSafeIdentifier(clueId, 'manh mối')
  return requestJson<ClueItem>(`/api/stories/${safeStoryId}/clues/${safeClueId}/resolve`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ resolved_chapter: resolvedChapter }),
  })
}

export async function fetchForgottenClues(storyId: string): Promise<ForgottenCluesResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ForgottenCluesResponse>(`/api/stories/${safeStoryId}/clues/forgotten`)
}

export async function updateClueThreshold(
  storyId: string,
  threshold: number,
): Promise<ForgottenCluesResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ForgottenCluesResponse>(`/api/stories/${safeStoryId}/clues/threshold`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ threshold }),
  })
}

export async function importFactsFile(
  storyId: string,
  file: File,
  onlyFirst5Chapters: boolean,
  replaceExisting = false,
): Promise<FactImportResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const formData = new FormData()
  formData.append('file', file)
  formData.append('only_first_5_chapters', String(onlyFirst5Chapters))
  formData.append('replace_existing', String(replaceExisting))
  return requestJson<FactImportResponse>(`/api/stories/${safeStoryId}/facts/import-file`, {
    method: 'POST',
    body: formData,
  })
}

export async function fetchReviewQueue(
  storyId: string,
  status?: 'pending' | 'approved' | 'rejected',
): Promise<FactItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const query = status ? `?status=${encodeURIComponent(status)}` : ''
  const data = await requestJson<{ facts: FactItem[] }>(
    `/api/stories/${safeStoryId}/facts/review-queue${query}`,
  )
  return data.facts
}

export async function reviewFact(
  storyId: string,
  factId: string,
  decision: 'approved' | 'rejected' | 'pending',
  note: string,
): Promise<FactItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<FactItem>(`/api/stories/${safeStoryId}/facts/${safeFactId}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision, note }),
  })
}

export async function addCharacterKnowledge(
  storyId: string,
  characterId: string,
  payload: {
    knowledge_content: string
    chapter_id: string
    paragraph_id: string
    quote_text: string
  },
): Promise<KnowledgeItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  assertSafeIdentifier(payload.chapter_id, 'chương')
  assertSafeIdentifier(payload.paragraph_id, 'đoạn')
  return requestJson<KnowledgeItem>(
    `/api/stories/${safeStoryId}/characters/${safeCharId}/knowledge`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
}

export async function fetchQaSuggestions(storyId: string): Promise<string[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ suggestions: string[] }>(
    `/api/stories/${safeStoryId}/qa/suggestions`,
  )
  return data.suggestions
}

export async function askQuestion(storyId: string, question: string): Promise<QaAnswerResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<QaAnswerResponse>(`/api/stories/${safeStoryId}/qa`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ question }),
  })
}

export async function indexStoryVectors(storyId: string): Promise<VectorIndexResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<VectorIndexResponse>(`/api/stories/${safeStoryId}/vectors/index`, {
    method: 'POST',
  })
}

export async function semanticSearchStory(
  storyId: string,
  query: string,
): Promise<SemanticSearchResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const encodedQuery = encodeURIComponent(query)
  return requestJson<SemanticSearchResponse>(
    `/api/stories/${safeStoryId}/semantic-search?q=${encodedQuery}`,
  )
}

export async function fetchContradictions(storyId: string): Promise<ContradictionAlertItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ alerts: ContradictionAlertItem[] }>(
    `/api/stories/${safeStoryId}/contradictions`,
  )
  return data.alerts
}

export async function runContradictionsCheck(storyId: string): Promise<ContradictionAlertItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ alerts: ContradictionAlertItem[] }>(
    `/api/stories/${safeStoryId}/contradictions/check`,
    { method: 'POST' },
  )
  return data.alerts
}

export async function dismissContradiction(
  storyId: string,
  alertId: string,
  reason: string,
): Promise<ContradictionAlertItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeAlertId = assertSafeIdentifier(alertId, 'cảnh báo')
  return requestJson<ContradictionAlertItem>(
    `/api/stories/${safeStoryId}/contradictions/${safeAlertId}/dismiss`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ reason }),
    },
  )
}

export interface NetworkNodeItem {
  character_id: string
  name: string
  neighbors_count: number
  fact_count: number
  is_central: boolean
  is_background?: boolean
  x?: number | null
  y?: number | null
}

export interface NetworkStepItem {
  start_chapter: number
  relation: string
  quote_text: string
  subject_name?: string
  object_name?: string
}

export interface NetworkEdgeItem {
  source_name: string
  target_name: string
  latest_relation: string
  short_label?: string
  is_directed?: boolean
  direction_source?: string | null
  direction_target?: string | null
  change_count: number
  fact_count: number
  is_most_changed: boolean
  steps: NetworkStepItem[]
}

export interface CharacterNetworkResponse {
  story_id: string
  centrality_method: string
  change_method: string
  central_character: string | null
  most_changed_pair: string | null
  nodes: NetworkNodeItem[]
  edges: NetworkEdgeItem[]
}

export async function fetchCharacterNetwork(
  storyId: string,
  atChapter?: number | null,
  includeBackground = false,
): Promise<CharacterNetworkResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeChapter = normalizePositiveChapter(atChapter)
  const params = new URLSearchParams()
  if (safeChapter !== null) params.set('at_chapter', String(safeChapter))
  if (includeBackground) params.set('include_background', 'true')
  const qs = params.toString()
  const suffix = qs ? `?${qs}` : ''
  return requestJson<CharacterNetworkResponse>(`/api/stories/${safeStoryId}/network${suffix}`)
}

export async function saveNetworkPositions(
  storyId: string,
  positions: Array<{ node_name: string; x: number; y: number }>,
): Promise<{ saved: number }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ saved: number }>(`/api/stories/${safeStoryId}/network/positions`, {
    method: 'PUT',
    body: JSON.stringify({ positions }),
  })
}

export async function saveNetworkEdgeOverride(
  storyId: string,
  payload: {
    source_name: string
    target_name: string
    short_label: string
    is_directed: boolean
    direction_source: string | null
    direction_target: string | null
  },
): Promise<{ saved: boolean }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ saved: boolean }>(`/api/stories/${safeStoryId}/network/edge-override`, {
    method: 'PUT',
    body: JSON.stringify(payload),
  })
}

export interface StoryArcItem {
  id: string
  story_id: string
  name: string
  arc_order: number
  start_chapter: number
  end_chapter: number | null
  is_current: boolean
}

export interface LocationItem {
  id: string
  story_id: string
  name: string
  level: string
  parent_id: string | null
  map_x: number
  map_y: number
  color: string
  is_manual?: boolean
}

export interface TimelineCharacterItem {
  character_id: string
  primary_name: string
  aliases: string[]
  faction: string
  life_status: string
  avatar_url: string
  current_location_id: string | null
  current_location_name: string | null
  from_chapter: number | null
  certainty: string | null
  chapter_id: string | null
  chapter_number: number | null
  paragraph_id: string | null
  quote_text: string
  previous_location_id: string | null
  previous_location_name: string | null
  trail_location_ids?: string[]
  known_facts: string[]
  related_clues: string[]
  is_manual?: boolean
}

export interface CharacterLocationEntry {
  id: string
  story_id: string
  character_id: string
  location_id: string
  location_name: string
  from_chapter: number
  to_chapter: number | null
  certainty: string
  review_status: string
  chapter_id: string
  chapter_number: number
  paragraph_id: string | null
  quote_text: string
}

export interface ArcMovementItem {
  character_id: string
  character_name: string
  location_name: string
  chapter_number: number
}

export interface ArcSummary {
  arc_name: string
  start_chapter: number
  end_chapter: number
  entered: ArcMovementItem[]
  left: ArcMovementItem[]
  absent_characters: string[]
}

export interface TimelineResponse {
  story_id: string
  arcs: StoryArcItem[]
  selected_arc_id: string | null
  selected_chapter: number
  min_chapter: number
  max_chapter: number
  factions: string[]
  locations: LocationItem[]
  characters: TimelineCharacterItem[]
  pending_locations: CharacterLocationEntry[]
  arc_summary?: ArcSummary | null
  can_undo?: boolean
  undo_count?: number
  last_undo_label?: string
}

export async function fetchTimeline(
  storyId: string,
  params: { chapter?: number; arcId?: string; faction?: string; status?: string; q?: string } = {},
): Promise<TimelineResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<TimelineResponse>(`/api/stories/${safeStoryId}/timeline/query`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      chapter: params.chapter ?? null,
      arc_id: params.arcId ?? null,
      faction: params.faction ?? '',
      status: params.status ?? '',
      q: params.q ?? '',
    }),
  })
}

export async function createLocation(
  storyId: string,
  payload: { name: string; level: string; parent_id?: string | null; map_x: number; map_y: number; color?: string },
): Promise<LocationItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<LocationItem>(`/api/stories/${safeStoryId}/locations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function updateLocation(
  storyId: string,
  locationId: string,
  payload: {
    map_x?: number
    map_y?: number
    name?: string
    level?: string
    parent_id?: string | null
    color?: string
  },
): Promise<LocationItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeLocId = assertSafeIdentifier(locationId, 'địa điểm')
  return requestJson<LocationItem>(`/api/stories/${safeStoryId}/locations/${safeLocId}`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function deleteLocation(
  storyId: string,
  locationId: string,
  chapter?: number,
): Promise<TimelineResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeLocId = assertSafeIdentifier(locationId, 'địa điểm')
  const suffix = chapter !== undefined ? `?chapter=${encodeURIComponent(String(chapter))}` : ''
  return requestJson<TimelineResponse>(`/api/stories/${safeStoryId}/locations/${safeLocId}${suffix}`, {
    method: 'DELETE',
  })
}

export async function setCharacterPlacement(
  storyId: string,
  payload: { character_id: string; chapter_number: number; location_id: string | null },
): Promise<TimelineResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<TimelineResponse>(`/api/stories/${safeStoryId}/timeline/character-placement`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function undoTimeline(storyId: string, chapter?: number): Promise<TimelineResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const suffix = chapter !== undefined ? `?chapter=${encodeURIComponent(String(chapter))}` : ''
  return requestJson<TimelineResponse>(`/api/stories/${safeStoryId}/timeline/undo${suffix}`, {
    method: 'POST',
  })
}

export async function updateCharacterProfile(
  storyId: string,
  characterId: string,
  payload: { faction?: string; life_status?: string },
): Promise<{ status: string }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  return requestJson<{ status: string }>(`/api/stories/${safeStoryId}/characters/${safeCharId}/profile`, {
    method: 'PATCH',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function createCharacterLocation(
  storyId: string,
  payload: {
    character_id: string
    location_id: string
    from_chapter: number
    to_chapter?: number | null
    certainty: string
    chapter_id: string
    paragraph_id: string
    quote_text: string
  },
): Promise<CharacterLocationEntry> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CharacterLocationEntry>(`/api/stories/${safeStoryId}/character-locations`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function reviewCharacterLocation(
  storyId: string,
  entryId: string,
  decision: 'approved' | 'rejected',
): Promise<void> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeEntryId = assertSafeIdentifier(entryId, 'mốc vị trí')
  await requestJson<{ status: string }>(`/api/stories/${safeStoryId}/character-locations/${safeEntryId}/review`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ decision }),
  })
}

export async function uploadCharacterAvatar(
  storyId: string,
  characterId: string,
  file: File,
): Promise<{ avatar_url: string }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  const form = new FormData()
  form.append('file', file)
  return requestJson<{ avatar_url: string }>(
    `/api/stories/${safeStoryId}/characters/${safeCharId}/avatar`,
    { method: 'POST', body: form },
  )
}

export function resolveAssetUrl(path: string): string {
  if (!path) return ''
  if (path.startsWith('http://') || path.startsWith('https://')) return path
  const safeBase = resolveSafeApiBase(import.meta.env.VITE_API_BASE_URL)
  return `${safeBase}${path}`
}

export interface EmbeddingStatusResponse {
  ready: boolean
  model_name: string
  size_label: string
  license: string
  install_command: string
  message: string
}

export async function fetchEmbeddingStatus(): Promise<EmbeddingStatusResponse> {
  return requestJson<EmbeddingStatusResponse>('/api/vectors/status')
}

export interface AuthStatusResponse {
  auth_enabled: boolean
  authenticated: boolean
  username: string | null
}

export async function fetchAuthStatus(): Promise<AuthStatusResponse> {
  return requestJson<AuthStatusResponse>('/api/auth/status')
}

export async function loginAccount(username: string, password: string): Promise<AuthStatusResponse> {
  return requestJson<AuthStatusResponse>('/api/auth/login', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ username, password }),
  })
}

export async function logoutAccount(): Promise<AuthStatusResponse> {
  return requestJson<AuthStatusResponse>('/api/auth/logout', { method: 'POST' })
}

export interface ChangePasswordResponse {
  changed: boolean
  logged_out: boolean
  message: string
}

export async function changePassword(payload: {
  current_password: string
  new_password: string
  confirm_password: string
}): Promise<ChangePasswordResponse> {
  return requestJson<ChangePasswordResponse>('/api/auth/change-password', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export interface ChapterTreeItem {
  id: string
  number: number
  title: string
  status: string
  pending_clue_count: number
  alert_count: number
}

export interface ChapterTreeGroup {
  arc_id: string | null
  name: string
  start_chapter: number | null
  end_chapter: number | null
  is_current: boolean
  chapters: ChapterTreeItem[]
}

export interface ChapterTreeResponse {
  story_id: string
  total_chapters: number
  groups: ChapterTreeGroup[]
}

export async function fetchChapterTree(storyId: string): Promise<ChapterTreeResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ChapterTreeResponse>(`/api/stories/${safeStoryId}/chapter-tree`)
}

export interface DropboxStatusResponse {
  configured: boolean
  connected: boolean
  account_name: string
  account_email: string
  app_folder: string
  last_backup_at: string | null
  last_backup_file: string | null
  last_backup_status: string
  last_error: string | null
  auto_interval_minutes: number
}

export interface DropboxAuthUrlResponse {
  auth_url: string
  state: string
  redirect_uri: string
}

export interface DropboxRunResponse {
  status: string
  dropbox_path: string
  size_bytes: number
  created_at: string
}

export interface DropboxBackupItem {
  name: string
  path: string
  size_bytes: number
  modified_at: string
}

export interface DropboxRestoreTestResponse {
  restored_dir: string
  db_path: string
  facts_files: string[]
}

export async function fetchDropboxStatus(): Promise<DropboxStatusResponse> {
  return requestJson<DropboxStatusResponse>('/api/backup/dropbox/status')
}

export async function fetchDropboxAuthUrl(): Promise<DropboxAuthUrlResponse> {
  return requestJson<DropboxAuthUrlResponse>('/api/backup/dropbox/auth-url')
}

export async function exchangeDropboxCode(code: string, state: string): Promise<DropboxStatusResponse> {
  return requestJson<DropboxStatusResponse>('/api/backup/dropbox/exchange', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ code, state }),
  })
}

export async function disconnectDropbox(): Promise<DropboxStatusResponse> {
  return requestJson<DropboxStatusResponse>('/api/backup/dropbox/disconnect', {
    method: 'POST',
  })
}

export async function runDropboxBackup(): Promise<DropboxRunResponse> {
  return requestJson<DropboxRunResponse>('/api/backup/dropbox/run', {
    method: 'POST',
  })
}

export async function listDropboxBackups(): Promise<DropboxBackupItem[]> {
  return requestJson<DropboxBackupItem[]>('/api/backup/dropbox/list')
}

export async function restoreDropboxTest(dropboxPath: string): Promise<DropboxRestoreTestResponse> {
  return requestJson<DropboxRestoreTestResponse>('/api/backup/dropbox/restore-test', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ dropbox_path: dropboxPath }),
  })
}

export interface BackupRestoreFileResponse {
  restored_dir: string
  db_path: string
  filename: string
  size_bytes: number
  story_count: number
  chapter_count: number
  facts_files: string[]
}

export async function restoreBackupFile(file: File): Promise<BackupRestoreFileResponse> {
  const form = new FormData()
  form.append('file', file)
  return requestJson<BackupRestoreFileResponse>('/api/backup/restore-file', {
    method: 'POST',
    body: form,
  })
}

export async function updateDropboxSchedule(intervalMinutes: number): Promise<DropboxStatusResponse> {
  return requestJson<DropboxStatusResponse>('/api/backup/dropbox/schedule', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ interval_minutes: intervalMinutes }),
  })
}

export interface SystemSettingsResponse {
  storage_dir: string
  db_path: string
  server_port: number
  tunnel_url: string
  local_backup_interval_minutes: number
  default_clue_threshold: number
  autostart_enabled: boolean
  autostart_status: string
  auth_enabled: boolean
  auth_username: string
  password_configured: boolean
  auth_secret_configured: boolean
  session_ttl_hours: number
  dropbox_configured: boolean
  dropbox_connected: boolean
  omniroute_enabled?: boolean
  omniroute_configured?: boolean
}

export interface SystemSettingsUpdatePayload {
  server_port?: number
  tunnel_url?: string
  local_backup_interval_minutes?: number
  default_clue_threshold?: number
  autostart_enabled?: boolean
  omniroute_enabled?: boolean
}

export interface StorageMoveResponse {
  old_db_path: string
  new_db_path: string
  storage_dir: string
  backup_dir: string
}

export async function fetchSystemSettings(): Promise<SystemSettingsResponse> {
  return requestJson<SystemSettingsResponse>('/api/settings')
}

export async function saveSystemSettings(payload: SystemSettingsUpdatePayload): Promise<SystemSettingsResponse> {
  return requestJson<SystemSettingsResponse>('/api/settings', {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function fetchForeshadowingGaps(storyId: string): Promise<ForeshadowingGapResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ForeshadowingGapResponse>(`/api/stories/${safeStoryId}/foreshadowing-gaps`)
}

export async function updateFactKnowledgeLayers(
  storyId: string,
  factId: string,
  payload: {
    world_truth: string
    character_knowledge_note: string
    reader_seen_note: string
    reader_seen_chapter: number | null
  },
): Promise<FactItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<FactItem>(`/api/stories/${safeStoryId}/facts/${safeFactId}/layers`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function upsertSecretCharacterKnowledge(
  storyId: string,
  factId: string,
  payload: {
    character_name: string
    knowledge_state: string
    since_chapter: number | null
    note: string
    quote_text: string
  },
): Promise<CharacterSecretStateItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<CharacterSecretStateItem>(
    `/api/stories/${safeStoryId}/facts/${safeFactId}/character-knowledge`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
}

export async function updateFactInline(
  storyId: string,
  factId: string,
  payload: {
    subject: string
    relation: string
    object: string
    certainty: string
    tang?: string
    clue_content?: string
  },
): Promise<FactItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<FactItem>(`/api/stories/${safeStoryId}/facts/${safeFactId}`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function moveStoragePath(newDir: string, confirmMove: boolean): Promise<StorageMoveResponse> {
  return requestJson<StorageMoveResponse>('/api/settings/storage-path', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ new_dir: newDir, confirm_move: confirmMove }),
  })
}

export async function fetchEntityProfileAtChapter(
  storyId: string,
  entityId: string,
  atChapter: number,
): Promise<ChapterEntityProfileResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeEntityId = encodeURIComponent(entityId)
  return requestJson<ChapterEntityProfileResponse>(
    `/api/stories/${safeStoryId}/entities/${safeEntityId}/profile?at_chapter=${encodeURIComponent(String(atChapter))}`,
  )
}

export interface ImportBatchItem {
  id: string
  story_id: string
  batch_kind: string
  actor: string
  source_chapter_range: string
  item_count: number
  status: string
  created_at: string
  rolled_back_at: string
}

export interface ImportBatchListResponse {
  story_id: string
  batches: ImportBatchItem[]
}

export interface ImportBatchRollbackResponse {
  batch_id: string
  status: string
  reverted_count: number
}

export async function fetchImportBatches(storyId: string): Promise<ImportBatchListResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ImportBatchListResponse>(`/api/stories/${safeStoryId}/import-batches`)
}

export async function rollbackImportBatch(
  storyId: string,
  batchId: string,
): Promise<ImportBatchRollbackResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeBatchId = assertSafeIdentifier(batchId, 'lô nhập')
  return requestJson<ImportBatchRollbackResponse>(
    `/api/stories/${safeStoryId}/import-batches/${safeBatchId}/rollback`,
    { method: 'POST' },
  )
}

export async function mergeCharacterAlias(
  storyId: string,
  aliasName: string,
  targetCharacterId: string,
): Promise<{ target_character_id: string; target_name: string; merged_alias: string }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ target_character_id: string; target_name: string; merged_alias: string }>(
    `/api/stories/${safeStoryId}/characters/merge-alias`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ alias_name: aliasName, target_character_id: targetCharacterId }),
    },
  )
}

export interface CharacterCandidateItem {
  id: string
  story_id: string
  candidate_name: string
  chapter_number: number
  paragraph_id?: string | null
  quote_text: string
  status: string
}

export interface StoryTimelineEventItem {
  id: string
  chapter_number: number
  story_day: number
  time_label: string
  character_name: string
  location_name: string
  is_flashback: boolean
  computed_age?: number | null
  quote_text: string
}

export interface StoryTimelineCheckResponse {
  story_id: string
  main_events: StoryTimelineEventItem[]
  flashback_events: StoryTimelineEventItem[]
  time_alerts: string[]
}

export interface RuleBenchmarkResponse {
  story_id: string
  expected_contradictions: number
  detected_open: number
  detected_dismissed: number
  recall_rate: number
}

export interface RippleImpactResponse {
  fact_id: string
  affected_chapters: number[]
  affected_clues: string[]
  affected_characters: string[]
  affected_fact_ids: string[]
}

export async function fetchCharacterCandidates(storyId: string): Promise<CharacterCandidateItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CharacterCandidateItem[]>(`/api/stories/${safeStoryId}/character-candidates`)
}

export async function scanCharacterCandidates(storyId: string): Promise<CharacterCandidateItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CharacterCandidateItem[]>(`/api/stories/${safeStoryId}/character-candidates/scan`, {
    method: 'POST',
  })
}

export async function resolveCharacterCandidate(
  storyId: string,
  candidateId: string,
  decision: 'confirm' | 'merge' | 'ignore',
  targetCharacterId?: string,
): Promise<CharacterCandidateItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCandId = assertSafeIdentifier(candidateId, 'ứng viên')
  return requestJson<CharacterCandidateItem>(
    `/api/stories/${safeStoryId}/character-candidates/${safeCandId}/resolve`,
    {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ decision, target_character_id: targetCharacterId ?? null }),
    },
  )
}

export interface ThreadEntryItem {
  id: string
  thread_id: string
  chapter_number: number
  summary: string
  fact_id?: string | null
}

export interface StoryThreadItem {
  id: string
  name: string
  color: string
  is_cold: boolean
  cold_gap: number
  entries: ThreadEntryItem[]
}

export interface PlotGridResponse {
  story_id: string
  chapters: ChapterSummaryItem[]
  threads: StoryThreadItem[]
}

export interface QuickNoteItem {
  id: string
  story_id: string
  chapter_id?: string | null
  paragraph_id?: string | null
  chapter_number?: number | null
  content: string
  created_at: string
}

export interface ChapterSummaryCardResponse {
  chapter_id: string
  chapter_number: number
  title: string
  summary_lines: string[]
}

export interface StoryHealthDashboardResponse {
  story_id: string
  latest_chapter: number
  overdue_clues: ClueItem[]
  absent_main_characters: Array<{
    character_id: string
    primary_name: string
    last_chapter: number | null
    gap_chapters: number
  }>
  cold_threads: Array<{
    thread_id: string
    name: string
    last_chapter: number | null
    gap_chapters: number
  }>
  pending_review_count: number
  open_contradictions_count: number
}

export async function updateClueDueChapter(
  storyId: string,
  clueId: string,
  dueChapter: number | null,
  postponeReason: string,
): Promise<ClueItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeClueId = assertSafeIdentifier(clueId, 'manh mối')
  return requestJson<ClueItem>(`/api/stories/${safeStoryId}/clues/${safeClueId}/due`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ due_chapter: dueChapter, postpone_reason: postponeReason }),
  })
}

export async function fetchPlotGrid(storyId: string): Promise<PlotGridResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<PlotGridResponse>(`/api/stories/${safeStoryId}/plot-grid`)
}

export async function createStoryThread(storyId: string, name: string, color: string): Promise<StoryThreadItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryThreadItem>(`/api/stories/${safeStoryId}/threads`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, color }),
  })
}

export async function addThreadEntry(
  storyId: string,
  threadId: string,
  chapterNumber: number,
  summary: string,
): Promise<ThreadEntryItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeThreadId = assertSafeIdentifier(threadId, 'tuyến truyện')
  return requestJson<ThreadEntryItem>(`/api/stories/${safeStoryId}/threads/${safeThreadId}/entries`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ chapter_number: chapterNumber, summary }),
  })
}

export async function fetchChapterSummaryCard(
  storyId: string,
  chapterId: string,
): Promise<ChapterSummaryCardResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeChapId = assertSafeIdentifier(chapterId, 'chương')
  return requestJson<ChapterSummaryCardResponse>(
    `/api/stories/${safeStoryId}/chapters/${safeChapId}/summary-card`,
  )
}

export async function fetchQuickNotes(storyId: string): Promise<QuickNoteItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<QuickNoteItem[]>(`/api/stories/${safeStoryId}/quick-notes`)
}

export async function createQuickNote(
  storyId: string,
  content: string,
  chapterId?: string | null,
): Promise<QuickNoteItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<QuickNoteItem>(`/api/stories/${safeStoryId}/quick-notes`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ content, chapter_id: chapterId ?? null }),
  })
}

export async function deleteQuickNote(storyId: string, noteId: string): Promise<void> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeNoteId = assertSafeIdentifier(noteId, 'ghi chú')
  await requestJson<{ deleted: boolean }>(`/api/stories/${safeStoryId}/quick-notes/${safeNoteId}`, {
    method: 'DELETE',
  })
}

export interface SeriesBookSummary {
  id: string
  title: string
  author: string
  book_order: number
}

export interface SeriesItem {
  id: string
  title: string
  description: string
  books: SeriesBookSummary[]
}

export interface SeriesEntityStateItem {
  id: string
  series_entity_id: string
  story_id: string
  story_title: string
  book_order: number
  status_label: string
  notes: string
}

export interface SeriesEntityItem {
  id: string
  series_id: string
  canonical_name: string
  entity_type: string
  shared_summary: string
  states: SeriesEntityStateItem[]
}

export interface SeriesHandbookResponse {
  series: { id: string; title: string; description: string }
  books: SeriesBookSummary[]
  scoped_story_id: string
  entities: SeriesEntityItem[]
}

export interface GenreTemplateItem {
  key: string
  label: string
  field_count: number
}

export interface CustomFieldDefinition {
  id: string
  story_id: string
  target_type: string
  field_key: string
  field_label: string
  field_type: string
  options: string[]
  template_name: string
}

export interface CustomFieldValue {
  id: string
  definition_id: string
  target_type: string
  target_id: string
  value_text: string
}

export interface CustomFieldsResponse {
  definitions: CustomFieldDefinition[]
  values: CustomFieldValue[]
}

export interface FamilyFactionNode {
  id: string
  name: string
  kind: string
  faction: string
  life_status: string
}

export interface FamilyFactionEdge {
  id: string
  source_id: string
  target_id: string
  category: string
  label: string
  evidence_quote: string
  origin: string
}

export interface FamilyFactionGraphResponse {
  nodes: FamilyFactionNode[]
  edges: FamilyFactionEdge[]
  factions: Array<{ name: string; member_ids: string[] }>
}

export interface CalendarEventItem {
  id: string
  story_id: string
  title: string
  event_type: string
  month_index: number
  day_of_month: number
  year_number: number
  character_id: string
  notes: string
  recurring: number
}

export interface WorldCalendarResponse {
  story_id: string
  era_name: string
  months: string[]
  days_per_month: number
  seasons: string[]
  moon_cycle_days: number
  moon_phase_names: string[]
  selected_date: {
    year_number: number
    month_index: number
    day_of_month: number
    season: string
    moon: { day_in_cycle: number; cycle_days: number; phase_name: string }
  }
  events: CalendarEventItem[]
}

export async function fetchSeriesList(): Promise<{ items: SeriesItem[] }> {
  return requestJson<{ items: SeriesItem[] }>('/api/series')
}

export async function createSeries(title: string, description: string): Promise<SeriesItem> {
  return requestJson<SeriesItem>('/api/series', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ title, description }),
  })
}

export async function attachBookToSeries(
  seriesId: string,
  storyId: string,
  bookOrder: number,
): Promise<{ series_id: string; story_id: string; book_order: number }> {
  const safeSeriesId = assertSafeIdentifier(seriesId, 'bộ truyện')
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson(`/api/series/${safeSeriesId}/books/${safeStoryId}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ book_order: Math.max(1, Math.trunc(bookOrder)) }),
  })
}

export async function fetchSeriesHandbook(
  seriesId: string,
  storyId?: string,
): Promise<SeriesHandbookResponse> {
  const safeSeriesId = assertSafeIdentifier(seriesId, 'bộ truyện')
  const query = storyId ? `?story_id=${encodeURIComponent(storyId)}` : ''
  return requestJson<SeriesHandbookResponse>(`/api/series/${safeSeriesId}/handbook${query}`)
}

export async function createSeriesEntity(
  seriesId: string,
  canonicalName: string,
  entityType: string,
  sharedSummary: string,
): Promise<SeriesEntityItem> {
  const safeSeriesId = assertSafeIdentifier(seriesId, 'bộ truyện')
  return requestJson<SeriesEntityItem>(`/api/series/${safeSeriesId}/entities`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ canonical_name: canonicalName, entity_type: entityType, shared_summary: sharedSummary }),
  })
}

export async function upsertSeriesEntityState(
  seriesId: string,
  entityId: string,
  storyId: string,
  statusLabel: string,
  notes: string,
): Promise<SeriesEntityStateItem> {
  const safeSeriesId = assertSafeIdentifier(seriesId, 'bộ truyện')
  const safeEntityId = assertSafeIdentifier(entityId, 'thực thể')
  return requestJson<SeriesEntityStateItem>(`/api/series/${safeSeriesId}/entities/${safeEntityId}/state`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ story_id: storyId, status_label: statusLabel, notes }),
  })
}

export async function fetchGenreTemplates(storyId: string): Promise<{ items: GenreTemplateItem[] }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ items: GenreTemplateItem[] }>(`/api/stories/${safeStoryId}/custom-fields/templates`)
}

export async function applyGenreTemplate(storyId: string, templateKey: string): Promise<{ count: number }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ count: number }>(`/api/stories/${safeStoryId}/custom-fields/apply-template`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ template_key: templateKey }),
  })
}

export async function fetchCustomFields(storyId: string): Promise<CustomFieldsResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CustomFieldsResponse>(`/api/stories/${safeStoryId}/custom-fields`)
}

export async function createCustomField(
  storyId: string,
  targetType: string,
  fieldLabel: string,
  fieldType: string,
): Promise<CustomFieldDefinition> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CustomFieldDefinition>(`/api/stories/${safeStoryId}/custom-fields`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ target_type: targetType, field_label: fieldLabel, field_type: fieldType }),
  })
}

export async function deleteCustomField(storyId: string, fieldId: string): Promise<{ deleted: boolean }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFieldId = assertSafeIdentifier(fieldId, 'trường')
  return requestJson<{ deleted: boolean }>(`/api/stories/${safeStoryId}/custom-fields/${safeFieldId}`, {
    method: 'DELETE',
  })
}

export async function fetchStoryHealthDashboard(storyId: string): Promise<StoryHealthDashboardResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryHealthDashboardResponse>(`/api/stories/${safeStoryId}/health-dashboard`)
}

export async function fetchStoryTimelineEvents(storyId: string): Promise<StoryTimelineCheckResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryTimelineCheckResponse>(`/api/stories/${safeStoryId}/timeline-events`)
}

export async function addStoryTimelineEvent(
  storyId: string,
  payload: {
    chapter_number: number
    story_day: number
    time_label: string
    character_name: string
    location_name: string
    is_flashback: boolean
    birth_day: number | null
    quote_text: string
  },
): Promise<StoryTimelineEventItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StoryTimelineEventItem>(`/api/stories/${safeStoryId}/timeline-events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function setCustomFieldValue(
  storyId: string,
  definitionId: string,
  targetType: string,
  targetId: string,
  valueText: string,
): Promise<CustomFieldValue> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CustomFieldValue>(`/api/stories/${safeStoryId}/custom-fields/values`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      definition_id: definitionId,
      target_type: targetType,
      target_id: targetId,
      value_text: valueText,
    }),
  })
}

export interface AgentTokenItem {
  id: string
  story_id: string
  agent_name: string
  token_prefix: string
  can_read: number
  can_write: number
  allowed_ops?: string[]
  revoked: number
  created_at: string
  last_used_at: string
  raw_token?: string
}

export interface AgentAuditLogItem {
  id: string
  story_id: string
  agent_name: string
  token_id: string
  action: string
  resource_type: string
  resource_id: string
  status: string
  summary: string
  created_at: string
}

export interface WritingLogItem {
  id: string
  story_id: string
  log_date: string
  words_written: number
  note: string
}

export interface WritingGoalsResponse {
  story_id: string
  daily_word_target: number
  arc_word_target: number
  today_words: number
  daily_progress_pct: number
  current_streak: number
  total_story_words: number
  arc_progress_pct: number
  recent_logs: WritingLogItem[]
}

export async function fetchAgentTokens(storyId: string): Promise<{ items: AgentTokenItem[] }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ items: AgentTokenItem[] }>(`/api/stories/${safeStoryId}/agent-tokens`)
}

export async function createAgentToken(
  storyId: string,
  agentName: string,
  canRead: boolean,
  canWrite: boolean,
  allowedOps: string[] = [],
): Promise<AgentTokenItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<AgentTokenItem>(`/api/stories/${safeStoryId}/agent-tokens`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      agent_name: agentName,
      can_read: canRead,
      can_write: canWrite,
      allowed_ops: allowedOps,
    }),
  })
}

export async function revokeAgentToken(storyId: string, tokenId: string): Promise<{ revoked: boolean }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeTokenId = assertSafeIdentifier(tokenId, 'mã')
  return requestJson<{ revoked: boolean }>(`/api/stories/${safeStoryId}/agent-tokens/${safeTokenId}/revoke`, {
    method: 'POST',
  })
}

export async function fetchAgentLogs(storyId: string): Promise<{ items: AgentAuditLogItem[] }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<{ items: AgentAuditLogItem[] }>(`/api/stories/${safeStoryId}/agent-logs`)
}

export async function fetchWritingGoals(storyId: string): Promise<WritingGoalsResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<WritingGoalsResponse>(`/api/stories/${safeStoryId}/writing-goals`)
}

export async function updateWritingGoals(
  storyId: string,
  dailyWordTarget: number,
  arcWordTarget: number,
): Promise<WritingGoalsResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<WritingGoalsResponse>(`/api/stories/${safeStoryId}/writing-goals`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      daily_word_target: Math.max(100, Math.trunc(dailyWordTarget)),
      arc_word_target: Math.max(500, Math.trunc(arcWordTarget)),
    }),
  })
}

export async function fetchFamilyFactionGraph(
  storyId: string,
  category?: string,
): Promise<FamilyFactionGraphResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const query = category ? `?category=${encodeURIComponent(category)}` : ''
  return requestJson<FamilyFactionGraphResponse>(`/api/stories/${safeStoryId}/family-faction-graph${query}`)
}

export async function createRelationshipEdge(
  storyId: string,
  sourceId: string,
  targetId: string,
  relationCategory: string,
  relationLabel: string,
  evidenceQuote: string,
): Promise<FamilyFactionEdge> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<FamilyFactionEdge>(`/api/stories/${safeStoryId}/relationships`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      source_id: sourceId,
      target_id: targetId,
      relation_category: relationCategory,
      relation_label: relationLabel,
      evidence_quote: evidenceQuote,
    }),
  })
}

export async function fetchWorldCalendar(
  storyId: string,
  yearNumber = 1,
  monthIndex = 1,
  dayOfMonth = 1,
): Promise<WorldCalendarResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const y = Math.max(1, Math.trunc(yearNumber))
  const m = Math.max(1, Math.trunc(monthIndex))
  const d = Math.max(1, Math.trunc(dayOfMonth))
  return requestJson<WorldCalendarResponse>(
    `/api/stories/${safeStoryId}/calendar?year_number=${y}&month_index=${m}&day_of_month=${d}`,
  )
}

export async function updateWorldCalendar(
  storyId: string,
  payload: {
    era_name: string
    months: string[]
    days_per_month: number
    seasons: string[]
    moon_cycle_days: number
    moon_phase_names: string[]
  },
): Promise<WorldCalendarResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<WorldCalendarResponse>(`/api/stories/${safeStoryId}/calendar`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function createCalendarEvent(
  storyId: string,
  payload: {
    title: string
    event_type: string
    month_index: number
    day_of_month: number
    year_number: number
    notes: string
    recurring: boolean
  },
): Promise<CalendarEventItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CalendarEventItem>(`/api/stories/${safeStoryId}/calendar/events`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}

export async function seedFlawedBenchmark(): Promise<RuleBenchmarkResponse> {
  return requestJson<RuleBenchmarkResponse>('/api/stories/seed-flawed-benchmark', {
    method: 'POST',
  })
}

export async function fetchFactRippleImpact(storyId: string, factId: string): Promise<RippleImpactResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<RippleImpactResponse>(`/api/stories/${safeStoryId}/facts/${safeFactId}/ripple-impact`)
}

export interface StorySnapshotItem {
  id: string
  story_id: string
  label: string
  created_at: string
}

export interface StorySnapshotDiffResponse {
  snapshot_id: string
  chapters_added: number[]
  chapters_removed: number[]
  chapters_changed: number[]
  facts_diff_count: number
  clues_diff_count: number
}

export interface StorySnapshotRollbackResponse {
  snapshot_id: string
  restored_chapters: number
  restored_facts: number
  restored_clues: number
}

export function getStoryExportUrl(storyId: string, format: 'md' | 'docx'): string {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFormat = format === 'docx' ? 'docx' : 'md'
  return buildApiUrl(`/api/stories/${safeStoryId}/export?format=${safeFormat}`)
}

export async function fetchStorySnapshots(storyId: string): Promise<StorySnapshotItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StorySnapshotItem[]>(`/api/stories/${safeStoryId}/snapshots`)
}

export async function createStorySnapshot(storyId: string, label: string): Promise<StorySnapshotItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<StorySnapshotItem>(`/api/stories/${safeStoryId}/snapshots`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ label }),
  })
}

export async function diffStorySnapshot(
  storyId: string,
  snapshotId: string,
): Promise<StorySnapshotDiffResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeSnapId = assertSafeIdentifier(snapshotId, 'phiên bản')
  return requestJson<StorySnapshotDiffResponse>(`/api/stories/${safeStoryId}/snapshots/${safeSnapId}/diff`)
}

export async function rollbackStorySnapshot(
  storyId: string,
  snapshotId: string,
): Promise<StorySnapshotRollbackResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeSnapId = assertSafeIdentifier(snapshotId, 'phiên bản')
  return requestJson<StorySnapshotRollbackResponse>(
    `/api/stories/${safeStoryId}/snapshots/${safeSnapId}/rollback`,
    { method: 'POST' },
  )
}

export async function deleteCalendarEvent(storyId: string, eventId: string): Promise<{ deleted: boolean }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeEventId = assertSafeIdentifier(eventId, 'sự kiện')
  return requestJson<{ deleted: boolean }>(`/api/stories/${safeStoryId}/calendar/events/${safeEventId}`, {
    method: 'DELETE',
  })
}

export async function logWritingSession(
  storyId: string,
  wordsWritten: number,
  note: string,
): Promise<WritingGoalsResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<WritingGoalsResponse>(`/api/stories/${safeStoryId}/writing-goals/logs`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      words_written: Math.max(0, Math.trunc(wordsWritten)),
      note,
    }),
  })
}

export async function updateFactTier(
  storyId: string,
  factId: string,
  factTier: 'core' | 'milestone' | 'detail',
  pin = true,
): Promise<FactItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<FactItem>(`/api/stories/${safeStoryId}/facts/${safeFactId}/tier`, {
    method: 'PUT',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ fact_tier: factTier, pin }),
  })
}

export async function updateFactClassification(
  storyId: string,
  factId: string,
  payload: {
    fact_tier?: string | null
    importance_level?: string | null
    is_clue?: boolean | null
    clue_content?: string | null
    clue_thread_id?: string | null
    watch_status?: string | null
    linked_fact_ids?: string[] | null
    link_reason?: string
    location_name?: string | null
    pin?: boolean
  },
): Promise<FactItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeFactId = assertSafeIdentifier(factId, 'dữ kiện')
  return requestJson<FactItem>(
    `/api/stories/${safeStoryId}/facts/${safeFactId}/classification`,
    {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    },
  )
}

export async function batchUpdateClues(
  storyId: string,
  payload: {
    clue_ids: string[]
    action: 'resolve' | 'postpone' | 'reopen' | 'set_due'
    resolved_chapter?: number | null
    due_chapter?: number | null
    postpone_reason?: string
    use_suggested?: boolean
  },
): Promise<ClueBatchActionResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ClueBatchActionResponse>(`/api/stories/${safeStoryId}/clues/batch`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(payload),
  })
}
