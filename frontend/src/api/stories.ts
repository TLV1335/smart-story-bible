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

const API_BASE = (import.meta.env.VITE_API_BASE_URL ?? '').replace(/\/$/, '')

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    headers: { 'Content-Type': 'application/json' },
    ...init,
  })
  if (!response.ok) {
    throw new Error('Không thể đọc dữ liệu từ máy chủ trên máy tác giả.')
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
