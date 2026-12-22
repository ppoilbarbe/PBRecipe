# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Banner/logo tab of the content dialog: image, position, size and preview."""

from __future__ import annotations

import re
from collections.abc import Callable
from html import escape
from pathlib import Path

from PySide6.QtCore import QSize, Qt, QUrl
from PySide6.QtGui import QPixmap, QTextDocument
from PySide6.QtWidgets import (
    QComboBox,
    QFormLayout,
    QGroupBox,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTextBrowser,
    QVBoxLayout,
    QWidget,
)

from pbrecipe.constants import MAX_BANNER_PERCENT, MAX_MEDIA_BYTES
from pbrecipe.image_utils import scale_to_fit
from pbrecipe.markers import REF_RE, ref_text
from pbrecipe.models import SiteBanner
from pbrecipe.ui.media_tab import (
    _MediaFileDialog,
    _mime_from_path,
    _pixmap_from_bytes,
)

_POSITION_LABELS: dict[str, str] = {
    "above": "Au-dessus du texte",
    "left": "À gauche du texte",
    "right": "À droite du texte",
}

# Approximation of the exported site's style (base.css, recipes.css).
_PREVIEW_CSS = (
    "body { color: #2c2c2c; font-family: Georgia, serif; font-size: 16px;"
    " line-height: 160%; }"
    " a { color: #8b4513; text-decoration: none; }"
    " p { margin: 0 0 8px 0; }"
)
_GAP = 20  # px between the image and the text (gap: 1.25rem)
_THUMB_H = 60  # .recipe-thumb max-height

_IMG_RE = re.compile(r"\[IMG:([A-Z0-9_]+):([A-Z0-9_]+)\]", re.IGNORECASE)


def percent_to_px(natural: int, percent: int) -> int:
    """Convert a % of the image's own dimension to px (0 stays 0 = auto).

    Same rule as ``percent_to_px()`` in ``recipe.php``.
    """
    return max(round(natural * percent / 100), 1) if percent > 0 else 0


def displayed_size(
    natural: QSize, width: int, height: int, max_width: int | None = None
) -> QSize:
    """Return the size at which the site shows an image (px, 0 = auto).

    Same rules as ``banner_style()`` in ``display.php``: a single dimension keeps
    the image proportions, and the result is shrunk to fit *max_width* if given.
    """
    w, h = natural.width(), natural.height()
    if width and height:
        w, h = width, height
    elif width:
        w, h = width, h * width / w
    elif height:
        w, h = w * height / h, height
    if max_width is not None and w > max_width:
        w, h = max_width, h * max_width / w
    return QSize(max(round(w), 1), max(round(h), 1))


class BannerTab(QWidget):
    """Edit the site banner; nothing is stored until the dialog is accepted.

    *get_text* returns the presentation HTML being edited in the other tab,
    *get_limits* the current (max width, max height, JPEG quality) for images.
    """

    def __init__(
        self,
        get_text: Callable[[], str],
        get_limits: Callable[[], tuple[int, int, int]],
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._get_text = get_text
        self._get_limits = get_limits
        self._mime_type = "image/jpeg"
        self._data: bytes | None = None
        self._pixmap = QPixmap()
        self._names: dict[tuple[str, str], str] = {}
        self._fetch_image: Callable[[str, str], bytes] | None = None
        self._setup_ui()
        self._update_image()

    def _setup_ui(self) -> None:
        root = QVBoxLayout(self)
        root.setContentsMargins(8, 8, 8, 8)

        bar = QHBoxLayout()
        self._set_btn = QPushButton("Définir…")
        self._set_btn.setToolTip("Choisir le fichier image de la bannière ou du logo")
        self._set_btn.clicked.connect(self._choose_image)
        self._remove_btn = QPushButton("Retirer")
        self._remove_btn.setToolTip("Supprimer l'image de la base de données")
        self._remove_btn.clicked.connect(self._remove_image)
        self._info_label = QLabel()
        self._info_label.setStyleSheet("color: #888;")
        bar.addWidget(self._set_btn)
        bar.addWidget(self._remove_btn)
        bar.addWidget(self._info_label)
        bar.addStretch()
        root.addLayout(bar)

        form = QFormLayout()
        self._position_combo = QComboBox()
        for position, label in _POSITION_LABELS.items():
            self._position_combo.addItem(label, position)
        self._position_combo.currentIndexChanged.connect(self.refresh_preview)
        form.addRow("Position de l'image :", self._position_combo)
        self._width_spin = self._make_size_spin()
        self._height_spin = self._make_size_spin()
        form.addRow("Largeur (0 = auto) :", self._width_spin)
        form.addRow("Hauteur (0 = auto) :", self._height_spin)
        self._size_label = QLabel()
        self._size_label.setToolTip(
            "Le site réduit encore l'image si elle dépasse la place disponible"
            " (la moitié de la largeur à côté du texte)."
        )
        form.addRow("Dimensions :", self._size_label)
        root.addLayout(form)

        group = QGroupBox("Aperçu (approximatif)")
        group_layout = QVBoxLayout(group)
        self._preview = QTextBrowser()
        self._preview.setOpenLinks(False)
        self._preview.setStyleSheet("QTextBrowser { background: #fdfaf6; }")
        # Barre permanente : son apparition changerait la largeur de l'aperçu.
        self._preview.setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOn)
        group_layout.addWidget(self._preview)
        root.addWidget(group, 1)

    def _make_size_spin(self) -> QSpinBox:
        spin = QSpinBox()
        spin.setRange(0, MAX_BANNER_PERCENT)
        spin.setSuffix(" %")
        spin.setSingleStep(5)
        spin.setToolTip(
            "Pourcentage de la taille d'origine de l'image (100 % = taille réelle)."
            " Si une seule valeur est définie, les proportions sont conservées."
        )
        spin.valueChanged.connect(self._on_size_changed)
        return spin

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def load(self, banner: SiteBanner) -> None:
        self._mime_type = banner.mime_type
        self._data = banner.data
        self._position_combo.setCurrentIndex(
            max(self._position_combo.findData(banner.position), 0)
        )
        self._width_spin.setValue(banner.width)
        self._height_spin.setValue(banner.height)
        self._update_image()

    def get_banner(self) -> SiteBanner:
        return SiteBanner(
            position=self._position_combo.currentData(),
            width=self._width_spin.value(),
            height=self._height_spin.value(),
            mime_type=self._mime_type,
            data=self._data,
        )

    def set_references(
        self,
        recipes: list[tuple[str, str]],
        techniques: list[tuple[str, str]],
        fetch_image: Callable[[str, str], bytes],
    ) -> None:
        """Provide what the preview needs to render the text's special markers."""
        self._names = {("RECIPE", code.upper()): name for code, name in recipes}
        self._names |= {("TECH", code.upper()): title for code, title in techniques}
        self._fetch_image = fetch_image

    # ------------------------------------------------------------------
    # Image
    # ------------------------------------------------------------------

    def _choose_image(self) -> None:
        dlg = _MediaFileDialog(self)
        if dlg.exec() and dlg.selectedFiles():
            self._set_image_from_path(dlg.selectedFiles()[0])

    def _set_image_from_path(self, path: str) -> None:
        try:
            data = Path(path).read_bytes()
        except OSError as exc:
            QMessageBox.warning(self, "Lecture impossible", str(exc))
            return
        if _pixmap_from_bytes(data).isNull():
            QMessageBox.warning(
                self, "Image invalide", "Ce fichier n'est pas une image lisible."
            )
            return
        mime = _mime_from_path(path)
        max_w, max_h, quality = self._get_limits()
        data = scale_to_fit(data, max_w, max_h, mime, quality)
        if len(data) > MAX_MEDIA_BYTES:
            QMessageBox.warning(
                self,
                "Image trop volumineuse",
                f"L'image ({len(data) / 1_048_576:.1f} Mo) dépasse la limite de 16 Mo.",
            )
            return
        self._mime_type = mime
        self._data = data
        self._update_image()

    def _remove_image(self) -> None:
        self._data = None
        self._update_image()

    def _update_image(self) -> None:
        self._pixmap = _pixmap_from_bytes(self._data) if self._data else QPixmap()
        self._remove_btn.setEnabled(self._data is not None)
        if self._data is None:
            info = "Aucune image"
        elif self._pixmap.isNull():
            info = "Image non prévisualisable"
        else:
            info = ""
        self._info_label.setText(info)
        self._on_size_changed()

    def _on_size_changed(self) -> None:
        if self._pixmap.isNull():
            self._size_label.setText("—")
        else:
            before = self._pixmap.size()
            after = self._requested_size()
            self._size_label.setText(
                f"{before.width()} × {before.height()} px (origine)"
                f" → {after.width()} × {after.height()} px (affichée)"
            )
        self.refresh_preview()

    def _requested_size(self, max_width: int | None = None) -> QSize:
        """Return the image size after the percentages, shrunk to *max_width*."""
        natural = self._pixmap.size()
        width = percent_to_px(natural.width(), self._width_spin.value())
        height = percent_to_px(natural.height(), self._height_spin.value())
        return displayed_size(natural, width, height, max_width)

    # ------------------------------------------------------------------
    # Preview
    # ------------------------------------------------------------------

    def showEvent(self, event) -> None:
        # Le texte a pu être modifié dans l'onglet Présentation.
        super().showEvent(event)
        self.refresh_preview()

    def resizeEvent(self, event) -> None:
        super().resizeEvent(event)
        self.refresh_preview()

    def refresh_preview(self) -> None:
        if not self.isVisible():
            return
        doc = QTextDocument(self._preview)
        doc.setDefaultFont(self._preview.font())
        doc.setDefaultStyleSheet(_PREVIEW_CSS)
        doc.setHtml(f"<body>{self._build_html(doc)}</body>")
        self._preview.setDocument(doc)  # l'ancien document est détruit par Qt

    def _build_html(self, doc: QTextDocument) -> str:
        text = self._expand_markers(self._get_text(), doc)
        if self._pixmap.isNull():
            return text
        position = self._position_combo.currentData()
        beside = position != "above"
        available = max(
            self._preview.viewport().width() - 2 * round(doc.documentMargin()), 1
        )
        size = self._requested_size(available // 2 if beside else available)
        img = self._add_image(doc, "banner", self._pixmap, size)
        if not beside:
            # Qt applique aussi l'interligne à la hauteur de l'image.
            return f'<p align="center" style="line-height: 100%">{img}</p>{text}'
        # Le moteur HTML de Qt ignore flexbox : un tableau en tient lieu.
        img_cell = f'<td width="{size.width()}" valign="middle">{img}</td>'
        gap_cell = f'<td width="{_GAP}"></td>'
        text_cell = f'<td valign="top">{text}</td>'
        cells = [img_cell, gap_cell, text_cell]
        if position == "right":
            cells.reverse()
        return (
            '<table width="100%" cellspacing="0" cellpadding="0">'
            f"<tr>{''.join(cells)}</tr></table>"
        )

    @staticmethod
    def _add_image(doc: QTextDocument, name: str, pixmap: QPixmap, size: QSize) -> str:
        """Register the scaled image in *doc* and return its ``<img>`` tag."""
        scaled = pixmap.scaled(
            size,
            Qt.AspectRatioMode.IgnoreAspectRatio,
            Qt.TransformationMode.SmoothTransformation,
        )
        doc.addResource(QTextDocument.ResourceType.ImageResource, QUrl(name), scaled)
        return f'<img src="{name}" width="{size.width()}" height="{size.height()}">'

    def _expand_markers(self, html: str, doc: QTextDocument) -> str:
        """Render the special markers like ``parse_markers()`` in display.php."""

        def replace_ref(m: re.Match) -> str:
            kind, code = m[1].upper(), m[2].upper()
            text = ref_text(m) or escape(self._names.get((kind, code), code))
            if kind == "TECH":
                text = f"<i>{text}</i>"
            return f'<a href="#">{text}</a>'

        def replace_img(m: re.Match) -> str:
            recipe, code = m[1].upper(), m[2].upper()
            data = self._fetch_image(recipe, code) if self._fetch_image else b""
            pixmap = _pixmap_from_bytes(data)
            if pixmap.isNull():
                return escape(code)
            size = pixmap.size()
            if size.height() > _THUMB_H:
                size = displayed_size(size, 0, _THUMB_H)
            return self._add_image(doc, f"img-{recipe}-{code}", pixmap, size)

        return _IMG_RE.sub(replace_img, REF_RE.sub(replace_ref, html))
