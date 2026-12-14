export interface StorySummary {
  id: string
  title: string
  author: string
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

export interface ChapterDetailResponse {
  id: string
  story_id: string
  number: number
  title: string
  status: string
  prev_chapter_id?: string | null
  next_chapter_id?: string | null
  paragraphs: ParagraphItem[]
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
  review_note: string
  reviewed_at: string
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
}

export interface QaAnswerResponse {
  story_id: string
  question: string
  found: boolean
  answer: string
  citations: QaCitation[]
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

function buildApiUrl(path: string): string {
  const safeBase = resolveSafeApiBase(import.meta.env.VITE_API_BASE_URL)
  const normalizedPath = path.startsWith('/') ? path : `/${path}`
  if (!normalizedPath.startsWith('/api/') || normalizedPath.includes('..') || normalizedPath.includes('//')) {
    throw new Error('Đường dẫn máy chủ không hợp lệ.')
  }
  return safeBase ? `${safeBase}${normalizedPath}` : normalizedPath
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
    throw new Error(detail)
  }
  return (await response.json()) as T
}

export async function fetchStories(): Promise<StorySummary[]> {
  const data = await requestJson<{ stories: StorySummary[] }>('/api/stories')
  return data.stories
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

export async function importChapters(
  storyId: string,
  files: File[],
): Promise<ChapterImportResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<ChapterImportResponse>(`/api/stories/${safeStoryId}/chapters/import`, {
    method: 'POST',
    body: buildFilesFormData(files),
  })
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

export async function fetchCharacterDetail(
  storyId: string,
  characterId: string,
): Promise<CharacterDetailResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeCharId = assertSafeIdentifier(characterId, 'nhân vật')
  return requestJson<CharacterDetailResponse>(
    `/api/stories/${safeStoryId}/characters/${safeCharId}`,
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
): Promise<FactImportResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const formData = new FormData()
  formData.append('file', file)
  formData.append('only_first_5_chapters', String(onlyFirst5Chapters))
  return requestJson<FactImportResponse>(`/api/stories/${safeStoryId}/facts/import-file`, {
    method: 'POST',
    body: formData,
  })
}

export async function fetchReviewQueue(storyId: string): Promise<FactItem[]> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const data = await requestJson<{ facts: FactItem[] }>(
    `/api/stories/${safeStoryId}/facts/review-queue`,
  )
  return data.facts
}

export async function reviewFact(
  storyId: string,
  factId: string,
  decision: 'approved' | 'rejected',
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
}

export interface NetworkStepItem {
  start_chapter: number
  relation: string
  quote_text: string
}

export interface NetworkEdgeItem {
  source_name: string
  target_name: string
  latest_relation: string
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

export async function fetchCharacterNetwork(storyId: string): Promise<CharacterNetworkResponse> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  return requestJson<CharacterNetworkResponse>(`/api/stories/${safeStoryId}/network`)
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
  known_facts: string[]
  related_clues: string[]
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
  payload: { map_x?: number; map_y?: number; name?: string; level?: string },
): Promise<LocationItem> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeLocId = assertSafeIdentifier(locationId, 'địa điểm')
  return requestJson<LocationItem>(`/api/stories/${safeStoryId}/locations/${safeLocId}`, {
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

export async function deleteCalendarEvent(storyId: string, eventId: string): Promise<{ deleted: boolean }> {
  const safeStoryId = assertSafeIdentifier(storyId, 'truyện')
  const safeEventId = assertSafeIdentifier(eventId, 'sự kiện')
  return requestJson<{ deleted: boolean }>(`/api/stories/${safeStoryId}/calendar/events/${safeEventId}`, {
    method: 'DELETE',
  })
}
