# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Application configuration: log level, window geometry and recent files."""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from pathlib import Path

from ruamel.yaml import YAML

from pbrecipe.config.dialog_dirs import DialogDirs
from pbrecipe.constants import MAX_TOOLBAR_ICON_SIZE, MIN_TOOLBAR_ICON_SIZE

_log = logging.getLogger(__name__)

_MAX_RECENT = 10


def _config_path() -> Path:
    from pbrecipe.config._config_root import get_config_dir

    return get_config_dir() / "app.yaml"


_VALID_LEVELS = {"DEBUG", "INFO", "WARNING"}


def _clamp_toolbar_icon_size(value: int) -> int:
    """0 = taille par défaut ; sinon ramène dans [MIN_TOOLBAR_ICON_SIZE, MAX]."""
    if value <= 0:
        return 0
    return max(MIN_TOOLBAR_ICON_SIZE, min(value, MAX_TOOLBAR_ICON_SIZE))


def _str_list(value: object) -> list[str]:
    """Liste de chaînes non vides ; toute autre valeur donne une liste vide."""
    if not isinstance(value, list):
        return []
    return [str(v).strip() for v in value if str(v).strip()]


@dataclass
class AppConfig:
    recent_files: list[str] = field(default_factory=list)
    log_level: str = "INFO"
    php_debug: bool = False
    dialog_dirs: DialogDirs = field(default_factory=DialogDirs.load)
    window_geometry: dict = field(default_factory=dict)
    dialog_geometries: dict = field(default_factory=dict)
    splitter_sizes: list[int] = field(default_factory=list)
    toolbar_state: str = ""
    grammalecte_enabled: bool = True
    languagetool_enabled: bool = False
    languagetool_url: str = ""
    languagetool_disabled_rules: list[str] = field(default_factory=list)
    languagetool_ignored_words: list[str] = field(default_factory=list)
    toolbar_icon_size: int = 0  # 0 = taille par défaut, sinon 16-64 px

    # ------------------------------------------------------------------
    # Persistence
    # ------------------------------------------------------------------

    @classmethod
    def load(cls) -> AppConfig:
        path = _config_path()
        if not path.exists():
            _log.debug("Configuration programme absente, valeurs par défaut utilisées")
            return cls()
        yaml = YAML()
        yaml.version = (1, 2)
        try:
            with open(path, encoding="utf-8") as fh:
                data = yaml.load(fh) or {}
        except Exception as exc:  # noqa: BLE001
            _log.warning(
                "Lecture configuration programme impossible (%s),"
                " valeurs par défaut utilisées",
                exc,
            )
            return cls()
        raw_level = str(data.get("log_level", "INFO")).upper()
        log_level = raw_level if raw_level in _VALID_LEVELS else "INFO"
        php_debug = bool(data.get("php_debug", False))
        raw_geom = data.get("window_geometry", {})
        window_geometry = raw_geom if isinstance(raw_geom, dict) else {}
        raw_dlg_geom = data.get("dialog_geometries", {})
        dialog_geometries = raw_dlg_geom if isinstance(raw_dlg_geom, dict) else {}
        raw_sizes = data.get("splitter_sizes", [])
        splitter_sizes = (
            [int(s) for s in raw_sizes] if isinstance(raw_sizes, list) else []
        )
        toolbar_state = str(data.get("toolbar_state", ""))
        grammalecte_enabled = bool(data.get("grammalecte_enabled", True))
        languagetool_enabled = bool(data.get("languagetool_enabled", False))
        languagetool_url = str(data.get("languagetool_url", ""))
        languagetool_disabled_rules = _str_list(
            data.get("languagetool_disabled_rules", [])
        )
        languagetool_ignored_words = _str_list(
            data.get("languagetool_ignored_words", [])
        )
        try:
            toolbar_icon_size = _clamp_toolbar_icon_size(
                int(data.get("toolbar_icon_size", 0))
            )
        except (TypeError, ValueError):
            toolbar_icon_size = 0
        cfg = cls(
            recent_files=list(data.get("recent_files", [])),
            log_level=log_level,
            php_debug=php_debug,
            window_geometry=window_geometry,
            dialog_geometries=dialog_geometries,
            splitter_sizes=splitter_sizes,
            toolbar_state=toolbar_state,
            grammalecte_enabled=grammalecte_enabled,
            languagetool_enabled=languagetool_enabled,
            languagetool_url=languagetool_url,
            languagetool_disabled_rules=languagetool_disabled_rules,
            languagetool_ignored_words=languagetool_ignored_words,
            toolbar_icon_size=toolbar_icon_size,
        )
        _log.debug("Configuration programme chargée : %s (log=%s)", path, cfg.log_level)
        return cfg

    def save(self) -> None:
        path = _config_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        yaml = YAML()
        yaml.version = (1, 2)
        yaml.default_flow_style = False
        with open(path, "w", encoding="utf-8") as fh:
            yaml.dump(
                {
                    "recent_files": self.recent_files,
                    "log_level": self.log_level,
                    "php_debug": self.php_debug,
                    "window_geometry": self.window_geometry,
                    "dialog_geometries": self.dialog_geometries,
                    "splitter_sizes": self.splitter_sizes,
                    "toolbar_state": self.toolbar_state,
                    "grammalecte_enabled": self.grammalecte_enabled,
                    "languagetool_enabled": self.languagetool_enabled,
                    "languagetool_url": self.languagetool_url,
                    "languagetool_disabled_rules": self.languagetool_disabled_rules,
                    "languagetool_ignored_words": self.languagetool_ignored_words,
                    "toolbar_icon_size": self.toolbar_icon_size,
                },
                fh,
            )
        _log.debug("Configuration programme sauvegardée : %s", path)

    # ------------------------------------------------------------------
    # Recent files
    # ------------------------------------------------------------------

    def clear_recent(self) -> None:
        self.recent_files = []
        _log.debug("Fichiers récents effacés")

    def add_recent(self, file_path: str | Path) -> None:
        p = str(Path(file_path).resolve())
        already = p in self.recent_files
        if already:
            self.recent_files.remove(p)
        self.recent_files.insert(0, p)
        self.recent_files = self.recent_files[:_MAX_RECENT]
        _log.debug(
            "%s fichiers récents : %s",
            "Déplacé en tête des" if already else "Ajouté aux",
            p,
        )

    @property
    def last_file(self) -> str | None:
        return self.recent_files[0] if self.recent_files else None
