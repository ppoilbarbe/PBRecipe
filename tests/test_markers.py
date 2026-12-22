"""Tests des marqueurs RECIPE/TECH avec texte affiché facultatif."""

from __future__ import annotations

import pytest

from pbrecipe.database.database import Database
from pbrecipe.markers import REF_RE, make_ref, ref_text
from pbrecipe.models import Recipe
from pbrecipe.ui import html_editor as he
from pbrecipe.ui.consistency_dialog import run_check
from pbrecipe.ui.spellcheck_dialog import _resolve_markers


@pytest.mark.parametrize(
    ("marker", "text"),
    [
        ("[RECIPE:A]", ""),
        ("[RECIPE:A:]", ""),
        ("[tech:A: &nbsp;<b></b>]", ""),
        ("[RECIPE:A:un <b>mot</b> : 2]", "un <b>mot</b> : 2"),
    ],
)
def test_ref_text(marker, text):
    assert ref_text(REF_RE.fullmatch(marker)) == text


def test_unclosed_marker_stays_in_its_block():
    assert REF_RE.search("<p>[RECIPE:A:oubli</p><p>suite]</p>") is None


def test_make_ref():
    assert make_ref("RECIPE", "A") == "[RECIPE:A]"
    assert make_ref("TECH", "A", "  ") == "[TECH:A]"
    assert make_ref("TECH", "A", "en [petits]\n dés") == "[TECH:A:en (petits) dés]"


def test_consistency_check_with_text():
    db = Database("sqlite://")
    db.connect()
    db.create_schema()
    text = "[RECIPE:R:ok] [RECIPE:NON:perdu] [TECH:NON:perdue]"
    db.save_recipe(Recipe(code="R", name="R", description=text))
    refs = run_check(db)[0][0].refs
    assert [(r.kind, r.code) for r in refs] == [("RECIPE", "NON"), ("TECH", "NON")]
    db.disconnect()


def test_spellcheck_uses_shown_text():
    text = "[RECIPE:A:la tarte] [recipe:a] [TECH:B] [IMG:A:B]."
    assert _resolve_markers(text, {"RECIPE:A": "Tarte"}) == "la tarte Tarte  ."
    assert _resolve_markers("[RECIPE:A:la tarte] [TECH:B]", None) == "la tarte "


def test_editor_replaces_selection(qtbot, monkeypatch):
    editor = he.HtmlEditor()
    qtbot.addWidget(editor)
    editor.set_references([("A", "Tarte")], [], [("T", "Technique")])
    editor.set_html("<p>crème &amp; lait</p>")
    editor._edit.selectAll()

    def accept(dlg):
        dlg._accept_selection()
        return 1

    monkeypatch.setattr(he._RefPickerDialog, "exec", accept)
    editor._insert_recipe_marker()
    assert editor.get_plain_text() == "[RECIPE:A:crème & lait]"
    assert "[RECIPE:A:crème &amp; lait]" in editor.get_html()
    editor.set_html("")
    editor._insert_tech_marker()
    assert editor.get_plain_text() == "[TECH:T]"
