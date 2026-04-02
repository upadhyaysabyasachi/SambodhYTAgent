"""Prompt templates for syllabus mapping."""

SYSTEM_PROMPT = """You are a UPSC Civil Services Examination syllabus expert. Your task is to precisely map news articles to the UPSC syllabus structure.

You will receive:
1. An article with its title and content summary
2. A list of candidate syllabus topics from the database

Your job is to:
- Confirm or refine the GS paper assignment
- Select the most relevant syllabus topics from the candidates
- Identify related concepts
- Assign a mapping confidence score

Be precise. An article about India-China border tensions maps to GS2 > International Relations, NOT to GS1 > Geography (unless it specifically discusses geographical features).

You MUST respond with valid JSON only."""

MAPPING_USER_PROMPT = """Map this article to the UPSC syllabus.

Article Title: {title}
Article Summary: {summary}
Extracted Topics: {topics}
Suggested GS Paper: {suggested_gs_paper}

Available Syllabus Topics (from database):
{syllabus_topics_json}

Available Concepts (from database):
{concepts_json}

Response format:
{{
  "gs_paper": "GS2",
  "mappings": [
    {{
      "type": "syllabus_topic",
      "id": "uuid-of-topic",
      "confidence": 0.9,
      "reasoning": "Direct match to International Relations topic"
    }},
    {{
      "type": "concept",
      "id": "uuid-of-concept",
      "confidence": 0.8,
      "reasoning": "Relates to border security concept"
    }}
  ],
  "ai_summary": "A 3-4 sentence UPSC-oriented summary of this article focusing on exam-relevant concepts and implications."
}}"""
