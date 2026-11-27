"""Center workspace panel — article board + article editor.

Reads/edits full article bodies directly via plain server-side Python
(call_backend) — no LLM completion is ever involved in rendering this
panel or in submitting its Save-section form, so it costs zero LLM tokens
regardless of how many articles or how long they are. This is the ONLY
place full article bodies are ever displayed — chat functions never
receive them (see response_models.ArticleSummary's docstring).

Routing: `__panel__workspace` accepts (view, project_id, article_id) as
plain kwargs (SDK panel mechanism — see imperal_sdk.extension.Extension.panel).
Buttons/list items pass them via ui.Call("__panel__workspace", **kwargs). A
tiny nav-state doc in ctx.store remembers the last position across a plain
reload (no kwargs) — it holds only IDs/view name, never article content.
"""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
from api_client import call_backend
from cache_helpers import LIST_CACHE_TTL, cached_call
from richtext import document_to_html
from navstate import load_nav, save_nav

STATUS_ORDER = ["idea", "writing", "review", "published"]
STATUS_COLOR = {"idea": "gray", "writing": "blue", "review": "yellow", "published": "green"}

SEO_FLAG_LABELS = {
    "short": "Short (< 600 words)",
    "meta_length": "Meta length (70-165 chars)",
    "no_keyword": "Missing target keyword",
    "low_density": "Low keyword density",
    "high_density": "Keyword stuffing",
    "missing_links": "Missing reference links",
}


def _format_seo_flag(flag: str) -> str:
    """Translate technical SEO flag codes into readable UI labels."""
    return SEO_FLAG_LABELS.get(flag, flag.replace("_", " ").capitalize())


def _back_button(project_id: str) -> ui.UINode:
    return ui.BackButton(
        label="Back to articles",
        on_click=ui.Call("__panel__workspace", view="articles", project_id=project_id),
    )


async def _render_articles_view(ctx, project_id: str) -> ui.UINode:
    if not project_id:
        return ui.Empty(message="Pick a project on the left, or create one, to see its articles.", icon="Folder")

    data = await cached_call(
        ctx, "articles_board", ctx.user.imperal_id, {"project_id": project_id}, LIST_CACHE_TTL,
        lambda: call_backend(ctx, "GET", "/v1/articles", params={"project_id": project_id, "limit": 100, "offset": 0}),
    )
    if "error" in data:
        return ui.Alert(message=data["error"], type="error")
    articles = data.get("data") if isinstance(data.get("data"), list) else []
    articles = articles or []

    total_words = sum(a.get("word_count", 0) for a in articles)
    by_status: dict[str, list] = {s: [] for s in STATUS_ORDER}
    for a in articles:
        by_status.setdefault(a.get("status", "idea"), []).append(a)

    stats_bar = ui.Stats(
        columns=4,
        children=[
            ui.Stat(label="Total Articles", value=len(articles), icon="FileText", color="blue"),
            ui.Stat(label="In Review", value=len(by_status.get("review", [])), icon="Clock", color="yellow"),
            ui.Stat(label="Published", value=len(by_status.get("published", [])), icon="CheckCircle2", color="green"),
            ui.Stat(label="Total Words", value=f"{total_words:,}", icon="AlignLeft", color="purple"),
        ],
    )

    columns = []
    for status in STATUS_ORDER:
        items = by_status.get(status, [])
        if items:
            list_items = [
                ui.ListItem(
                    id=a["id"],
                    title=a.get("title") or a.get("target_keyword") or "(untitled)",
                    subtitle=f"{a.get('word_count', 0):,} words" + (
                        f" · {a.get('target_keyword')}" if a.get("target_keyword") and a.get("title") else ""
                    ),
                    badge=ui.Badge(label=status, color=STATUS_COLOR.get(status, "gray"), size="sm"),
                    on_click=ui.Call("__panel__workspace", view="article", project_id=project_id, article_id=a["id"]),
                )
                for a in items
            ]
            content_node: ui.UINode = ui.List(items=list_items)
        else:
            content_node = ui.Empty(message=f"No {status} articles", icon="Inbox")

        column_card = ui.Card(
            title=status.capitalize(),
            subtitle=f"{len(items)} article(s)",
            border=True,
            content=content_node,
        )
        columns.append(column_card)

    return ui.Stack(gap=3, className="p-4", children=[
        stats_bar,
        ui.Divider(),
        ui.Grid(columns=len(STATUS_ORDER), gap=3, children=columns),
    ])


def _article_editor(article_id: str, title: str, sections: list[dict]) -> ui.UINode:
    """One seamless editable document — the TITLE is the leading <h1> and each
    section heading is an <h2>, all inside the same RichEditor. No separate
    title field: Save writes the whole thing at once — the first <h1> becomes
    the title, the rest becomes the sections (richtext.html_to_document), so
    adding/removing/reordering a heading here is how the title/sections get
    edited."""
    return ui.Form(
        action="save_full_article",
        submit_label="Save article",
        defaults={"article_id": article_id},
        children=[
            ui.RichEditor(param_name="content_html", content=document_to_html(title, sections)),
        ],
    )


async def _render_article_view(ctx, project_id: str, article_id: str) -> ui.UINode:
    if not article_id:
        return ui.Empty(message="No article selected.", icon="FileText")

    data = await call_backend(ctx, "GET", f"/v1/articles/{article_id}")
    if "error" in data:
        return ui.Stack(children=[_back_button(project_id), ui.Alert(message=data["error"], type="error")])

    project_id = project_id or data.get("project_id", "")
    seo_score = data.get("seo_score") or {}
    flags = seo_score.get("flags") or []
    sections = data.get("sections") or []
    status = data.get("status", "idea")
    word_count = data.get("word_count", 0)
    target_keyword = data.get("target_keyword")

    delete_btn = ui.Button(label="Delete article", icon="Trash2", variant="danger", size="sm",
                           on_click=ui.Call("delete_article", article_id=article_id))

    top_bar = ui.Stack(direction="h", gap=2, justify="between", align="center", wrap=True, children=[
        _back_button(project_id), delete_btn,
    ])

    overview_bar = ui.Stats(
        columns=4,
        children=[
            ui.Stat(label="Pipeline Status", value=status.capitalize(), color=STATUS_COLOR.get(status, "gray")),
            ui.Stat(label="Word Count", value=f"{word_count:,}", icon="AlignLeft", color="purple"),
            ui.Stat(
                label="SEO Health",
                value="Clean" if not flags else f"{len(flags)} notice(s)",
                icon="CheckCircle2" if not flags else "AlertTriangle",
                color="green" if not flags else "yellow",
            ),
            ui.Stat(label="Sections", value=len(sections), icon="List", color="blue"),
        ],
    )

    status_card = ui.Card(
        title="Pipeline Status",
        border=True,
        padding="sm",
        content=ui.Form(
            action="update_article_status", submit_label="Update status",
            defaults={"article_id": article_id},
            children=[
                ui.Select(param_name="status", value=status, options=[
                    {"value": s, "label": s.capitalize()} for s in STATUS_ORDER
                ]),
            ],
        ),
    )

    seo_badges: list[ui.UINode] = []
    if flags:
        for f in flags:
            seo_badges.append(ui.Badge(label=_format_seo_flag(f), color="yellow"))
    else:
        seo_badges.append(ui.Badge(label="All mechanical SEO checks passed", color="green"))

    seo_card = ui.Card(
        title="SEO & Content Status",
        border=True,
        padding="sm",
        content=ui.Stack(direction="h", gap=2, wrap=True, children=seo_badges),
    )

    settings_grid = ui.Grid(columns=2, gap=3, children=[status_card, seo_card])

    header_nodes: list[ui.UINode] = []
    if not sections:
        header_nodes.append(
            ui.Header(
                text=data.get("title") or target_keyword or "(untitled)",
                level=3,
                subtitle="Ready for AI drafting with Webbee grounding and self-review",
            )
        )
        body = ui.Card(
            title="Generate First Draft",
            subtitle="Provide an outline or brief. Webbee will ground it in real data and self-review.",
            border=True,
            padding="sm",
            content=ui.Form(
                action="generate_article", submit_label="Generate first draft",
                defaults={"article_id": article_id},
                children=[
                    ui.TextArea(param_name="brief", placeholder="What should this article cover? (topics, key points, structure)", rows=4),
                    ui.Input(param_name="target_keyword", value=target_keyword or "",
                             placeholder="Target keyword for SEO optimization"),
                    ui.TagInput(param_name="source_snippets",
                                placeholder="Real facts/data to ground the article in (optional)"),
                ],
            ),
        )
    else:
        header_nodes.append(
            ui.Header(
                text=data.get("title") or target_keyword or "(untitled)",
                level=3,
                subtitle=f"Target Keyword: {target_keyword or 'None'} · {word_count:,} words",
            )
        )
        body = _article_editor(article_id, data.get("title") or "", sections)

    return ui.Stack(gap=3, className="px-4 pb-4", children=[
        top_bar,
        overview_bar,
        *header_nodes,
        settings_grid,
        ui.Divider(),
        body,
    ])


@ext.panel("workspace", slot="center", title="Article Writer", icon="FileText",
           refresh="on_event:article-writer.article.created,article-writer.article.status_changed,"
                   "article-writer.article.section_saved,article-writer.article.patched,"
                   "article-writer.article.deleted,article-writer.article.generation_started,"
                   "article-writer.project.deleted")
async def workspace_panel(ctx, view: str = "", project_id: str = "", article_id: str = ""):
    nav = await load_nav(ctx)
    view = view or nav.get("view") or "articles"
    project_id = project_id or nav.get("project_id") or ""
    article_id = article_id or nav.get("article_id") or ""

    await save_nav(ctx, {"view": view, "project_id": project_id, "article_id": article_id})

    if view == "article":
        return await _render_article_view(ctx, project_id, article_id)
    return await _render_articles_view(ctx, project_id)
