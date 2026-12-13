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

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, init)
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
  return requestJson<StoryOverview>(`/api/stories/${encodeURIComponent(storyId)}/overview`)
}

export async function seedDemoStories(): Promise<StorySummary[]> {
  const data = await requestJson<{ stories: StorySummary[] }>('/api/stories/demo-seed', {
    method: 'POST',
  })
  return data.stories
}

export async function fetchChapters(storyId: string): Promise<ChapterSummaryItem[]> {
  const data = await requestJson<{ chapters: ChapterSummaryItem[] }>(
    `/api/stories/${encodeURIComponent(storyId)}/chapters`,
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
  return requestJson<ChapterPreviewResponse>(
    `/api/stories/${encodeURIComponent(storyId)}/chapters/preview`,
    {
      method: 'POST',
      body: buildFilesFormData(files),
    },
  )
}

export async function importChapters(
  storyId: string,
  files: File[],
): Promise<ChapterImportResponse> {
  return requestJson<ChapterImportResponse>(
    `/api/stories/${encodeURIComponent(storyId)}/chapters/import`,
    {
      method: 'POST',
      body: buildFilesFormData(files),
    },
  )
}

export async function retryChapter(
  storyId: string,
  chapterId: string,
): Promise<ChapterSummaryItem> {
  return requestJson<ChapterSummaryItem>(
    `/api/stories/${encodeURIComponent(storyId)}/chapters/${encodeURIComponent(chapterId)}/retry`,
    {
      method: 'POST',
    },
  )
}
