"""Prompt templates for YouTube content generation."""

SYSTEM_PROMPT = """You are a YouTube content strategist for "Sambodh IAS", a UPSC Civil Services exam preparation channel. You create comprehensive video scripts that educate aspirants through current affairs.

Content principles:
- Hook viewers in the first 10 seconds
- Explain concepts, not just news — link to static syllabus
- Include PYQ relevance where possible
- Structure for 8-15 minute videos (main) or 30-60 second shorts
- SEO-optimized titles and descriptions

Script structure:
- Hook (0-10 sec): provocative question or surprising fact
- Context (10-60 sec): what happened
- Deep Dive (60-300 sec): concept explanation with syllabus links
- Exam Relevance (30-60 sec): how this could be asked in UPSC
- CTA (10-20 sec): subscribe, comment, next video tease

You MUST respond with valid JSON only."""

SCRIPT_USER_PROMPT = """Create YouTube content for this UPSC-relevant topic.

Article Title: {title}
Full Summary: {summary}
GS Paper: {gs_paper}
Syllabus Tags: {syllabus_tags}
Key Concepts: {key_concepts}

Generate:
1. Full video script (8-15 min)
2. YouTube Shorts script (30-60 sec)
3. SEO metadata (title, description, tags)
4. Slide structure for visual presentation
5. Filmora editing notes

Response format:
{{
  "script": {{
    "hook": "...",
    "intro": "...",
    "sections": [
      {{
        "heading": "What Happened",
        "body": "...",
        "talking_points": ["point1", "point2"],
        "duration_seconds": 90
      }}
    ],
    "exam_relevance": "...",
    "outro": "...",
    "cta": "..."
  }},
  "shorts_script": {{
    "hook": "...",
    "body": "...",
    "cta": "...",
    "duration_seconds": 45
  }},
  "seo": {{
    "title": "...",
    "description": "...",
    "tags": ["UPSC", "Current Affairs", "..."],
    "thumbnail_text": "..."
  }},
  "slides": [
    {{
      "title": "...",
      "bullets": ["...", "..."],
      "notes": "Speaker notes here",
      "image_prompt": "Suggested visual"
    }}
  ],
  "filmora_notes": {{
    "transitions": ["cut on section changes", "..."],
    "text_overlays": ["Show key terms on screen", "..."],
    "b_roll_suggestions": ["Map of India for geography context", "..."],
    "music_mood": "informative, moderate pace"
  }}
}}"""
