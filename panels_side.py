"""Left sidebar — project switcher + new-project form.

Full context (description/links/socials/brand voice) is filled in later via
chat (update_project_context) — Webbee assembles it with web search and
whatever other extensions are installed. This form only needs the minimum
to create the container: name, site, and a first pass at keywords.
"""
from __future__ import annotations

from imperal_sdk import ui

from app import ext
from api_client import call_backend
from cache_helpers import LIST_CACHE_TTL, cached_call
from navstate import load_nav


def _active_project_detail(p: dict) -> ui.UINode:
    """Full context (keywords, description) — shown for the active project
    styled in a clean Card with visual badges and structured metrics."""
    keywords = p.get("keywords") or []
    ref_links = p.get("reference_links") or []

    meta_items: list[ui.UINode] = []
    if p.get("site_url"):
        meta_items.append(
            ui.Stack(direction="h", gap=1, align="center", children=[
                ui.Icon(name="Globe", size=14),
                ui.Text(content=p["site_url"], variant="caption"),
            ])
        )
    if p.get("description"):
        meta_items.append(ui.Text(content=p["description"], variant="body"))

    if p.get("brand_voice"):
        meta_items.append(
            ui.Stack(direction="v", gap=0.5, children=[
                ui.Text(content="Brand Voice", variant="caption"),
                ui.Text(content=p["brand_voice"], variant="body"),
            ])
        )

    badges: list[ui.UINode] = []
    if ref_links:
        badges.append(ui.Badge(label=f"{len(ref_links)} ref link{'s' if len(ref_links) != 1 else ''}", color="green"))
    if badges:
        meta_items.append(ui.Stack(direction="h", gap=1, wrap=True, children=badges))

    if keywords:
        meta_items.append(
            ui.Stack(
                direction="h",
                gap=1,
                wrap=True,
                children=[ui.Badge(label=k, color="blue") for k in keywords],
            )
        )
    else:
        meta_items.append(ui.Text(content="No keywords yet.", variant="caption"))

    card_content = ui.Stack(gap=2, children=meta_items)
    delete_btn = ui.Button(
        label="Delete project",
        variant="danger",
        size="sm",
        icon="Trash2",
        on_click=ui.Call("delete_project", project_id=p.get("id") or ""),
    )
    return ui.Card(
        title=p.get("name") or "(untitled)",
        subtitle="Active Project",
        content=card_content,
        footer=delete_btn,
    )


def _project_list_item(p: dict) -> ui.UINode:
    """One compact row for an inactive project."""
    kw_count = len(p.get("keywords") or [])
    badge = ui.Badge(label=f"{kw_count} kw", color="gray") if kw_count else None
    return ui.ListItem(
        id=p["id"],
        title=p.get("name") or "(untitled)",
        subtitle=p.get("site_url") or "",
        icon="Folder",
        badge=badge,
        on_click=ui.Call("open_project", project_id=p["id"]),
    )


@ext.panel("sidebar", slot="left", title="Article Writer", icon="FileText",
           default_width=260,
           refresh="on_event:article-writer.project.created,article-writer.project.updated,article-writer.project.deleted")
async def sidebar_panel(ctx):
    nav = await load_nav(ctx)
    active_project_id = nav.get("project_id") or ""

    data = await cached_call(
        ctx, "projects", ctx.user.imperal_id, None, LIST_CACHE_TTL,
        lambda: call_backend(ctx, "GET", "/v1/projects", params={"limit": 100, "offset": 0}),
    )
    projects = data.get("data") if isinstance(data.get("data"), list) else []
    projects = projects or []

    if "error" in data and not projects:
        body = [
            ui.Header(text="Article Writer", level=4),
            ui.Alert(message=data["error"], type="error"),
        ]
    elif not projects:
        body = [
            ui.Header(text="Article Writer", level=4),
            ui.Text(content="No projects yet — create your first one below.", variant="caption"),
        ]
    else:
        active = next((p for p in projects if p["id"] == active_project_id), None)
        others = [p for p in projects if p["id"] != active_project_id]
        body = [ui.Header(text="Article Writer", level=4)]
        if active:
            body.append(_active_project_detail(active))
            if others:
                body.append(ui.Divider())
        if others:
            # ListItem must live inside a List — a bare ListItem as a direct
            # Stack child is what made the whole sidebar vanish after the
            # split-view change (this exact bug, live 2026-07-14).
            body.append(ui.List(items=[_project_list_item(p) for p in others]))

    new_project_form = ui.Form(
        action="create_project",
        submit_label="+ New project",
        children=[
            ui.Input(param_name="name", placeholder="Project name (e.g. site name)"),
            ui.Input(param_name="site_url", placeholder="Site URL (optional)"),
            ui.TagInput(param_name="keywords", placeholder="Target keywords (optional)"),
        ],
    )

    root = ui.Stack(children=[
        *body,
        ui.Divider(),
        new_project_form,
    ])
    # Claim the center slot on first load — without this, clicks routed to
    # __panel__workspace from here would open in "right" instead of "center".
    root.props["auto_action"] = ui.Call("__panel__workspace").to_dict()
    return root
