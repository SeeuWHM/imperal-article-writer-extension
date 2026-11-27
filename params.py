"""Pydantic param models for Article Writer chat functions.

Mirrors the backend's own request schemas exactly (see
article-writer-backend/service/apps/{projects,articles}/schemas.py) — this
extension is a thin, faithful client, not a second source of truth for
validation rules.
"""
# No `from __future__ import annotations` — chat.function's param validator
# needs real runtime type annotations (see se-ranking-connector/handlers.py
# for the same convention/reasoning).

from typing import List, Optional
from typing_extensions import Annotated
from pydantic import AfterValidator, BaseModel, Field

# Placeholder/fabricated values an LLM sometimes emits instead of a real id
# copied from a prior list/create call (2026-07-17 incident: article_id
# "unknown" was dispatched straight to the backend and 404'd instead of
# failing fast with a clear message). Defense-in-depth alongside the
# kernel's own arg-gate check — real ids are backend-generated uuid4
# strings, so a non-empty value that happens to match one of these is never
# a legitimate id.
_PLACEHOLDER_IDS = {
    "unknown", "undefined", "null", "none", "n/a", "na", "todo", "tbd",
    "string", "example", "placeholder", "xxx",
}


def _reject_placeholder_id(v: str) -> str:
    stripped = v.strip()
    if not stripped or stripped.lower() in _PLACEHOLDER_IDS:
        raise ValueError(
            f"'{v}' looks like a placeholder, not a real id — call the matching list_* function "
            "first and use the real id it returns."
        )
    return v


EntityId = Annotated[str, AfterValidator(_reject_placeholder_id)]


class CreateProjectParams(BaseModel):
    name: str = Field(..., min_length=1, max_length=255, description="Project name, e.g. the site's name")
    site_url: Optional[str] = Field(default=None, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    keywords: List[str] = Field(default_factory=list, description="Target keywords for this project")
    useful_links: List[str] = Field(default_factory=list)
    social_links: List[str] = Field(default_factory=list)
    brand_voice: Optional[str] = Field(default=None, max_length=5000, description="How this brand writes/sounds")


class UpdateProjectContextParams(BaseModel):
    project_id: EntityId = Field(..., description="Project ID from list_projects")
    name: Optional[str] = Field(default=None, max_length=255)
    site_url: Optional[str] = Field(default=None, max_length=500)
    description: Optional[str] = Field(default=None, max_length=5000)
    keywords: Optional[List[str]] = Field(default=None)
    useful_links: Optional[List[str]] = Field(default=None)
    social_links: Optional[List[str]] = Field(default=None)
    brand_voice: Optional[str] = Field(default=None, max_length=5000)


class ProjectIdParams(BaseModel):
    project_id: EntityId = Field(..., description="Project ID from list_projects")


class AddReferenceLinkParams(BaseModel):
    project_id: EntityId = Field(..., description="Project ID from list_projects")
    url: str = Field(..., min_length=1, max_length=500,
                     description="URL of an internal page on THIS project's own site")
    description: str = Field(..., min_length=1, max_length=300,
                             description="What that page is about / its topic — the writer uses it to build a natural link anchor")


class ReferenceLinkItem(BaseModel):
    url: str = Field(..., min_length=1, max_length=500,
                     description="URL of an internal page on THIS project's own site")
    description: str = Field(..., min_length=1, max_length=300,
                             description="What that page is about / its topic")


class BatchAddReferenceLinksParams(BaseModel):
    project_id: EntityId = Field(..., description="Project ID from list_projects")
    links: List[ReferenceLinkItem] = Field(..., min_length=1, max_length=50,
                                           description="List of internal links to add (url + description)")


class RemoveReferenceLinkParams(BaseModel):
    project_id: EntityId = Field(..., description="Project ID from list_projects")
    url: str = Field(..., min_length=1, max_length=500, description="URL of the reference link to remove")


class CreateArticleParams(BaseModel):
    project_id: EntityId = Field(..., description="Project this article belongs to")
    title: Optional[str] = Field(default=None, max_length=500)
    target_keyword: Optional[str] = Field(default=None, max_length=255)


class ListArticlesParams(BaseModel):
    project_id: Optional[str] = Field(default=None, description="Filter by project")
    status: Optional[str] = Field(default=None, description="idea | writing | review | published")


class ArticleIdParams(BaseModel):
    article_id: EntityId = Field(..., description="Article ID from list_articles")


class UpdateArticleStatusParams(BaseModel):
    article_id: EntityId = Field(...)
    status: str = Field(..., description="idea | writing | review | published")


class UpdateArticleMetaParams(BaseModel):
    article_id: EntityId = Field(...)
    title: Optional[str] = Field(default=None, max_length=500)
    meta_description: Optional[str] = Field(
        default=None, max_length=320,
        description="SEO meta description — aim for 70-165 characters",
    )
    target_keyword: Optional[str] = Field(default=None, max_length=255)


class GenerateArticleParams(BaseModel):
    article_id: EntityId = Field(...)
    brief: str = Field(..., min_length=1, max_length=10000, description="What the article should cover")
    target_keyword: Optional[str] = Field(default=None, max_length=255)
    source_snippets: List[str] = Field(
        default_factory=list,
        description="Real facts/data (from web search or other extensions) the article must be grounded in",
    )


class PatchArticleParams(BaseModel):
    article_id: EntityId = Field(...)
    instruction: str = Field(..., min_length=1, max_length=2000, description="e.g. 'rewrite the paragraph about delivery'")
    section_hint: Optional[str] = Field(default=None, max_length=255, description="Heading or keyword to help locate the section")


class SaveArticleSectionParams(BaseModel):
    article_id: EntityId = Field(...)
    order_index: int = Field(..., ge=0)
    heading: Optional[str] = Field(default=None, max_length=500)
    content: Optional[str] = Field(default=None, max_length=200000)


class SaveFullArticleParams(BaseModel):
    """PANEL-ONLY: the whole merged document from the single-window editor —
    not something Webbee should ever construct from chat."""
    article_id: EntityId = Field(...)
    content_html: str = Field(default="", max_length=400000)


class EditFullArticleParams(BaseModel):
    """Webbee's own full-text edit — the complete edited article as Markdown
    (leading `# ` = title, `## ` = section headings, body in light markdown).
    Distinct from patch_article (targeted one-section rewrite): this replaces
    the whole document with exactly what you submit — nothing is re-generated,
    so preserve every unchanged part verbatim."""
    article_id: EntityId = Field(..., description="Article ID from list_articles")
    content_markdown: str = Field(..., min_length=1, max_length=400000,
                                  description="The COMPLETE edited article as Markdown (# title, ## headings, body)")
