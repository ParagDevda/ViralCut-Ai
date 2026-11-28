export type Project = {
  id: string
  name: string
  source_type: string
  source_url?: string | null
  original_name?: string | null
  category: string
  target_platform: string
  clip_count: number
  min_duration: number
  max_duration: number
  subtitle_language: string
  caption_style: string
  engine: string
  status: string
  stage: string
  progress: number | null
  error?: string | null
  duration_seconds?: number | null
  report_url?: string | null
  clips?: Clip[]
  clips_generated?: number
  created_at: string
}

export type Clip = {
  id: string
  start_seconds: number
  end_seconds: number
  duration: number
  summary: string
  engagement_score: number
  score_breakdown: Record<string, number>
  hook: string
  title_options: string[]
  recommended_title: string
  description: string
  hashtags: string[]
  category: string
  target_platform: string
  approved: boolean | null
  video_url?: string | null
  download_url?: string | null
  caption_url?: string | null
  score_type?: string
}

export type Dashboard = {
  total_projects: number
  videos_processed: number
  clips_generated: number
  recent_projects: Project[]
}

export type Capabilities = {
  ffmpeg_available: boolean
  ffprobe_available: boolean
  local_transcription_available: boolean
  local_transcription_model: string
  reap_api_configured: boolean
  supported_upload_formats: string[]
}

export type Branding = {
  brand_name: string
  caption_font: string
  caption_color: string
  highlight_color: string
  watermark_path: string
  intro_path: string
  outro_path: string
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const data = await response.json()
      detail = typeof data.detail === 'string' ? data.detail : JSON.stringify(data.detail ?? data)
    } catch { /* response may be empty */ }
    throw new Error(detail)
  }
  return response.json() as Promise<T>
}

export const api = {
  dashboard: () => request<Dashboard>('/api/dashboard'),
  projects: () => request<Project[]>('/api/projects'),
  project: (id: string) => request<Project>(`/api/projects/${id}`),
  capabilities: () => request<Capabilities>('/api/capabilities'),
  createProject: (form: FormData) => request<Project>('/api/projects', { method: 'POST', body: form }),
  process: (id: string) => request<Project>(`/api/projects/${id}/process`, { method: 'POST' }),
  regenerate: (id: string, authorize_external_processing: boolean) => request<Project>(`/api/projects/${id}/regenerate`, {
    method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ authorize_external_processing }),
  }),
  review: (id: string, approved: boolean) => request<Clip>(`/api/clips/${id}/review`, {
    method: 'PATCH', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ approved }),
  }),
  branding: () => request<Branding>('/api/settings/branding'),
  saveBranding: (branding: Branding) => request<Branding>('/api/settings/branding', {
    method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(branding),
  }),
}

export function formatTime(seconds: number) {
  const total = Math.max(0, Math.floor(seconds))
  return `${Math.floor(total / 60)}:${String(total % 60).padStart(2, '0')}`
}

export function formatDate(value: string) {
  return new Intl.DateTimeFormat(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' }).format(new Date(value))
}
