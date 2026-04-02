const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

async function fetchAPI<T>(path: string, options?: RequestInit): Promise<T> {
  const res = await fetch(`${API_URL}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...options?.headers,
    },
  });
  if (!res.ok) {
    throw new Error(`API error: ${res.status} ${res.statusText}`);
  }
  return res.json();
}

// Pipeline
export const triggerPipeline = () =>
  fetchAPI("/api/pipeline/trigger/sync", { method: "POST" });

export const getPipelineRuns = () =>
  fetchAPI<PipelineRun[]>("/api/pipeline/runs");

export const getPipelineRun = (id: string) =>
  fetchAPI<PipelineRun>(`/api/pipeline/runs/${id}`);

// Articles
export const getArticles = (params?: Record<string, string>) => {
  const query = params ? "?" + new URLSearchParams(params).toString() : "";
  return fetchAPI<Article[]>(`/api/articles${query}`);
};

export const getArticle = (id: string) =>
  fetchAPI<{ article: Article; processing: ArticleProcessing | null }>(
    `/api/articles/${id}`
  );

// Content
export const getContent = (params?: Record<string, string>) => {
  const query = params ? "?" + new URLSearchParams(params).toString() : "";
  return fetchAPI<ContentPiece[]>(`/api/content${query}`);
};

export const getContentPiece = (id: string) =>
  fetchAPI<{ piece: ContentPiece; versions: ContentVersion[] }>(
    `/api/content/${id}`
  );

export const updateContent = (id: string, data: Partial<ContentPiece>) =>
  fetchAPI(`/api/content/${id}`, {
    method: "PATCH",
    body: JSON.stringify(data),
  });

export const approveContent = (id: string) =>
  fetchAPI(`/api/content/${id}/approve`, { method: "POST" });

export const rejectContent = (id: string) =>
  fetchAPI(`/api/content/${id}/reject`, { method: "POST" });

// Engagement
export const getEngagement = (params?: Record<string, string>) => {
  const query = params ? "?" + new URLSearchParams(params).toString() : "";
  return fetchAPI<EngagementItem[]>(`/api/engagement${query}`);
};

// Publishing
export const publishContent = (
  id: string,
  options?: { platform?: string; video_id?: string }
) =>
  fetchAPI<{ success: boolean; stats: Record<string, number>; errors: string[] }>(
    `/api/publish/${id}`,
    { method: "POST", body: JSON.stringify(options || {}) }
  );

export const batchPublish = () =>
  fetchAPI<{ success: boolean; stats: Record<string, number>; errors: string[] }>(
    "/api/publish/batch",
    { method: "POST" }
  );

export const getPublishStatus = () =>
  fetchAPI<Publication[]>("/api/publish/status");

// Stats
export const getTodayStats = () => fetchAPI<TodayStats>("/api/stats/today");

// Types
export interface PipelineRun {
  id: string;
  status: string;
  started_at: string | null;
  completed_at: string | null;
  stats: Record<string, number>;
  error_log: Array<{ error: string }>;
  triggered_by: string;
  created_at: string;
}

export interface Article {
  id: string;
  title: string;
  content: string;
  source: string;
  url: string;
  section: string | null;
  scraped_at: string;
  created_at: string;
}

export interface ArticleProcessing {
  id: string;
  article_id: string;
  relevance_score: number | null;
  is_relevant: boolean;
  processing_status: string;
  ai_summary: string | null;
  extracted_topics: string[];
}

export interface ContentPiece {
  id: string;
  platform: string;
  content_format: string;
  status: string;
  title: string | null;
  content_body: Record<string, unknown>;
  gs_paper: string | null;
  syllabus_tags: string[];
  source_article_ids: string[];
  created_at: string;
}

export interface ContentVersion {
  id: string;
  content_piece_id: string;
  version_number: number;
  edited_by: string;
  editor_note: string | null;
  title: string;
  content_body: Record<string, unknown>;
  created_at: string;
}

export interface EngagementItem {
  id: string;
  content_piece_id: string | null;
  item_type: string;
  target_platforms: string[];
  question_text: string;
  options: unknown;
  answer_explanation: string | null;
  difficulty: string;
  syllabus_tags: string[];
  gs_paper: string | null;
  status: string;
  created_at: string;
}

export interface TodayStats {
  date: string;
  pipeline_runs: number;
  latest_run: PipelineRun | null;
  articles_processed: number;
  articles_relevant: number;
  content_pieces: number;
  content_by_platform: Record<string, number>;
  content_by_status: Record<string, number>;
}

export interface Publication {
  id: string;
  content_piece_id: string;
  platform: string;
  platform_post_id: string | null;
  platform_post_url: string | null;
  platform_metadata: Record<string, unknown>;
  status: string;
  error_message: string | null;
  published_at: string | null;
  created_at: string;
}
