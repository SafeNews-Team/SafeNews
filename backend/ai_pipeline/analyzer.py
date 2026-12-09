import os
from datetime import datetime, timezone
from typing import List, Literal
from dotenv import load_dotenv
from openai import OpenAI
from pydantic import BaseModel, Field
from supabase import create_client, Client

# Load environment variables from .env
load_dotenv()

ANALYSIS_VERSION = "v1"


# Structured schema aligned with the team's analysis_example.json contract
class HardEntity(BaseModel):
    type: str
    value: str


class SentenceAnalysis(BaseModel):
    sentence_id: str = Field(
        description="'headline' for the article title, and 's1', 's2', etc. for body sentences"
    )
    text: str
    category: Literal["war", "violence", "body_image", "neutral"]
    sensitivity_score: int = Field(
        ge=1, le=10, description="Sensitivity score from 1 (neutral) to 10 (highly triggering)"
    )
    essential: bool = Field(
        description="Whether the sentence contains an essential news fact that must be preserved"
    )
    public_safety: bool = Field(
        description="Whether the sentence contains an official public safety or emergency instruction"
    )
    claim_type: Literal["reported_fact", "attributed_claim", "opinion"]
    hard_entities: List[HardEntity] = Field(default_factory=list)
    essential_facts: List[str] = Field(default_factory=list)


class ArticleAnalysis(BaseModel):
    sentences: List[SentenceAnalysis]


SYSTEM_PROMPT = """
You are an article analysis engine for SafeNews.
Given an article's headline and body, split them into the headline (with sentence_id="headline") and individual sentences (s1, s2, s3...).
For each sentence, classify the following fields accurately:
- category: One of 'war' (war/security/conflict), 'violence' (violence/crime), 'body_image' (body image/eating disorders), or 'neutral'.
- sensitivity_score: An integer from 1 to 10 (10 = highly graphic/triggering, 1 = completely calm/neutral).
- essential: True if the sentence conveys a core news fact that must be preserved; False if it is emotional description, graphic detail, or non-essential background.
- public_safety: True only if the sentence contains an official life-saving directive or public safety instruction.
- claim_type: 'reported_fact' for directly reported facts, 'attributed_claim' for claims attributed to a source/person, or 'opinion'.
- hard_entities: List of concrete entities (time, date, location, numbers/quantities) with 'type' and 'value'.
- essential_facts: List of concise statements summarizing the essential facts in the sentence (empty list if essential=False).
"""


def analyze_article(client: OpenAI, title: str, body: str) -> dict:
    user_content = f"Headline: {title}\n\nBody:\n{body}"
    response = client.beta.chat.completions.parse(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": user_content},
        ],
        response_format=ArticleAnalysis,
        temperature=0.1,
    )
    parsed = response.choices[0].message.parsed
    return parsed.model_dump()


def run_pipeline():
    supabase_url = os.getenv("SUPABASE_URL")
    supabase_key = os.getenv("SUPABASE_KEY")
    openai_key = os.getenv("OPENAI_API_KEY")

    if not all([supabase_url, supabase_key, openai_key]) or "כאן_נדביק" in openai_key:
        print("Error: Missing API tokens in .env file. Please configure them first.")
        return

    db: Client = create_client(supabase_url, supabase_key)
    ai_client = OpenAI(api_key=openai_key)

    # Fetch approved articles pending analysis
    response = (
        db.table("articles")
        .select("id, title, body")
        .eq("processing_allowed", True)
        .is_("analysis", "null")
        .execute()
    )
    articles = response.data or []
    print(f"Found {len(articles)} articles pending analysis.")

    for article in articles:
        article_id = article["id"]
        title = article.get("title") or ""
        body = article.get("body") or ""

        print(f"Analyzing article: {title[:40]}...")
        try:
            analysis_json = analyze_article(ai_client, title, body)
            now_iso = datetime.now(timezone.utc).isoformat()

            db.table("articles").update({
                "analysis": analysis_json,
                "analysis_version": ANALYSIS_VERSION,
                "analyzed_at": now_iso,
            }).eq("id", article_id).execute()

            print(f"Success: Article {article_id} updated in database.")
        except Exception as e:
            print(f"Error analyzing article {article_id}: {e}")


if __name__ == "__main__":
    run_pipeline()
    

