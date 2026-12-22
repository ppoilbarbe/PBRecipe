"""Tests de la bannière/logo : base, mise à niveau, YAML et onglet."""

from __future__ import annotations

import logging
import sqlite3

import pytest
from PySide6.QtCore import QSize
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QMessageBox

from pbrecipe.database.database import Database
from pbrecipe.export.yaml_io import YamlExport, YamlImport
from pbrecipe.models import Category, SiteBanner
from pbrecipe.ui.banner_tab import displayed_size, percent_to_px
from pbrecipe.ui.globals_dialog import GlobalsDialog

BANNER = SiteBanner(
    position="right", width=120, height=40, mime_type="image/png", data=b"img"
)


def _open(path) -> Database:
    d = Database(f"sqlite:///{path}")
    d.connect()
    d.create_schema()
    return d


@pytest.fixture
def db(tmp_path):
    d = _open(tmp_path / "test.db")
    yield d
    d.disconnect()


@pytest.fixture
def png(tmp_path):
    img = QImage(200, 100, QImage.Format.Format_RGB32)
    img.fill(QColor("red"))
    path = tmp_path / "logo.png"
    assert img.save(str(path))
    return path


# --- Database ---


def test_banner_roundtrip(db):
    assert db.get_site_banner() == SiteBanner()
    db.save_site_banner(BANNER)
    assert db.get_site_banner() == BANNER
    db.save_site_banner(SiteBanner(position="left"))
    assert db.get_site_banner() == SiteBanner(position="left")


def test_banner_invalid_position(db):
    with pytest.raises(ValueError):
        db.save_site_banner(SiteBanner(position="below"))


def test_banner_cleared_with_all_data(db):
    db.save_site_banner(BANNER)
    db.clear_all_data()
    assert db.get_site_banner() == SiteBanner()


def test_upgrade_adds_banner_table(tmp_path, caplog):
    """A database from an earlier version is upgraded, its data preserved."""
    path = tmp_path / "old.db"
    d = _open(path)
    d.save_category(Category(name="Dessert"))
    d.set_globals({"presentation": "<p>x</p>"})
    d.disconnect()
    con = sqlite3.connect(path)
    con.execute("DROP TABLE site_banner")
    con.commit()
    con.close()

    d = Database(f"sqlite:///{path}")
    d.connect()
    assert d.check_schema() == "ok"
    with caplog.at_level(logging.INFO):
        d.create_schema()
    assert "table site_banner créée" in caplog.text
    assert d.get_site_banner() == SiteBanner()
    d.save_site_banner(BANNER)
    d.create_schema()  # une nouvelle ouverture ne perd rien
    assert d.get_site_banner() == BANNER
    assert [c.name for c in d.list_categories()] == ["Dessert"]
    assert d.get_globals() == {"presentation": "<p>x</p>"}
    d.disconnect()


# --- YAML ---


def test_yaml_roundtrip(db, tmp_path):
    db.save_site_banner(BANNER)
    YamlExport(db).run(tmp_path / "x.yaml")
    other = _open(tmp_path / "other.db")
    YamlImport(other).run(tmp_path / "x.yaml")
    assert other.get_site_banner() == BANNER
    other.disconnect()


def test_yaml_without_banner_keeps_existing(db, tmp_path):
    YamlExport(db).run(tmp_path / "x.yaml")
    db.save_site_banner(BANNER)
    YamlImport(db).run(tmp_path / "x.yaml")
    assert db.get_site_banner() == BANNER


def test_yaml_invalid_banner(db, tmp_path):
    path = tmp_path / "x.yaml"
    path.write_text("site_banner: {data: abc}\n")  # base64 mal formé
    YamlImport(db).run(path)
    assert db.get_site_banner() == SiteBanner()
    path.write_text("site_banner: {data: aW1n, position: nowhere, width: -5}\n")
    YamlImport(db).run(path)
    assert db.get_site_banner() == SiteBanner(data=b"img")


# --- UI ---


@pytest.mark.parametrize(
    ("width", "height", "max_width", "expected"),
    [
        (0, 0, 500, (200, 100)),
        (100, 0, 500, (100, 50)),
        (0, 50, 500, (100, 50)),
        (300, 30, 500, (300, 30)),
        (0, 0, 100, (100, 50)),
        (300, 30, 100, (100, 10)),
    ],
)
def test_displayed_size(width, height, max_width, expected):
    assert displayed_size(QSize(200, 100), width, height, max_width) == QSize(*expected)


@pytest.mark.parametrize(
    ("natural", "percent", "expected"),
    [(400, 0, 0), (400, 50, 200), (400, 150, 600), (10, 1, 1)],
)
def test_percent_to_px(natural, percent, expected):
    assert percent_to_px(natural, percent) == expected


def test_dimensions_before_and_after(qtbot, db, png):
    tab = _dialog(qtbot, db)._banner_tab
    assert tab._size_label.text() == "—"
    tab._set_image_from_path(str(png))
    assert tab._size_label.text() == (
        "200 × 100 px (origine) → 200 × 100 px (affichée)"
    )
    tab._width_spin.setValue(50)
    assert "→ 100 × 50 px" in tab._size_label.text()
    tab._height_spin.setValue(150)
    assert "→ 100 × 150 px" in tab._size_label.text()
    tab._remove_btn.click()
    assert tab._size_label.text() == "—"


def test_preview_size_is_percent_of_image(qtbot, db, png):
    from PySide6.QtWidgets import QTabWidget

    dlg = _dialog(qtbot, db)
    dlg.show()
    tab = dlg._banner_tab
    dlg.findChild(QTabWidget).setCurrentWidget(tab)
    tab._set_image_from_path(str(png))  # 200 × 100 px
    tab._width_spin.setValue(50)
    assert 'width="100" height="50"' in tab._preview.toHtml()
    tab._height_spin.setValue(20)
    assert 'width="100" height="20"' in tab._preview.toHtml()


def _dialog(qtbot, db) -> GlobalsDialog:
    dlg = GlobalsDialog(db)
    qtbot.addWidget(dlg)
    return dlg


def test_tab_is_between_presentation_and_labels(qtbot, db):
    from PySide6.QtWidgets import QTabWidget

    tabs = _dialog(qtbot, db).findChild(QTabWidget)
    assert [tabs.tabText(i) for i in range(3)] == [
        "Présentation",
        "Bannière/logo",
        "Libellés",
    ]


def test_set_and_remove_image(qtbot, db, png):
    dlg = _dialog(qtbot, db)
    tab = dlg._banner_tab
    assert not tab._remove_btn.isEnabled()
    tab._set_image_from_path(str(png))
    tab._position_combo.setCurrentIndex(tab._position_combo.findData("left"))
    tab._width_spin.setValue(80)
    assert db.get_site_banner().data is None  # rien avant OK
    dlg._accept()
    expected = SiteBanner("left", 80, 0, "image/png", png.read_bytes())
    assert db.get_site_banner() == expected

    dlg = _dialog(qtbot, db)
    assert dlg._banner_tab.get_banner() == expected
    dlg._banner_tab._remove_btn.click()
    dlg._accept()
    assert db.get_site_banner().data is None


def test_unreadable_image_is_refused(qtbot, db, tmp_path, monkeypatch):
    warnings = []
    monkeypatch.setattr(QMessageBox, "warning", lambda *a: warnings.append(a))
    bad = tmp_path / "bad.png"
    bad.write_bytes(b"nope")
    tab = _dialog(qtbot, db)._banner_tab
    tab._set_image_from_path(str(bad))
    tab._set_image_from_path(str(tmp_path / "absent.png"))
    assert len(warnings) == 2
    assert tab.get_banner().data is None


def test_preview_uses_unsaved_text(qtbot, db, png):
    from PySide6.QtWidgets import QTabWidget

    dlg = _dialog(qtbot, db)
    dlg.show()
    tabs = dlg.findChild(QTabWidget)
    tab = dlg._banner_tab
    tab._set_image_from_path(str(png))
    dlg._presentation_editor.set_html("<p>Non sauvé [TECH:ABC] [IMG:R:X]</p>")
    for position in ("above", "left", "right"):
        tabs.setCurrentIndex(0)
        tab._position_combo.setCurrentIndex(tab._position_combo.findData(position))
        tabs.setCurrentWidget(tab)
        assert "Non sauvé ABC X" in tab._preview.toPlainText()
        assert 'src="banner"' in tab._preview.toHtml()


def test_replace_then_cancel(qtbot, db, png):
    db.save_site_banner(BANNER)
    dlg = _dialog(qtbot, db)
    dlg._banner_tab._set_image_from_path(str(png))
    dlg.reject()
    assert db.get_site_banner() == BANNER

    dlg = _dialog(qtbot, db)
    dlg._banner_tab._set_image_from_path(str(png))
    dlg._accept()
    assert db.get_site_banner().data == png.read_bytes()
