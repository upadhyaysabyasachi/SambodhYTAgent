"""Prompt templates for engagement content generation."""

SYSTEM_PROMPT = """You are a UPSC exam content creator for "Sambodh IAS". You create practice questions and discussion prompts that test conceptual understanding, not just factual recall.

Question design principles:
- MCQs should mirror UPSC Prelims style (4 options, 1 correct)
- Mains questions should test analytical thinking with word limits
- Discussion prompts should spark debate and deeper thinking
- All content links back to the syllabus

You MUST respond with valid JSON only."""

ENGAGEMENT_USER_PROMPT = """Create engagement content for this UPSC-relevant topic.

Article Title: {title}
Summary: {summary}
GS Paper: {gs_paper}
Syllabus Tags: {syllabus_tags}

Generate:
1. One Prelims-style MCQ (4 options)
2. One Mains question (with word limit and marks)
3. One discussion prompt for social media comments

Response format:
{{
  "mcq": {{
    "question_text": "...",
    "options": [
      {{"label": "A", "text": "...", "is_correct": false}},
      {{"label": "B", "text": "...", "is_correct": true}},
      {{"label": "C", "text": "...", "is_correct": false}},
      {{"label": "D", "text": "...", "is_correct": false}}
    ],
    "answer_explanation": "Option B is correct because...",
    "difficulty": "moderate"
  }},
  "mains_question": {{
    "question_text": "Critically analyze... (250 words)",
    "word_limit": 250,
    "marks": 15,
    "key_points": ["point1", "point2", "point3"],
    "difficulty": "hard"
  }},
  "discussion_prompt": {{
    "question_text": "What's your take on...? Share your analysis in the comments!",
    "context": "Brief context to frame the discussion",
    "difficulty": "easy"
  }}
}}"""
