# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Rich HTML editor with internal-reference support (recipes, images, techniques)."""

from __future__ import annotations

import re
import xml.dom.minidom
from collections.abc import Callable
from html import escape

from PySide6.QtCore import Qt, Signal
from PySide6.QtGui import (
    QAction,
    QFont,
    QPixmap,
    QTextBlockFormat,
    QTextCharFormat,
    QTextCursor,
)
from PySide6.QtWidgets import (
    QCheckBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QTextEdit,
    QToolBar,
    QVBoxLayout,
    QWidget,
)

from pbrecipe.markers import make_ref

# ---------------------------------------------------------------------------
# Headings
# ---------------------------------------------------------------------------

# Tailles de police (pt) pour chaque niveau de titre dans l'éditeur.
_HEADING_SIZES: dict[int, int] = {1: 20, 2: 16, 3: 14, 4: 12}

# Feuille de style appliquée au QTextDocument pour que setHtml() rende les
# titres correctement lorsque le contenu nettoyé est rechargé.
_EDITOR_CSS = "p { margin: 0.5em 0; } " + " ".join(
    f"h{lvl} {{ font-size: {pt}pt; font-weight: bold; margin: 4px 0; }}"
    for lvl, pt in _HEADING_SIZES.items()
)

# ---------------------------------------------------------------------------
# HTML cleaning
# ---------------------------------------------------------------------------

_BODY_RE = re.compile(r"<body\b[^>]*>(.*?)</body>", re.DOTALL | re.IGNORECASE)

# Removes insignificant whitespace (including newlines) between block-level tags.
# Qt's HTML parser creates spurious empty paragraphs from these newlines.
_INTER_BLOCK_WS_RE = re.compile(
    r"(</?(?:p|h[1-6]|ul|ol|li|div|blockquote)(?:\s[^>]*)?>)\s+(?=<)",
    re.IGNORECASE,
)

# Matches an innermost <span> (content contains no other <span> tags).
_SPAN_RE = re.compile(
    r"<span\b([^>]*)>((?:[^<]|<(?!/?span\b))*)</span>",
    re.DOTALL | re.IGNORECASE,
)

# Matches any remaining style="…" attribute on any element.
_STYLE_ATTR_RE = re.compile(r'\s+style="[^"]*"', re.IGNORECASE)


def _style_flags(style: str) -> tuple[bool, bool, bool]:
    """Return (bold, italic, underline) from a CSS style string."""
    bold = bool(re.search(r"font-weight\s*:\s*(bold|[5-9]\d\d)", style, re.I))
    italic = bool(re.search(r"font-style\s*:\s*italic", style, re.I))
    underline = bool(re.search(r"text-decoration[^;]*underline", style, re.I))
    return bold, italic, underline


def _replace_span(m: re.Match) -> str:
    attrs, content = m.group(1), m.group(2)
    style_m = re.search(r'\bstyle="([^"]*)"', attrs, re.I)
    if not style_m:
        return content  # bare span → simple unwrap
    bold, italic, underline = _style_flags(style_m.group(1))
    result = content
    if underline:
        result = f"<u>{result}</u>"
    if italic:
        result = f"<i>{result}</i>"
    if bold:
        result = f"<b>{result}</b>"
    return result


def _clean_html(raw: str) -> str:
    """Nettoie le HTML verbeux de QTextEdit pour ne garder que l'essentiel.

    - Extrait uniquement le contenu entre <body> et </body>.
    - Convertit les spans avec font-weight/font-style/text-decoration
      en balises sémantiques <b>/<i>/<u>.
    - Supprime tous les attributs style= résiduels (marges Qt, etc.).
    """
    if not raw:
        return ""
    m = _BODY_RE.search(raw)
    html = m.group(1).strip() if m else raw

    # Convertit les spans stylisés de l'intérieur vers l'extérieur.
    for _ in range(10):
        new_html = _SPAN_RE.sub(_replace_span, html)
        if new_html == html:
            break
        html = new_html

    # Supprime tous les style="…" résiduels (body, p, li, ul, ol…).
    html = _STYLE_ATTR_RE.sub("", html)

    # Supprime le <b> redondant que Qt ajoute à l'intérieur des balises de titre
    # (le gras y est déjà implicite).
    html = re.sub(
        r"(<h[1-4][^>]*>)\s*<b>(.*?)</b>\s*(</h[1-4]>)",
        r"\1\2\3",
        html,
        flags=re.DOTALL | re.IGNORECASE,
    )

    # Supprime les espaces/sauts de ligne entre balises de bloc pour éviter que
    # Qt ne crée des paragraphes vides au rechargement.
    html = _INTER_BLOCK_WS_RE.sub(r"\1", html)

    return html


def _pretty_html(html: str) -> str:
    """Indente le HTML avec minidom ; retourne le HTML brut en cas d'erreur."""
    # Qt écrit les espaces insécables comme \xa0 (U+00A0) dans toHtml().
    # On les normalise en &nbsp; pour que QPlainTextEdit ne les perde pas
    # (toPlainText() convertit \xa0 en espace ordinaire).
    html = html.replace("\xa0", "&nbsp;")
    try:
        dom = xml.dom.minidom.parseString(f"<root>{html}</root>")
        pretty = dom.toprettyxml(indent="  ")
        # Supprime la déclaration XML et le <root> englobant
        lines = pretty.splitlines()[2:-1]  # saute <?xml …?> et <root>, retire </root>
        # Dédente d'un niveau (minidom indente <root> à 0, son contenu à 1)
        result = "\n".join(
            line[2:] if line.startswith("  ") else line for line in lines
        )
        return result.strip()
    except Exception:  # noqa: BLE001
        return html


class _HtmlSourceDialog(QDialog):
    """Dialogue d'édition directe du HTML brut."""

    def __init__(self, html: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Éditer le HTML source")
        self.setMinimumSize(640, 480)
        self._html = html
        self._setup_ui(html)

    def _setup_ui(self, html: str) -> None:
        root = QVBoxLayout(self)

        self._editor = QPlainTextEdit()
        self._editor.setPlainText(html)
        font = QFont("Monospace")
        font.setStyleHint(QFont.StyleHint.TypeWriter)
        self._editor.setFont(font)
        root.addWidget(self._editor)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _accept(self) -> None:
        self._html = self._editor.toPlainText()
        self.accept()

    @property
    def html(self) -> str:
        return self._html


class _LinkDialog(QDialog):
    """Dialogue de saisie d'un lien HTML externe (URL + texte affiché)."""

    def __init__(self, selected_text: str = "", parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Insérer un lien")
        self.setMinimumWidth(420)
        self._url = ""
        self._text = ""
        self._setup_ui(selected_text)

    def _setup_ui(self, selected_text: str) -> None:
        root = QVBoxLayout(self)
        form = QFormLayout()

        self._url_edit = QLineEdit()
        self._url_edit.setPlaceholderText("https://…")
        form.addRow("URL :", self._url_edit)

        self._text_edit = QLineEdit(selected_text)
        self._text_edit.setPlaceholderText("Texte affiché (vide = URL)")
        form.addRow("Texte :", self._text_edit)

        root.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _accept(self) -> None:
        url = self._url_edit.text().strip()
        if not url:
            return
        self._url = url
        self._text = self._text_edit.text().strip() or url
        self.accept()

    @property
    def url(self) -> str:
        return self._url

    @property
    def text(self) -> str:
        return self._text


class _RefPickerDialog(QDialog):
    """Sélection d'une référence (code + libellé) et de son texte affiché."""

    def __init__(
        self,
        title: str,
        items: list[tuple[str, str]],
        parent: QWidget | None = None,
        shown_text: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle(title)
        self._initial_text = shown_text
        self.setMinimumSize(420, 320)
        self._all_items = items
        self._selected_code: str | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)

        self._filter = QLineEdit()
        self._filter.setPlaceholderText("Filtrer…")
        self._filter.textChanged.connect(self._apply_filter)
        layout.addWidget(self._filter)

        self._list = QListWidget()
        self._list.itemDoubleClicked.connect(self._accept_item)
        layout.addWidget(self._list)

        self._populate(self._all_items)

        form = QFormLayout()
        self._text_edit = QLineEdit(self._initial_text)
        self._text_edit.setPlaceholderText("Facultatif (vide = nom ou titre)")
        form.addRow("Texte affiché :", self._text_edit)
        layout.addLayout(form)

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept_selection)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _populate(self, items: list[tuple[str, str]]) -> None:
        self._list.clear()
        for code, label in items:
            text = f"{code} — {label}" if label else code
            item = QListWidgetItem(text)
            item.setData(0x0100, code)
            self._list.addItem(item)
        if self._list.count():
            self._list.setCurrentRow(0)

    def _apply_filter(self, text: str) -> None:
        low = text.lower()
        self._populate(
            [
                (code, label)
                for code, label in self._all_items
                if low in code.lower() or low in label.lower()
            ]
        )

    def _accept_item(self, item: QListWidgetItem) -> None:
        self._selected_code = item.data(0x0100)
        self.accept()

    def _accept_selection(self) -> None:
        item = self._list.currentItem()
        if item:
            self._selected_code = item.data(0x0100)
            self.accept()

    @property
    def selected_code(self) -> str | None:
        return self._selected_code

    @property
    def shown_text(self) -> str:
        return self._text_edit.text().strip()


class _ImgPickerDialog(QDialog):
    """Dialogue de sélection d'une image : liste filtrée + prévisualisation.

    items         : liste de (recipe_code, img_code, data)
    current_recipe: code de la recette courante (pour le filtre)
    show_filter   : si True, affiche une case "Recette courante uniquement"
    """

    _PREVIEW_SIZE = 240

    def __init__(
        self,
        items: list[tuple[str, str]],
        fetch_data: Callable[[str, str], bytes] | None = None,
        current_recipe: str = "",
        show_filter: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Sélectionner une image")
        self.setMinimumSize(580, 360)
        self._all_items = items
        self._fetch_data = fetch_data
        self._current_recipe = current_recipe.upper()
        self._show_filter = show_filter
        self._selected_recipe_code: str | None = None
        self._selected_img_code: str | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)

        content = QHBoxLayout()

        left = QVBoxLayout()

        if self._show_filter:
            self._filter_cb = QCheckBox("Recette courante uniquement")
            self._filter_cb.setChecked(True)
            self._filter_cb.toggled.connect(self._apply_filter)
            left.addWidget(self._filter_cb)

        self._filter = QLineEdit()
        self._filter.setPlaceholderText("Filtrer…")
        self._filter.textChanged.connect(self._apply_filter)
        left.addWidget(self._filter)

        self._list = QListWidget()
        self._list.currentItemChanged.connect(self._on_selection_changed)
        self._list.itemDoubleClicked.connect(self._accept_item)
        left.addWidget(self._list)
        content.addLayout(left, 1)

        self._preview = QLabel()
        self._preview.setFixedSize(self._PREVIEW_SIZE, self._PREVIEW_SIZE)
        self._preview.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self._preview.setFrameShape(QFrame.Shape.StyledPanel)
        content.addWidget(self._preview)

        root.addLayout(content)

        self._apply_filter()

        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        buttons.accepted.connect(self._accept_selection)
        buttons.rejected.connect(self.reject)
        root.addWidget(buttons)

    def _visible_items(self) -> list[tuple[str, str]]:
        """Return items visible selon le filtre recette courante (si activé)."""
        items = self._all_items
        if self._show_filter and self._filter_cb.isChecked():
            items = [i for i in items if i[0].upper() == self._current_recipe]
        return items

    def _populate(self, items: list[tuple[str, str]]) -> None:
        self._list.clear()
        current_only = self._show_filter and self._filter_cb.isChecked()
        for recipe_code, img_code in items:
            label = img_code if current_only else f"{recipe_code} / {img_code}"
            item = QListWidgetItem(label)
            item.setData(0x0100, (recipe_code, img_code))
            self._list.addItem(item)
        if self._list.count():
            self._list.setCurrentRow(0)

    def _apply_filter(self) -> None:
        text = self._filter.text().lower()
        visible = self._visible_items()
        if text:
            visible = [
                i for i in visible if text in i[0].lower() or text in i[1].lower()
            ]
        self._populate(visible)

    def _on_selection_changed(self, current: QListWidgetItem | None, _prev) -> None:
        if current is None:
            self._preview.clear()
            return
        recipe_code, img_code = current.data(0x0100)
        data = self._fetch_data(recipe_code, img_code) if self._fetch_data else b""
        if data:
            pix = QPixmap()
            pix.loadFromData(data)
            self._preview.setPixmap(
                pix.scaled(
                    self._PREVIEW_SIZE,
                    self._PREVIEW_SIZE,
                    Qt.AspectRatioMode.KeepAspectRatio,
                    Qt.TransformationMode.SmoothTransformation,
                )
            )
        else:
            self._preview.clear()

    def _accept_item(self, item: QListWidgetItem) -> None:
        recipe_code, img_code = item.data(0x0100)
        self._selected_recipe_code = recipe_code
        self._selected_img_code = img_code
        self.accept()

    def _accept_selection(self) -> None:
        item = self._list.currentItem()
        if item:
            recipe_code, img_code = item.data(0x0100)
            self._selected_recipe_code = recipe_code
            self._selected_img_code = img_code
            self.accept()

    @property
    def selected_recipe_code(self) -> str | None:
        return self._selected_recipe_code

    @property
    def selected_img_code(self) -> str | None:
        return self._selected_img_code


class HtmlEditor(QWidget):
    """Minimal WYSIWYG HTML editor with special-marker insertion.

    Special markers stored in the HTML content:
      [RECIPE:CODE]            — link to another recipe
      [RECIPE:CODE:TEXT]       — same, showing TEXT instead of the recipe name
      [IMG:RECIPE_CODE:CODE]   — inline image (hover preview on the web)
      [TECH:CODE]              — inline technique reference
      [TECH:CODE:TEXT]         — same, showing TEXT instead of the title
    """

    changed = Signal()

    def __init__(
        self,
        current_recipe_mode: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._current_recipe_mode = current_recipe_mode
        self._current_recipe_code: str = ""
        self._recipes: list[tuple[str, str]] = []
        self._images: list[tuple[str, str]] = []
        self._techniques: list[tuple[str, str]] = []
        self._image_fetcher: Callable[[str, str], bytes] | None = None
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        toolbar = QToolBar()
        toolbar.setIconSize(toolbar.iconSize() * 0.8)

        def _fmt_action(label: str, fmt_fn, tooltip: str = "") -> None:
            act = QAction(label, self)
            if tooltip:
                act.setToolTip(tooltip)
            act.triggered.connect(fmt_fn)
            toolbar.addAction(act)

        _fmt_action("G", self._bold, "Gras")
        _fmt_action("I", self._italic, "Italique")
        _fmt_action("U", self._underline, "Souligné")
        toolbar.addSeparator()
        for lvl in (1, 2, 3, 4):
            _fmt_action(
                f"H{lvl}",
                lambda _checked, lv=lvl: self._heading(lv),
                f"Titre de niveau {lvl}",
            )
        toolbar.addSeparator()
        _fmt_action("• Liste", self._bullet_list, "Liste à puces")
        _fmt_action("1. Liste", self._numbered_list, "Liste numérotée")
        toolbar.addSeparator()
        _fmt_action("[LIEN]", self._insert_link, "Insérer un lien hypertexte")
        _fmt_action(
            "[RECETTE]",
            self._insert_recipe_marker,
            "Insérer un lien vers une autre recette",
        )
        _fmt_action("[IMG]", self._insert_img_marker, "Insérer une image")
        _fmt_action(
            "[TECH]",
            self._insert_tech_marker,
            "Insérer une référence de technique",
        )
        toolbar.addSeparator()
        _fmt_action("</>", self._edit_html_source, "Éditer le HTML source")

        layout.addWidget(toolbar)

        self._edit = QTextEdit()
        self._edit.setAcceptRichText(True)
        self._edit.document().setDefaultStyleSheet(_EDITOR_CSS)
        self._edit.textChanged.connect(self.changed)
        layout.addWidget(self._edit)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def set_html(self, html: str) -> None:
        # When html is empty, provide a bare <p> so that the CSS parser creates
        # a block with the correct margin; new paragraphs typed by the user then
        # inherit that block format.  get_html() already returns "" for
        # content with no visible text, so this sentinel is never persisted.
        if not html:
            html = "<p></p>"
        html = _INTER_BLOCK_WS_RE.sub(r"\1", html)
        # Without this marker Qt creates a U+2028 line-separator block for
        # <p><br /></p>, which renders as two blank lines instead of one.
        html = html.replace(
            "<p><br /></p>",
            '<p style="-qt-paragraph-type:empty;"><br /></p>',
        )
        self._edit.document().setDefaultStyleSheet(_EDITOR_CSS)
        self._edit.setHtml(html)

    def get_html(self) -> str:
        result = _clean_html(self._edit.toHtml())
        # Return "" if there's no actual text content (e.g. single empty <p></p>)
        if not re.sub(r"<[^>]+>", "", result).strip():
            return ""
        return result

    def get_plain_text(self) -> str:
        return self._edit.toPlainText()

    def clear(self) -> None:
        self._edit.clear()

    def set_current_recipe(self, code: str) -> None:
        """Définit le code de la recette courante pour le picker d'images."""
        self._current_recipe_code = code

    def set_references(
        self,
        recipes: list[tuple[str, str]],
        images: list[tuple[str, str]],
        techniques: list[tuple[str, str]],
    ) -> None:
        """Fournit les listes de références disponibles pour les pickers."""
        self._recipes = recipes
        self._images = images
        self._techniques = techniques

    def set_images(self, images: list[tuple[str, str]]) -> None:
        self._images = images

    def set_image_fetcher(self, fetch: Callable[[str, str], bytes]) -> None:
        self._image_fetcher = fetch

    # ------------------------------------------------------------------
    # Formatting
    # ------------------------------------------------------------------

    def _apply_char_format(self, fmt: QTextCharFormat) -> None:
        cursor = self._edit.textCursor()
        cursor.mergeCharFormat(fmt)
        self._edit.mergeCurrentCharFormat(fmt)

    def _bold(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontWeight(
            QFont.Weight.Normal
            if self._edit.currentCharFormat().fontWeight() == QFont.Weight.Bold
            else QFont.Weight.Bold
        )
        self._apply_char_format(fmt)

    def _italic(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontItalic(not self._edit.currentCharFormat().fontItalic())
        self._apply_char_format(fmt)

    def _underline(self) -> None:
        fmt = QTextCharFormat()
        fmt.setFontUnderline(not self._edit.currentCharFormat().fontUnderline())
        self._apply_char_format(fmt)

    def _heading(self, level: int) -> None:
        cursor = self._edit.textCursor()
        new_level = 0 if cursor.blockFormat().headingLevel() == level else level

        # Niveau de bloc (pour l'export HTML correct).
        block_fmt = QTextBlockFormat()
        block_fmt.setHeadingLevel(new_level)
        cursor.mergeBlockFormat(block_fmt)

        # Format de caractères : Qt ne modifie pas visuellement l'éditeur via
        # setHeadingLevel() seul ; il faut forcer taille + graisse explicitement.
        char_fmt = QTextCharFormat()
        if new_level == 0:
            default_pt = self._edit.document().defaultFont().pointSize()
            char_fmt.setFontPointSize(default_pt if default_pt > 0 else 10)
            char_fmt.setFontWeight(QFont.Weight.Normal)
        else:
            char_fmt.setFontPointSize(_HEADING_SIZES[new_level])
            char_fmt.setFontWeight(QFont.Weight.Bold)

        # Appliquer sur tout le bloc sans déplacer le curseur visible.
        block_cursor = QTextCursor(cursor)
        block_cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        block_cursor.movePosition(
            QTextCursor.MoveOperation.EndOfBlock,
            QTextCursor.MoveMode.KeepAnchor,
        )
        block_cursor.mergeCharFormat(char_fmt)

    def _bullet_list(self) -> None:
        from PySide6.QtGui import QTextListFormat

        cursor = self._edit.textCursor()
        cursor.insertList(QTextListFormat.Style.ListDisc)

    def _numbered_list(self) -> None:
        from PySide6.QtGui import QTextListFormat

        cursor = self._edit.textCursor()
        cursor.insertList(QTextListFormat.Style.ListDecimal)

    # ------------------------------------------------------------------
    # Special markers
    # ------------------------------------------------------------------

    def _insert_marker(self, text: str) -> None:
        self._edit.textCursor().insertText(text)

    def _insert_ref(self, kind: str, title: str, items: list[tuple[str, str]]) -> None:
        """Pick a reference and insert its marker in place of the selection."""
        selected = " ".join(self._edit.textCursor().selectedText().split())
        dlg = _RefPickerDialog(title, items, self, selected)
        if dlg.exec() and dlg.selected_code:
            self._insert_marker(make_ref(kind, dlg.selected_code, dlg.shown_text))

    def _insert_link(self) -> None:
        cursor = self._edit.textCursor()
        selected = cursor.selectedText().replace(" ", " ").strip()
        dlg = _LinkDialog(selected, self)
        if dlg.exec():
            cursor.insertHtml(
                f'<a href="{escape(dlg.url, quote=True)}">{escape(dlg.text)}</a>'
            )

    def _insert_recipe_marker(self) -> None:
        self._insert_ref("RECIPE", "Sélectionner une recette", self._recipes)

    def _insert_img_marker(self) -> None:
        dlg = _ImgPickerDialog(
            self._images,
            fetch_data=self._image_fetcher,
            current_recipe=self._current_recipe_code,
            show_filter=self._current_recipe_mode,
            parent=self,
        )
        if dlg.exec() and dlg.selected_recipe_code and dlg.selected_img_code:
            self._insert_marker(
                f"[IMG:{dlg.selected_recipe_code}:{dlg.selected_img_code}]"
            )

    def _insert_tech_marker(self) -> None:
        self._insert_ref("TECH", "Sélectionner une technique", self._techniques)

    def _edit_html_source(self) -> None:
        dlg = _HtmlSourceDialog(_pretty_html(self.get_html()), self)
        if dlg.exec():
            self.set_html(dlg.html)
