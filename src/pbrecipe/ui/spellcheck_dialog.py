# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Spell- and grammar-checking dialog via Grammalecte or LanguageTool."""

from __future__ import annotations

import importlib
import importlib.metadata
import logging
import re
from html import escape, unescape

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QApplication,
    QDialog,
    QDialogButtonBox,
    QMessageBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from pbrecipe.markers import REF_RE, ref_text
from pbrecipe.ui.dialogs._geometry_mixin import GeometryMixin

_log = logging.getLogger(__name__)

_MARKER_RE = re.compile(r"\[(IMG|TECH|RECIPE):[^\]]+\]", re.IGNORECASE)
_BLOCK_TAG_RE = re.compile(r"</?(p|br|div|li|h[1-6]|tr|td|th)[^>]*>", re.IGNORECASE)
_TAG_RE = re.compile(r"<[^>]+>")
_STYLE_RE = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)
_MULTI_NL_RE = re.compile(r"\n{3,}")
_EMPTY_COMMA_RE = re.compile(r",\s*,|\[\s*,|,\s*\]")


def _patch_pygrammalecte() -> None:
    """Patch pygrammalecte bugs:
    1. Empty paragraphs produce invalid JSON arrays (bEmptyIfNoErrors=True).
    2. Spelling suggestions are disabled (bSpellSugg=False hard-coded).
    """
    try:
        import json as _json

        import pygrammalecte.pygrammalecte as _pg

        def _fixed(json_str: str):
            # Strip grammalecte comment lines (grammalecte 1.12+ adds # lines)
            cleaned = "\n".join(
                line for line in json_str.splitlines() if not line.startswith("#")
            )
            # Fix empty array elements produced when some paragraphs have no errors:
            # getParagraphErrorsAsJSON(bEmptyIfNoErrors=True) returns "" for
            # error-free paragraphs; joining with ",\n" then yields invalid JSON.
            # Each re.sub pass removes one "layer" of consecutive empty elements,
            # so loop until the string is stable (handles N consecutive empties).
            while True:
                prev = cleaned
                cleaned = re.sub(r",\s*,", ",", cleaned)  # collapse ,,
                cleaned = re.sub(r"\[\s*,", "[", cleaned)  # remove leading ,
                cleaned = re.sub(r",\s*\]", "]", cleaned)  # remove trailing ,
                if cleaned == prev:
                    break
            warnings = _json.loads(cleaned)
            for warning in warnings["data"]:
                lineno = int(warning["iParagraph"])
                messages = []
                for error in warning["lGrammarErrors"]:
                    messages.append(
                        _pg.GrammalecteGrammarMessage.from_dict(lineno, error)
                    )
                for error in warning["lSpellingErrors"]:
                    msg = _pg.GrammalecteSpellingMessage.from_dict(lineno, error)
                    msg.suggestions = error.get("aSuggestions", [])
                    messages.append(msg)
                yield from sorted(messages)

        _pg._convert_to_messages = _fixed

        # Enable spelling suggestions (bSpellSugg is False in the original)
        def _run_with_suggestions(filepath: str) -> str:  # pragma: no cover
            import grammalecte as _gc
            from grammalecte.grammalecte_cli import generateParagraphFromFile

            warnings_list = []
            oGC = _gc.GrammarChecker("fr")  # noqa: N806
            oGC.gce.setOptions({"html": True, "latex": True, "apos": False})
            for i, sText, lLineSet in generateParagraphFromFile(filepath, False):  # noqa: N806
                sText = oGC.getParagraphErrorsAsJSON(  # noqa: N806
                    i,
                    sText,
                    bContext=False,
                    bEmptyIfNoErrors=True,
                    bSpellSugg=True,
                    bReturnText=False,
                    lLineSet=lLineSet,
                )
                warnings_list.append(sText)
            warnings = ",\n".join(warnings_list)
            return f'{{"data": [\n{warnings}\n]}}'

        _pg._run_grammalecte = _run_with_suggestions
    except Exception:  # noqa: BLE001
        pass


def _html_to_plain(html: str) -> str:
    """Convert Qt rich-text HTML to plain text for spell-checkers."""
    text = _STYLE_RE.sub("", html)
    text = _BLOCK_TAG_RE.sub("\n", text)
    text = _TAG_RE.sub("", text)
    text = unescape(text)
    text = _MULTI_NL_RE.sub("\n\n", text)
    return text.strip()


def _resolve_markers(text: str, title_map: dict[str, str] | None) -> str:
    """Remplace [RECIPE:…]/[TECH:…] par le texte affiché ; supprime [IMG:...].

    Le texte affiché est celui du marqueur, sinon le titre de la référence.
    """
    titles = title_map or {}

    def _replace(m: re.Match) -> str:
        return ref_text(m) or titles.get(f"{m[1]}:{m[2]}".upper(), "")

    return _MARKER_RE.sub("", REF_RE.sub(_replace, text))


_lt_tool = None  # lazy singleton LanguageTool
_lt_tool_url: str | None = None  # URL used to create _lt_tool (None = public API)
_spellcheck_dialog: SpellCheckDialog | None = None  # non-modal singleton


# ──────────────────────────────────────────────────────────────────────────────
# Détection des correcteurs disponibles


def grammalecte_info() -> tuple[bool, str]:  # pragma: no cover
    """Retourne (disponible, version_ou_erreur).

    La version retournée est celle de grammalecte embarqué (ex. 2.1.1),
    pas celle du wrapper pygrammalecte.

    Exclu de la couverture : exécute le moteur Grammalecte complet, dont
    chaque ligne interne est tracée par coverage (~35 s). Les tests mockent
    cette fonction ; cf. test_main_window / test_misc_dialogs.
    """
    try:
        importlib.invalidate_caches()
        import pygrammalecte  # noqa: F401
        from pygrammalecte import grammalecte_text

        _patch_pygrammalecte()
        list(grammalecte_text("Test."))
        try:
            import grammalecte.fr as _gfr

            version = str(_gfr.version)
        except Exception:  # noqa: BLE001
            version = "?"
        return True, version
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


def language_tool_info() -> tuple[bool, str]:
    """Retourne (disponible, version_ou_erreur)."""
    try:
        import language_tool_python  # noqa: F401

        try:
            version = importlib.metadata.version("language-tool-python")
        except importlib.metadata.PackageNotFoundError:
            version = "?"
        return True, version
    except Exception as exc:  # noqa: BLE001
        return False, str(exc)


# ──────────────────────────────────────────────────────────────────────────────
# Point d'entrée public


def any_checker_enabled(app_config) -> bool:  # type: ignore[no-untyped-def]
    """Retourne True si au moins un correcteur est activé dans la configuration."""
    return bool(app_config.grammalecte_enabled or app_config.languagetool_enabled)


def reset_lt_tool() -> None:
    """Réinitialise le singleton LanguageTool (à appeler après changement d'URL)."""
    global _lt_tool, _lt_tool_url  # noqa: PLW0603
    _lt_tool = None
    _lt_tool_url = None


def close_spellcheck() -> None:
    """Ferme la fenêtre de vérification orthographique si elle est ouverte."""
    global _spellcheck_dialog
    if _spellcheck_dialog is not None:
        _spellcheck_dialog.close()
        _spellcheck_dialog = None


def run_spellcheck(
    sections: list[tuple[str, str]],
    parent: QWidget | None = None,
    title_map: dict[str, str] | None = None,
) -> None:
    """Ouvre (ou met à jour) la fenêtre de vérification orthographique non modale."""
    global _spellcheck_dialog

    from pbrecipe.config.app_config import AppConfig

    app_config = AppConfig.load()

    use_grammalecte = app_config.grammalecte_enabled
    use_languagetool = app_config.languagetool_enabled
    gram_ok, _ = grammalecte_info() if use_grammalecte else (False, "")
    lt_ok, _ = language_tool_info() if use_languagetool else (False, "")

    if use_grammalecte and gram_ok:
        engine = "grammalecte"
    elif use_languagetool and lt_ok:
        engine = "languagetool"
    else:
        _no_checker_warning(parent, use_grammalecte, use_languagetool)
        return

    if _spellcheck_dialog is not None and _spellcheck_dialog.isVisible():
        _spellcheck_dialog.update_check(sections, engine, title_map)
        _spellcheck_dialog.raise_()
    else:
        # Parent=None : fenêtre indépendante dont la durée de vie n'est pas
        # liée à la fenêtre appelante (évite un crash si l'appelant est détruit)
        _spellcheck_dialog = SpellCheckDialog(sections, engine, title_map=title_map)
        _spellcheck_dialog.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        _spellcheck_dialog.show()


def _no_checker_warning(
    parent: QWidget | None,
    grammalecte_preferred: bool,
    languagetool_enabled: bool = False,
) -> None:
    if not grammalecte_preferred and not languagetool_enabled:
        msg = (
            "Aucun correcteur orthographique n'est activé.\n\n"
            "Activez Grammalecte ou LanguageTool dans les Préférences."
        )
    elif grammalecte_preferred and languagetool_enabled:
        msg = (
            "Ni Grammalecte ni LanguageTool ne sont disponibles.\n\n"
            "• Grammalecte : pip install pygrammalecte\n"
            "• LanguageTool : pip install language-tool-python\n"
            "  (le module Python doit être installé ; le serveur peut être\n"
            "   l'API publique ou un serveur auto-hébergé)"
        )
    elif grammalecte_preferred:
        msg = (
            "Grammalecte n'est pas installé.\n\n"
            "Pour l'installer :\n"
            "    pip install pygrammalecte\n\n"
            "Vous pouvez aussi activer LanguageTool dans les Préférences."
        )
    else:
        msg = (
            "Le module « language-tool-python » n'est pas installé.\n\n"
            "Pour l'installer :\n"
            "    pip install language-tool-python\n\n"
            "Vous pouvez aussi activer Grammalecte dans les Préférences."
        )
    QMessageBox.warning(parent, "Aucun correcteur disponible", msg)


# ──────────────────────────────────────────────────────────────────────────────
# Dialogue de résultats


class SpellCheckDialog(GeometryMixin, QDialog):
    def __init__(
        self,
        sections: list[tuple[str, str]],
        engine: str,
        parent: QWidget | None = None,
        title_map: dict[str, str] | None = None,
    ) -> None:
        super().__init__(parent)
        self._sections = sections
        self._engine = engine
        self._title_map = title_map
        engine_label = "Grammalecte" if engine == "grammalecte" else "LanguageTool"
        self.setWindowTitle(
            f"Vérification orthographique et grammaticale — {engine_label}"
        )
        self.setMinimumSize(700, 500)
        self._setup_ui()
        self._init_geometry("spellcheck_dialog")
        self._run_check()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        self._browser = QTextBrowser()
        self._browser.setHtml("<p><i>Vérification en cours…</i></p>")
        root.addWidget(self._browser)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def update_check(
        self,
        sections: list[tuple[str, str]],
        engine: str,
        title_map: dict[str, str] | None = None,
    ) -> None:
        """Met à jour le contenu sans ouvrir une nouvelle fenêtre."""
        self._sections = sections
        self._engine = engine
        self._title_map = title_map
        engine_label = "Grammalecte" if engine == "grammalecte" else "LanguageTool"
        self.setWindowTitle(
            f"Vérification orthographique et grammaticale — {engine_label}"
        )
        self._run_check()

    def _run_check(self) -> None:
        self._browser.setHtml("<p><i>Vérification en cours…</i></p>")
        QApplication.processEvents()
        QApplication.setOverrideCursor(Qt.CursorShape.WaitCursor)
        try:
            if self._engine == "grammalecte":
                html = self._build_report_grammalecte()
            else:
                html = self._build_report_languagetool()
        finally:
            QApplication.restoreOverrideCursor()
        self._browser.setHtml(html)

    # ------------------------------------------------------------------
    # Grammalecte

    def _build_report_grammalecte(self) -> str:
        from pygrammalecte import (
            GrammalecteGrammarMessage,
            GrammalecteSpellingMessage,
            grammalecte_text,
        )

        parts: list[str] = []
        any_text = False

        for label, text in self._sections:
            clean = _html_to_plain(_resolve_markers(text, self._title_map))
            if not clean:
                continue
            any_text = True
            _log.debug("Grammalecte — section «%s» :\n%s", label, clean)
            matches = list(grammalecte_text(clean))
            parts.append(f"<h3>{escape(label)}</h3>")
            if not matches:
                parts.append("<p><i>Aucun problème détecté.</i></p>")
                continue
            lines = clean.split("\n")
            for m in matches:
                line_text = lines[m.line - 1] if 1 <= m.line <= len(lines) else ""
                if isinstance(m, GrammalecteGrammarMessage):
                    error_text = line_text[m.start : m.end]
                    message = m.message
                    suggestions = list(m.suggestions)
                elif isinstance(m, GrammalecteSpellingMessage):
                    error_text = m.word
                    message = m.message
                    suggestions = list(getattr(m, "suggestions", []))
                else:
                    continue
                ctx = _build_context(line_text, m.start, len(error_text))
                sugg_html = (
                    ", ".join(f"<i>{escape(s)}</i>" for s in suggestions[:5])
                    or "<i>(aucune suggestion)</i>"
                )
                parts.append(_format_match(message, ctx, sugg_html, m.line))

        if not any_text:
            return "<p><i>Aucun texte à vérifier.</i></p>"
        return "".join(parts)

    # ------------------------------------------------------------------
    # LanguageTool

    def _build_report_languagetool(self) -> str:
        global _lt_tool, _lt_tool_url  # noqa: PLW0603
        import language_tool_python

        from pbrecipe.config.app_config import AppConfig

        cfg = AppConfig.load()
        url = cfg.languagetool_url.strip() or "https://api.languagetool.org"
        ignored = {w.casefold() for w in cfg.languagetool_ignored_words}
        if _lt_tool is None or _lt_tool_url != url:
            try:
                _lt_tool = language_tool_python.LanguageTool("fr", remote_server=url)
                _lt_tool_url = url
            except Exception as exc:  # noqa: BLE001
                _lt_tool = None
                _lt_tool_url = None
                _log.warning("LanguageTool — connexion impossible (%s) : %s", url, exc)
                return _lt_connection_error(url, exc)
        _lt_tool.disabled_rules = set(cfg.languagetool_disabled_rules)

        parts: list[str] = []
        any_text = False

        for label, text in self._sections:
            clean = _html_to_plain(_resolve_markers(text, self._title_map))
            if not clean:
                continue
            any_text = True
            try:
                matches = _lt_tool.check(clean)
            except Exception as exc:  # noqa: BLE001
                _lt_tool = None
                _lt_tool_url = None
                _log.warning("LanguageTool — erreur lors de la vérification : %s", exc)
                return _lt_connection_error(url, exc)
            matches = [
                m
                for m in matches
                if clean[m.offset : m.offset + m.error_length].casefold() not in ignored
            ]
            parts.append(f"<h3>{escape(label)}</h3>")
            if not matches:
                parts.append("<p><i>Aucun problème détecté.</i></p>")
                continue
            for m in matches:
                lineno = clean[: m.offset].count("\n") + 1
                ctx = _build_context(clean, m.offset, m.error_length)
                sugg_html = (
                    ", ".join(f"<i>{escape(r)}</i>" for r in m.replacements[:5])
                    or "<i>(aucune suggestion)</i>"
                )
                rule_id = getattr(m, "rule_id", "") or ""
                parts.append(_format_match(m.message, ctx, sugg_html, lineno, rule_id))

        if not any_text:
            return "<p><i>Aucun texte à vérifier.</i></p>"
        return "".join(parts)


# ──────────────────────────────────────────────────────────────────────────────
# Helpers


def _lt_connection_error(url: str, exc: Exception) -> str:
    is_public = "languagetool.org" in url
    if is_public:
        hint = (
            "Vérifiez votre connexion internet ou réessayez plus tard.<br/>"
            "En cas de dépassement du quota, attendez quelques minutes."
        )
    else:
        hint = (
            f"Vérifiez que le serveur est démarré et accessible à l'adresse&nbsp;:"
            f"<br/><tt>{escape(url)}</tt><br/>"
            "Exemple pour un serveur local Docker&nbsp;:<br/>"
            "<tt>docker run -p 8010:8010 erikvl87/languagetool</tt>"
        )
    return (
        '<div style="padding:10px;background:#fff3cd;border-left:4px solid #e6a817;">'
        "<b>Impossible de contacter le serveur LanguageTool.</b><br/><br/>"
        f"{hint}<br/><br/>"
        f'<span style="color:#888;font-size:0.85em">{escape(str(exc))}</span>'
        "</div>"
    )


def _build_context(text: str, offset: int, length: int) -> str:
    ctx_start = max(0, offset - 40)
    ctx_end = min(len(text), offset + length + 40)
    return (
        ("…" if ctx_start > 0 else "")
        + escape(text[ctx_start:offset])
        + f"<u><b>{escape(text[offset : offset + length])}</b></u>"
        + escape(text[offset + length : ctx_end])
        + ("…" if ctx_end < len(text) else "")
    )


def _format_match(
    message: str, ctx: str, sugg_html: str, lineno: int = 0, rule_id: str = ""
) -> str:
    line_html = (
        f'<span style="color:#888;font-size:0.85em">ligne&nbsp;{lineno}</span> — '
        if lineno > 0
        else ""
    )
    rule_html = (
        f'<br/><span style="color:#888;font-size:0.85em">'
        f"règle&nbsp;: <tt>{escape(rule_id)}</tt></span>"
        if rule_id
        else ""
    )
    return (
        '<div style="margin-bottom:10px;padding:8px;'
        'background:#fff8f8;border-left:3px solid #cc4444;">'
        f"{line_html}<b>{escape(message)}</b><br/>"
        f'<code style="font-size:0.95em">{ctx}</code><br/>'
        f"Suggestion(s) : {sugg_html}"
        f"{rule_html}"
        "</div>"
    )
