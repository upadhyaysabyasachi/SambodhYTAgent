# Sambodh IAS Content Agent — Product Requirements Document

## Overview

The **Sambodh IAS Content Agent** is an AI-powered content creation and distribution pipeline for a UPSC Civil Services exam-focused YouTube and social media brand. It autonomously fetches daily news, filters for UPSC conceptual relevance, maps to the GS syllabus, generates multi-platform content with visual creatives, and publishes with human-in-the-loop approval.

**Brand**: Sambodh IAS
**Platforms**: Twitter/X, YouTube, Instagram
**Target audience**: UPSC CSE aspirants
**Tech stack**: Python/FastAPI backend, Next.js dashboard, Supabase (PostgreSQL), OpenAI + Groq LLMs

---

## System Architecture

```
RSS Feeds (The Hindu, Indian Express, PIB)
       │
       ▼
 FetcherAgent ──▶ articles table (shared with Sambodh IAS website)
       │
       ▼
 RelevanceAgent ──▶ Score 0.0-1.0, threshold 0.7 (conceptual depth only)
       │
       ▼
 MapperAgent ──▶ Map to GS1-GS4/Prelims + syllabus_topics + concepts
       │
       ▼
 ┌────────────┐  ┌────────────┐  ┌──────────────┐
 │TwitterAgent│  │YouTubeAgent│  │InstagramAgent│
 └─────┬──────┘  └─────┬──────┘  └──────┬───────┘
       └────────────────┼────────────────┘
                        ▼
                 CreativeAgent ──▶ Render HTML templates → PNG (carousels, thumbnails, stories)
                        │
                        ▼
                 EngagementAgent ──▶ MCQs, Mains Qs, discussion prompts
                        │
                        ▼
                 Dashboard: Human Review & Approval
                        │
                        ▼
                 PublisherAgent ──▶ Twitter API, YouTube API, Instagram Graph API
```

---

## Pipeline Agents

### 1. FetcherAgent
- **Sources**: The Hindu (6 RSS feeds), Indian Express (5 feeds), PIB (1 feed)
- **Filtering**: Skips sports, entertainment, lifestyle, photos, city news, viral content
- **PIB-specific**: Rejects Hindi text (Devanagari detection), routine ministry PR (condolences, greetings, appointments), articles without UPSC keywords
- **Dedup**: URL-based uniqueness check against existing `articles` table
- **Output**: New articles + `ca_article_processing` records with status `fetched`

### 2. RelevanceAgent
- **Model**: gpt-4o-mini (batch of 20 articles per call)
- **Threshold**: 0.7 (strict — only conceptually deep content passes)
- **Accepts**: Editorials, explained pieces, SC judgments, policy analysis, structural economic analysis
- **Rejects**: Episodic one-time news, price changes without analysis, routine announcements, election campaign coverage, reaction pieces
- **Test**: "Could a UPSC question be framed from the CONCEPTS in this article?"
- **Output**: `relevance_score`, `is_relevant`, `relevance_reasoning`, `extracted_topics`

### 3. MapperAgent
- **Model**: gpt-4o-mini (1 call per article)
- **Maps to**: GS Paper (Prelims/GS1/GS2/GS3/GS4), `syllabus_topics` table, `concepts` table
- **Validates**: FK IDs against DB before insert (prevents hallucinated references)
- **Output**: `ca_syllabus_mappings` records + `ai_summary` on processing record

### 4. Content Agents (Twitter, YouTube, Instagram)

**Per article, generates:**

| Platform | Formats | Details |
|----------|---------|---------|
| **Twitter** | `tweet`, `thread` | 280-char tweet + 3-5 tweet thread with hashtags |
| **YouTube** | `yt_script`, `yt_shorts_script`, `yt_seo`, `yt_slides` | Full video script (8-15 min), shorts script (30-60s), title/description/tags, slide deck with speaker notes |
| **Instagram** | `ig_carousel`, `ig_reel_script`, `ig_story` | 5-7 slide carousel, 30-60s reel script, 3-4 interactive story frames |

All content stored in `ca_content_pieces` with structured `content_body` JSONB.

### 5. CreativeAgent
- **Renders**: HTML/CSS branded templates → PNG images via `html2image` (Chrome headless)
- **Templates**:
  - Instagram carousel slides (1080x1080px) — dark theme, numbered, GS paper badge
  - YouTube thumbnails (1280x720px) — bold text, gradient background, brand bar
  - Instagram story frames (1080x1920px) — gradient backgrounds, interactive sticker areas
- **Storage**: Supabase Storage bucket `content-images` (public read)
- **Output**: `image_urls` array patched into `content_body` JSONB

### 6. EngagementAgent
- **Per article generates**: 1 MCQ (Prelims-style, 4 options) + 1 Mains question (word limit, marks, key points) + 1 discussion prompt
- **Output**: `ca_engagement_items` with `item_type`, `question_text`, `options`, `answer_explanation`, `difficulty`

### 7. PublisherAgent
- **Twitter**: `tweepy.Client` — posts tweets, chains threads with `in_reply_to_tweet_id`, attaches media
- **YouTube**: `google-api-python-client` — updates video title/description/tags, uploads thumbnail
- **Instagram**: Graph API via `httpx` — carousel posts (multi-image), single image posts
- **Records**: All publications tracked in `ca_publications` with `platform_post_id`, `platform_post_url`, `status`

---

## Database Schema

All content agent tables use `ca_` prefix to separate from the existing Sambodh IAS website schema (51 tables). The content agent **never modifies** website tables — only reads from `articles`, `syllabus_topics`, and `concepts`.

### New Tables (9)

| Table | Purpose | Key Fields |
|-------|---------|------------|
| `ca_pipeline_configs` | Named pipeline configurations | name, schedule_cron, config JSONB |
| `ca_pipeline_runs` | Execution tracking | status, stats JSONB, error_log, triggered_by |
| `ca_article_processing` | Per-article pipeline metadata | article_id FK, relevance_score, is_relevant, processing_status, ai_summary |
| `ca_syllabus_mappings` | Article → syllabus mapping | article_processing_id FK, syllabus_topic_id FK, concept_id FK, gs_paper, mapping_confidence |
| `ca_content_pieces` | Generated platform content | platform, content_format, content_body JSONB, status, source_article_ids |
| `ca_content_versions` | Edit history | content_piece_id FK, version_number, edited_by (ai/human) |
| `ca_engagement_items` | MCQs, Mains Qs, prompts | item_type, question_text, options JSONB, difficulty, gs_paper |
| `ca_publications` | Platform post tracking | content_piece_id FK, platform, platform_post_id, status |
| `ca_engagement_metrics` | Time-series engagement data | publication_id FK, impressions, likes, shares, engagement_rate |

### Boundary Rules

| Existing Table | Access | Notes |
|---|---|---|
| `articles` | READ + INSERT | Fetcher adds articles; shared with website |
| `syllabus_topics` | READ only | FK reference for mapping |
| `concepts` | READ only | FK reference for mapping |
| All website tables | NO TOUCH | news_concept_cards, social_posts, users, etc. |

---

## Dashboard

### Pages

| Page | URL | Function |
|------|-----|----------|
| Home | `/` | Today's stats, pipeline trigger button, latest run status |
| Articles | `/articles` | Browse fetched articles, filter by source |
| Content | `/content` | View generated content, filter by platform/status/GS paper |
| Content Detail | `/content/[id]` | View/edit content body, approve/reject, version history |
| Review | `/review` | Approval queue with bulk approve/reject |
| Publish | `/publish` | Publish approved content, platform selector, YouTube video_id input, publish history |

### Content Lifecycle
```
draft → reviewed → approved → scheduled → publishing → published
                 → archived (rejected)
                                        → failed
```

---

## API Endpoints

```
POST   /api/pipeline/trigger/sync      # Run pipeline (sync, for testing)
POST   /api/pipeline/trigger            # Run pipeline (async)
GET    /api/pipeline/runs               # List runs
GET    /api/pipeline/runs/{id}          # Run details

GET    /api/articles                    # List articles (?source=&limit=)
GET    /api/articles/{id}               # Article + processing metadata

GET    /api/content                     # List content (?platform=&status=&gs_paper=)
GET    /api/content/{id}                # Content + version history
PATCH  /api/content/{id}                # Edit content (creates version)
POST   /api/content/{id}/approve        # Approve
POST   /api/content/{id}/reject         # Reject

GET    /api/engagement                  # List engagement items
PATCH  /api/engagement/{id}             # Edit engagement item

POST   /api/publish/{content_id}        # Publish single piece
POST   /api/publish/batch               # Publish all approved
GET    /api/publish/status              # Publication history

GET    /api/stats/today                 # Today's overview
```

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `SUPABASE_URL` | required | Supabase project URL |
| `SUPABASE_SERVICE_ROLE_KEY` | required | Service role key (bypasses RLS) |
| `OPENAI_API_KEY` | required | Primary LLM provider |
| `GROQ_API_KEY` | optional | Fallback LLM provider (free tier) |
| `OPENAI_MODEL` | gpt-4o-mini | Primary model (~20x cheaper than gpt-4o) |
| `GROQ_MODEL` | llama-3.3-70b-versatile | Fallback model |
| `RELEVANCE_THRESHOLD` | 0.7 | Minimum score for UPSC relevance |
| `MAX_ARTICLES` | 10 | Articles per pipeline run (0 = unlimited) |
| `PIPELINE_SCHEDULE_CRON` | 0 6 * * * | Daily at 6 AM IST |
| `TWITTER_*` | optional | Twitter API credentials |
| `YOUTUBE_*` | optional | YouTube API credentials |
| `INSTAGRAM_*` | optional | Instagram Graph API credentials |

### LLM Strategy
- **Primary**: OpenAI (gpt-4o-mini) with 120s timeout
- **Fallback**: Groq (llama-3.3-70b) on non-rate errors
- **Retry**: 3 attempts with 15/30/45s backoff on rate limits
- **Cost control**: `max_articles` limits per-run processing

---

## Content Output Formats

### Twitter
```json
{
  "tweet": { "text": "...", "hashtags": ["#UPSC", "..."] },
  "thread": { "tweets": [{"text": "1/4 ..."}], "hashtags": [] }
}
```

### YouTube
```json
{
  "yt_script": { "hook": "...", "sections": [{"heading": "...", "body": "..."}], "cta": "..." },
  "yt_seo": { "title": "...", "description": "...", "tags": [], "thumbnail_text": "...", "image_urls": ["..."] },
  "yt_slides": { "slides": [{"title": "...", "bullets": [], "image_prompt": "..."}] }
}
```

### Instagram
```json
{
  "ig_carousel": { "slides": [{"heading": "...", "body": "..."}], "caption": "...", "hashtags": [], "image_urls": ["..."] },
  "ig_reel_script": { "hook": "...", "scenes": [{"visual": "...", "voiceover": "..."}] },
  "ig_story": { "frames": [{"text": "...", "background": "...", "sticker_type": "poll"}], "image_urls": ["..."] }
}
```

### Engagement
```json
{
  "mcq": { "question_text": "...", "options": [{"label": "A", "text": "...", "is_correct": false}], "answer_explanation": "..." },
  "mains_question": { "question_text": "... (250 words)", "word_limit": 250, "marks": 15, "key_points": [] },
  "discussion_prompt": { "question_text": "What's your take on...?", "context": "..." }
}
```

---

## Current Data (as of April 2026)

| Metric | Count |
|--------|-------|
| Total articles fetched | 5,821 |
| Article processing records | 19,637 |
| Syllabus mappings | 6,208 |
| Content pieces generated | 3,992 |
| Engagement items | 5,784 |
| Pipeline runs | 19 |
| Supabase Storage images | 20+ |

---

## Running the System

### Start both servers
```bash
./start.sh
```
Finds available ports, configures `.env.local`, starts backend + dashboard. Ctrl+C to stop.

### Test pipeline (cheap, uses existing data)
```bash
cd backend
.venv/bin/python test_pipeline.py 3
```
Generates content for 3 already-mapped articles (~$0.02 with gpt-4o-mini). Produces 27 content pieces + 9 engagement items + 20 rendered images.

### Trigger full pipeline
```bash
curl -X POST http://localhost:8082/api/pipeline/trigger/sync \
  -H 'Content-Type: application/json' \
  -d '{"max_articles": 5}'
```

---

## Project Structure

```
SambodhYTAgent/
├── CLAUDE.md                          # Workflow guidelines
├── start.sh                           # Start both servers
├── .gitignore
├── docs/
│   ├── UPSC_GS_Syllabus.md           # UPSC syllabus reference
│   └── PRD.md                         # This document
├── backend/
│   ├── pyproject.toml                 # Python deps (uv)
│   ├── .env.example
│   ├── test_pipeline.py              # Quick test script
│   └── src/
│       ├── main.py                    # FastAPI app
│       ├── config.py                  # Settings
│       ├── db.py                      # Supabase client
│       ├── agents/
│       │   ├── base.py               # BaseAgent + LLM providers
│       │   ├── fetcher.py            # RSS fetching
│       │   ├── relevance.py          # UPSC relevance scoring
│       │   ├── mapper.py             # Syllabus mapping
│       │   ├── creative.py           # Visual rendering
│       │   ├── engagement.py         # MCQ/question generation
│       │   ├── publisher.py          # Platform publishing
│       │   └── content/
│       │       ├── base_content.py   # Shared content agent logic
│       │       ├── twitter.py
│       │       ├── youtube.py
│       │       └── instagram.py
│       ├── pipeline/
│       │   ├── orchestrator.py       # Pipeline coordinator
│       │   └── scheduler.py          # APScheduler cron
│       ├── routes/                    # FastAPI route handlers
│       ├── models/                    # Pydantic models
│       ├── prompts/                   # LLM prompt templates
│       ├── templates/                 # HTML/CSS for creative rendering
│       └── utils/
│           └── rss.py                # RSS feeds + PIB filtering
├── dashboard/
│   └── src/
│       ├── app/                       # Next.js pages
│       └── lib/
│           ├── api.ts                # Backend API client
│           └── supabase.ts           # Supabase client
└── supabase/
    └── migrations/                    # DB migration SQL
```
