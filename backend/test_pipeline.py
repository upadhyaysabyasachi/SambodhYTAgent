"""Test script: run content generation on a few already-mapped articles.
Skips fetching, scoring, and mapping — only generates YouTube, Instagram, and engagement content.
Uses gpt-4o-mini for cost efficiency.

Usage: .venv/bin/python test_pipeline.py [num_articles]
"""

import asyncio
import json
import sys

from src.db import get_supabase
from src.agents.content.twitter import TwitterAgent
from src.agents.content.youtube import YouTubeAgent
from src.agents.content.instagram import InstagramAgent
from src.agents.creative import CreativeAgent
from src.agents.engagement import EngagementAgent


async def test_content_gen(num: int = 3):
    db = get_supabase()

    # Find mapped articles that have Twitter but no YouTube content
    result = db.table("ca_article_processing").select(
        "id, article_id, pipeline_run_id"
    ).eq(
        "processing_status", "content_generated"
    ).range(0, num - 1).execute()

    if not result.data:
        # Fall back to mapped articles
        result = db.table("ca_article_processing").select(
            "id, article_id, pipeline_run_id"
        ).eq(
            "processing_status", "mapped"
        ).range(0, num - 1).execute()

    if not result.data:
        print("No mapped articles found. Run the full pipeline first.")
        return

    # Use the pipeline_run_id from the first article
    run_id = result.data[0]["pipeline_run_id"]
    article_ids = [r["article_id"] for r in result.data]

    print(f"Testing with {len(article_ids)} articles from run {run_id[:8]}...")
    print(f"Article IDs: {[a[:8] + '...' for a in article_ids]}")
    print()

    # Create a test pipeline run
    test_run = db.table("ca_pipeline_runs").insert({
        "status": "generating",
        "triggered_by": "manual",
        "stats": {"test_mode": 1, "articles": len(article_ids)},
        "error_log": [],
    }).execute()
    test_run_id = test_run.data[0]["id"]
    print(f"Test run ID: {test_run_id[:8]}...")

    # Create ca_article_processing records for the test run pointing to same articles
    for r in result.data:
        try:
            db.table("ca_article_processing").insert({
                "article_id": r["article_id"],
                "pipeline_run_id": test_run_id,
                "processing_status": "mapped",
                "is_relevant": True,
                "relevance_score": 0.9,
            }).execute()
        except Exception:
            pass  # May already exist

    # Copy syllabus mappings
    for r in result.data:
        orig_mappings = db.table("ca_syllabus_mappings").select("*").eq(
            "article_processing_id", r["id"]
        ).execute()

        # Get the new processing record
        new_proc = db.table("ca_article_processing").select("id").eq(
            "article_id", r["article_id"]
        ).eq("pipeline_run_id", test_run_id).single().execute()

        if new_proc.data and orig_mappings.data:
            for m in orig_mappings.data:
                try:
                    db.table("ca_syllabus_mappings").insert({
                        "article_processing_id": new_proc.data["id"],
                        "syllabus_topic_id": m.get("syllabus_topic_id"),
                        "concept_id": m.get("concept_id"),
                        "mapping_confidence": m.get("mapping_confidence", 0.5),
                        "mapping_reasoning": m.get("mapping_reasoning", ""),
                        "gs_paper": m.get("gs_paper"),
                    }).execute()
                except Exception:
                    pass

    # Run each content agent
    for label, AgentClass in [
        ("Twitter", TwitterAgent),
        ("YouTube", YouTubeAgent),
        ("Instagram", InstagramAgent),
    ]:
        print(f"\n{'='*50}")
        print(f"Running {label}Agent...")
        agent = AgentClass(db, test_run_id)
        result = await agent.execute()
        print(f"  Success: {result.success}")
        print(f"  Stats: {result.stats}")
        if result.errors:
            print(f"  Errors: {result.errors[:2]}")

    # Render visual creatives
    print(f"\n{'='*50}")
    print("Running CreativeAgent (rendering visuals)...")
    creative = CreativeAgent(db, test_run_id)
    creative_result = await creative.execute()
    print(f"  Success: {creative_result.success}")
    print(f"  Stats: {creative_result.stats}")
    if creative_result.errors:
        print(f"  Errors: {creative_result.errors[:2]}")

    # Run engagement
    print(f"\n{'='*50}")
    print("Running EngagementAgent...")
    eng = EngagementAgent(db, test_run_id)
    eng_result = await eng.execute()
    print(f"  Success: {eng_result.success}")
    print(f"  Stats: {eng_result.stats}")
    if eng_result.errors:
        print(f"  Errors: {eng_result.errors[:2]}")

    # Summary
    content = db.table("ca_content_pieces").select(
        "platform, content_format, title, content_body"
    ).eq("pipeline_run_id", test_run_id).execute()

    engagement = db.table("ca_engagement_items").select(
        "item_type, question_text"
    ).eq("pipeline_run_id", test_run_id).execute()

    print(f"\n{'='*50}")
    print("RESULTS SUMMARY")
    print(f"{'='*50}")
    print(f"Content pieces: {len(content.data)}")
    for p in content.data:
        img_count = len(p.get("content_body", {}).get("image_urls", []))
        img_tag = f" [{img_count} images]" if img_count else ""
        print(f"  [{p['platform']:10s}] {p['content_format']:20s} | {(p.get('title') or 'Untitled')[:50]}{img_tag}")

    # Show sample image URLs
    images = [
        url
        for p in content.data
        for url in p.get("content_body", {}).get("image_urls", [])
    ]
    if images:
        print(f"\nGenerated images: {len(images)}")
        for url in images[:5]:
            print(f"  {url}")
        if len(images) > 5:
            print(f"  ... and {len(images) - 5} more")

    print(f"\nEngagement items: {len(engagement.data)}")
    for e in engagement.data:
        print(f"  [{e['item_type']:20s}] {e['question_text'][:70]}...")

    # Mark test run complete
    from datetime import datetime, timezone
    db.table("ca_pipeline_runs").update({
        "status": "completed",
        "completed_at": datetime.now(timezone.utc).isoformat(),
    }).eq("id", test_run_id).execute()


if __name__ == "__main__":
    num = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    asyncio.run(test_content_gen(num))
