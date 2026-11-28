"""Tests for sidebar panel components in article-writer-extension."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pytest
from imperal_sdk import ui
import panels_side


def test_active_project_detail_has_delete_button():
    """Verify that the active project card contains a delete project button in its footer."""
    project = {
        "id": "proj-123",
        "name": "Test Project",
        "site_url": "https://example.com",
        "description": "Test site description",
        "keywords": ["seo", "marketing"],
        "brand_voice": "Friendly",
    }
    card = panels_side._active_project_detail(project)
    card_dict = card.to_dict()
    assert card_dict["type"] == "Card"

    footer = card_dict["props"].get("footer")
    assert footer is not None, "Active project card must have a footer with delete button"

    btn_props = footer["props"]
    assert btn_props.get("label") == "Delete project"
    assert btn_props.get("variant") == "danger"
    assert btn_props.get("size") == "sm"
    assert btn_props.get("icon") == "Trash2"
    assert btn_props.get("on_click") == {
        "action": "call",
        "function": "delete_project",
        "params": {"project_id": "proj-123"},
    }


def test_active_project_detail_brand_voice_not_rendered_as_badge():
    """Verify that brand_voice is rendered as clean Text and not an oval Badge."""
    project = {
        "id": "proj-123",
        "name": "Test Project",
        "brand_voice": "Friendly and authoritative",
    }
    card = panels_side._active_project_detail(project)
    card_dict = card.to_dict()
    content = card_dict["props"]["content"]

    def _find_badges(node):
        found = []
        if isinstance(node, dict):
            if node.get("type") == "Badge":
                found.append(node)
            for child in node.get("children", []):
                found.extend(_find_badges(child))
            for child in node.get("props", {}).get("children", []):
                found.extend(_find_badges(child))
        return found

    badges = _find_badges(content)
    badge_labels = [b["props"].get("label", "") for b in badges]
    for lbl in badge_labels:
        assert not lbl.startswith("Voice:")
        assert "Friendly and authoritative" not in lbl
