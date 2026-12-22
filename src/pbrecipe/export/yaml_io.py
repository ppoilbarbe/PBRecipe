# SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
# SPDX-License-Identifier: GPL-3.0-or-later
"""Export and import of the full recipe database as YAML (portable backup)."""

from __future__ import annotations

import base64
import binascii
import logging
from typing import Any

from ruamel.yaml import YAML

from pbrecipe.constants import (
    BANNER_POSITIONS,
    DEFAULT_BANNER_POSITION,
    MAX_BANNER_PERCENT,
    MAX_MEDIA_BYTES,
    MAX_SOURCE_SHORTCUT,
)
from pbrecipe.database import Database
from pbrecipe.models import (
    Category,
    DifficultyLevel,
    Equipment,
    Ingredient,
    Recipe,
    RecipeEquipment,
    RecipeIngredient,
    RecipeMedia,
    SiteBanner,
    Source,
    Technique,
    Unit,
)

_log = logging.getLogger(__name__)

# ──────────────────────────────────────────────────────────────────────────────


def _plural_entries(items: list) -> list[dict[str, str]]:
    """Serialize reference items having ``name`` and ``name_plural``."""
    return [
        {"name": i.name, "name_plural": i.name_plural}
        for i in sorted(items, key=lambda x: x.name)
    ]


class YamlExport:
    """Serialize the full database to a YAML file."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def run(self, path, *, progress=None) -> None:
        _log.info("Export YAML → %s", path)
        doc = self._build_document(progress=progress)
        if progress:
            progress(0, 0, "Écriture du fichier…")
        yaml = YAML()
        yaml.default_flow_style = False
        yaml.width = 2**31 - 1
        with open(path, "w", encoding="utf-8") as fh:
            yaml.dump(doc, fh)
        recipes = len(doc.get("recipes", []))
        _log.info(
            "Export YAML terminé : %d globals, %d recettes, %d catégories,"
            " %d ingrédients, %d matériels, %d unités, %d sources, %d techniques,"
            " %d niveaux de difficulté",
            len(doc.get("globals", {})),
            recipes,
            len(doc.get("categories", [])),
            len(doc.get("ingredients", [])),
            len(doc.get("equipment", [])),
            len(doc.get("units", [])),
            len(doc.get("sources", [])),
            len(doc.get("techniques", [])),
            len(doc.get("difficulty_levels", [])),
        )

    # ------------------------------------------------------------------

    def _build_document(self, *, progress=None) -> dict[str, Any]:
        categories = self._db.list_categories()
        units = self._db.list_units()
        ingredients = self._db.list_ingredients()
        equipment = self._db.list_equipment()
        sources = self._db.list_sources()
        techniques = self._db.list_techniques()
        difficulty_levels = self._db.list_difficulty_levels()
        recipe_stubs = self._db.list_recipes()
        globals_data = self._db.get_globals()

        cat_by_id = {c.id: c.name for c in categories}
        unit_by_id = {u.id: u.name for u in units}
        ing_by_id = {i.id: i.name for i in ingredients}
        eq_by_id = {e.id: e.name for e in equipment}
        src_by_id = {s.id: s.name for s in sources}

        total = len(recipe_stubs)
        if progress:
            progress(0, total, "Préparation de l'export…")
        recipes = []
        for i, stub in enumerate(recipe_stubs):
            recipe = self._db.get_recipe(stub.code)
            if recipe is not None:
                if progress:
                    progress(i + 1, total, f"Recette {i + 1}/{total} : {stub.code}")
                recipes.append(
                    self._serialize_recipe(
                        recipe, cat_by_id, unit_by_id, ing_by_id, eq_by_id, src_by_id
                    )
                )

        doc: dict[str, Any] = {"globals": globals_data}
        banner = self._db.get_site_banner()
        if banner.data:
            doc["site_banner"] = {
                "position": banner.position,
                "width": banner.width,
                "height": banner.height,
                "mime_type": banner.mime_type,
                "data": base64.b64encode(banner.data).decode("ascii"),
            }
        doc |= {
            "categories": [c.name for c in sorted(categories, key=lambda x: x.name)],
            "units": _plural_entries(units),
            "ingredients": _plural_entries(ingredients),
            "equipment": _plural_entries(equipment),
            "sources": [
                {"name": s.name, "shortcut": s.shortcut}
                for s in sorted(sources, key=lambda x: x.name)
            ],
            "techniques": [
                {
                    "code": t.code,
                    "title": t.title,
                    "description": t.description or "",
                }
                for t in sorted(techniques, key=lambda x: x.code)
            ],
            "difficulty_levels": [
                {
                    "level": dl.level,
                    "label": dl.label,
                    "hide_label": dl.hide_label,
                    "mime_type": dl.mime_type,
                    "data": base64.b64encode(dl.data).decode("ascii")
                    if dl.data
                    else "",
                }
                for dl in difficulty_levels
            ],
            "recipes": recipes,
        }
        return doc

    def _serialize_recipe(
        self,
        recipe: Recipe,
        cat_by_id: dict,
        unit_by_id: dict,
        ing_by_id: dict,
        eq_by_id: dict,
        src_by_id: dict,
    ) -> dict[str, Any]:
        ingredients = []
        for ri in recipe.ingredients:
            entry: dict[str, Any] = {
                "position": ri.position,
                "prefix": ri.prefix,
                "quantity": ri.quantity,
                "unit": unit_by_id.get(ri.unit_id, "")
                if ri.unit_id is not None
                else "",
                "ingredient": ing_by_id.get(ri.ingredient_id, "")
                if ri.ingredient_id is not None
                else "",
                "separator": ri.separator,
                "suffix": ri.suffix,
            }
            entry["unit_plural"] = ri.unit_plural
            entry["ingredient_plural"] = ri.ingredient_plural
            ingredients.append(entry)
        equipment = [
            {
                "position": re.position,
                "prefix": re.prefix,
                "equipment": eq_by_id.get(re.equipment_id, "")
                if re.equipment_id is not None
                else "",
                "equipment_plural": re.equipment_plural,
                "suffix": re.suffix,
            }
            for re in recipe.equipment
        ]
        media = [
            {
                "position": m.position,
                "code": m.code,
                "mime_type": m.mime_type,
                "data": base64.b64encode(m.data).decode("ascii") if m.data else "",
            }
            for m in recipe.media
        ]
        return {
            "code": recipe.code,
            "name": recipe.name,
            "difficulty": recipe.difficulty,
            "serving": recipe.serving or "",
            "prep_time": recipe.prep_time,
            "wait_time": recipe.wait_time,
            "cook_time": recipe.cook_time,
            "description": recipe.description or "",
            "comments": recipe.comments or "",
            "source": src_by_id.get(recipe.source_id)
            if recipe.source_id is not None
            else None,
            "categories": [
                cat_by_id[cid] for cid in recipe.categories if cid in cat_by_id
            ],
            "ingredients": ingredients,
            "equipment": equipment,
            "media": media,
        }


# ──────────────────────────────────────────────────────────────────────────────


class YamlImport:
    """Deserialize a YAML file and merge its content into the database."""

    def __init__(self, db: Database) -> None:
        self._db = db

    def run(self, path, *, replace: bool = False, progress=None) -> dict[str, int]:
        """Import the file at *path*.

        If *replace* is True, all existing data is deleted before import.
        Returns a summary dict with counts of created/updated items.
        """
        _log.info("Import YAML ← %s (replace=%s)", path, replace)
        if progress:
            progress(0, 0, "Lecture du fichier YAML…")
        if replace:
            self._db.clear_all_data()
        yaml = YAML()
        with open(path, encoding="utf-8") as fh:
            doc = yaml.load(fh)
        if not isinstance(doc, dict):
            raise ValueError(
                "Le fichier YAML ne contient pas un dictionnaire à la racine."
            )

        stats: dict[str, int] = {
            "globals": 0,
            "categories": 0,
            "units": 0,
            "ingredients": 0,
            "equipment": 0,
            "sources": 0,
            "techniques": 0,
            "difficulty_levels": 0,
            "recipes_created": 0,
            "recipes_updated": 0,
        }

        recipes_list = doc.get("recipes", [])
        total = len(recipes_list)
        if progress:
            progress(0, total, "Import des données générales…")

        self._import_globals(doc.get("globals", {}), stats)
        self._import_site_banner(doc.get("site_banner"))
        self._import_difficulty_levels(doc.get("difficulty_levels", []), stats)

        cat_map = self._import_simple_list(
            doc.get("categories", []),
            self._db.list_categories(),
            self._db.save_category,
            lambda name: Category(name=name),
            stats,
            "categories",
        )
        unit_map = self._import_plural_list(
            doc.get("units", []),
            self._db.list_units(),
            self._db.save_unit,
            lambda name, plural: Unit(name=name, name_plural=plural),
            stats,
            "units",
        )
        ing_map = self._import_plural_list(
            doc.get("ingredients", []),
            self._db.list_ingredients(),
            self._db.save_ingredient,
            lambda name, plural: Ingredient(name=name, name_plural=plural),
            stats,
            "ingredients",
        )
        eq_map = self._import_plural_list(
            doc.get("equipment", []),
            self._db.list_equipment(),
            self._db.save_equipment,
            lambda name, plural: Equipment(name=name, name_plural=plural),
            stats,
            "equipment",
        )
        src_map = self._import_sources(doc.get("sources", []), stats)

        self._import_techniques(doc.get("techniques", []), stats)

        for i, recipe_data in enumerate(recipes_list):
            if progress:
                code = (
                    recipe_data.get("code", "") if isinstance(recipe_data, dict) else ""
                )
                progress(i + 1, total, f"Recette {i + 1}/{total} : {code}")
            self._import_recipe(
                recipe_data, cat_map, unit_map, ing_map, eq_map, src_map, stats
            )

        _log.info(
            "Import YAML terminé : %d globals, +%d cat, +%d unités, +%d ing,"
            " +%d matériels, +%d sources, +%d techniques, %d niveaux de difficulté,"
            " %d recettes créées, %d recettes mises à jour",
            stats["globals"],
            stats["categories"],
            stats["units"],
            stats["ingredients"],
            stats["equipment"],
            stats["sources"],
            stats["techniques"],
            stats["difficulty_levels"],
            stats["recipes_created"],
            stats["recipes_updated"],
        )
        return stats

    # ------------------------------------------------------------------

    def _import_globals(self, raw: Any, stats: dict) -> None:
        if not isinstance(raw, dict):
            return
        existing = self._db.get_globals()
        merged = {**existing, **{k: str(v) for k, v in raw.items() if v is not None}}
        self._db.set_globals(merged)
        stats["globals"] = len(raw)

    def _import_site_banner(self, raw: Any) -> None:
        """Replace the banner; an absent or invalid entry leaves it unchanged."""
        if not isinstance(raw, dict):
            return
        try:
            data = base64.b64decode(raw.get("data") or "")
            width, height = (
                min(max(int(raw.get(key) or 0), 0), MAX_BANNER_PERCENT)
                for key in ("width", "height")
            )
        except (ValueError, TypeError):
            _log.warning("Bannière du site ignorée : données invalides")
            return
        if len(data) > MAX_MEDIA_BYTES:
            mb = len(data) / 1_048_576
            raise ValueError(
                f"Bannière du site : image de {mb:.1f} Mo dépasse la limite de 16 Mo."
            )
        position = str(raw.get("position", ""))
        if position not in BANNER_POSITIONS:
            position = DEFAULT_BANNER_POSITION
        self._db.save_site_banner(
            SiteBanner(
                position=position,
                width=width,
                height=height,
                mime_type=str(raw.get("mime_type", "image/jpeg")),
                data=data or None,
            )
        )

    def _import_plural_list(
        self,
        entries: list,
        existing: list,
        save_fn,
        make_fn,
        stats: dict,
        key: str,
    ) -> dict[str, int]:
        """Create or update items with ``name``/``name_plural``. Return name→id."""
        by_name = {item.name: item for item in existing}
        for raw in entries:
            if not isinstance(raw, dict):
                continue
            name = str(raw.get("name", "")).strip()
            name_plural = str(raw.get("name_plural", "")).strip()
            if not name:
                continue
            if name in by_name:
                item = by_name[name]
                if item.name_plural != name_plural:
                    item.name_plural = name_plural
                    save_fn(item)
            else:
                by_name[name] = save_fn(make_fn(name, name_plural))
                stats[key] += 1
                _log.debug("Créé (%s) : «%s»", key, name)
        return {name: item.id for name, item in by_name.items()}

    def _resolve_ref(
        self, name: str, name_map: dict[str, int], save_fn, make_fn, label: str
    ) -> int | None:
        """Return the id of reference *name*, creating it on the fly if missing."""
        if name not in name_map:
            name_map[name] = save_fn(make_fn(name)).id
            _log.debug("%s créé(e) à la volée : «%s»", label, name)
        return name_map[name]

    def _import_simple_list(
        self,
        names: list[str],
        existing: list,
        save_fn,
        make_fn,
        stats: dict,
        key: str,
    ) -> dict[str, int]:
        """Ensure every name in *names* exists in DB. Return name→id map."""
        by_name = {item.name: item.id for item in existing}
        for raw in names:
            name = str(raw)
            if name not in by_name:
                item = save_fn(make_fn(name))
                by_name[name] = item.id
                stats[key] += 1
                _log.debug("Créé (%s) : «%s»", key, name)
        # Also refresh from DB to capture any items not in the export list
        # but already in the DB (needed for recipe resolution).
        for item in existing:
            by_name.setdefault(item.name, item.id)
        return by_name

    def _import_sources(self, entries: list, stats: dict) -> dict[str, int]:
        """Create or update sources. Return name→id.

        Files written up to version 2026.15 list plain names: the shortcut of an
        existing source is then left unchanged.
        """
        by_name = {s.name: s for s in self._db.list_sources()}
        for raw in entries:
            is_dict = isinstance(raw, dict)
            name = str((raw.get("name") or "") if is_dict else raw)
            if not name:
                continue
            shortcut = None
            if is_dict and "shortcut" in raw:
                shortcut = str(raw["shortcut"] or "")[:MAX_SOURCE_SHORTCUT]
            source = by_name.get(name)
            if source is None:
                by_name[name] = self._db.save_source(
                    Source(name=name, shortcut=shortcut or "")
                )
                stats["sources"] += 1
                _log.debug("Créé (sources) : «%s»", name)
            elif shortcut is not None and source.shortcut != shortcut:
                source.shortcut = shortcut
                self._db.save_source(source)
        return {name: s.id for name, s in by_name.items()}

    def _import_difficulty_levels(self, levels: list, stats: dict) -> None:
        for entry in levels:
            if not isinstance(entry, dict):
                _log.warning(
                    "Niveau de difficulté ignoré (format invalide) : %r", entry
                )
                continue
            level = entry.get("level")
            if level is None or not isinstance(level, int) or not (0 <= level <= 3):
                _log.warning("Niveau de difficulté ignoré : valeur invalide %r", level)
                continue
            raw_data = entry.get("data", "")
            try:
                data = base64.b64decode(raw_data) if raw_data else None
            except binascii.Error:
                _log.warning(
                    "Niveau de difficulté %d : données binaires invalides,"
                    " icône ignorée",
                    level,
                )
                data = None
            if data is not None and len(data) > MAX_MEDIA_BYTES:
                mb = len(data) / 1_048_576
                raise ValueError(
                    f"Niveau de difficulté {level} : icône de {mb:.1f} Mo"
                    f" dépasse la limite de 16 Mo."
                )
            self._db.save_difficulty_level(
                DifficultyLevel(
                    level=level,
                    label=str(entry.get("label", "")),
                    hide_label=bool(entry.get("hide_label", False)),
                    mime_type=str(entry.get("mime_type", "image/jpeg")),
                    data=data,
                )
            )
            stats["difficulty_levels"] += 1

    def _import_techniques(self, techniques: list, stats: dict) -> None:
        for entry in techniques:
            if not isinstance(entry, dict):
                _log.warning("Technique ignorée (format invalide) : %r", entry)
                continue
            code = str(entry.get("code", "")).strip().upper()
            if not code:
                _log.warning("Technique ignorée : code absent")
                continue
            t = Technique(
                code=code,
                title=str(entry.get("title", "")),
                description=str(entry.get("description", "")),
            )
            self._db.save_technique(t)
            stats["techniques"] += 1

    def _import_recipe(
        self,
        data: dict,
        cat_map: dict[str, int],
        unit_map: dict[str, int],
        ing_map: dict[str, int],
        eq_map: dict[str, int],
        src_map: dict[str, int],
        stats: dict,
    ) -> None:
        if not isinstance(data, dict):
            _log.warning("Recette ignorée (format invalide) : %r", data)
            return
        code = str(data.get("code", "")).strip()
        if not code:
            _log.warning("Recette ignorée : code absent")
            return

        db = self._db
        # Resolve reference IDs — missing references are created on the fly
        category_ids = [
            self._resolve_ref(
                str(name),
                cat_map,
                db.save_category,
                lambda n: Category(name=n),
                "Catégorie",
            )
            for name in data.get("categories", [])
        ]

        source_id: int | None = None
        if data.get("source"):
            source_id = self._resolve_ref(
                str(data["source"]),
                src_map,
                db.save_source,
                lambda n: Source(name=n),
                "Source",
            )

        ingredients: list[RecipeIngredient] = []
        for pos, ri_data in enumerate(data.get("ingredients", [])):
            if not isinstance(ri_data, dict):
                continue
            unit_name = str(ri_data.get("unit", ""))
            unit_id = (
                self._resolve_ref(
                    unit_name, unit_map, db.save_unit, lambda n: Unit(name=n), "Unité"
                )
                if unit_name
                else None
            )
            ing_name = str(ri_data.get("ingredient", ""))
            ing_id = (
                self._resolve_ref(
                    ing_name,
                    ing_map,
                    db.save_ingredient,
                    lambda n: Ingredient(name=n),
                    "Ingrédient",
                )
                if ing_name
                else None
            )
            ingredients.append(
                RecipeIngredient(
                    recipe_code=code,
                    position=int(ri_data.get("position", pos)),
                    prefix=str(ri_data.get("prefix", "")),
                    quantity=str(ri_data.get("quantity", "1")),
                    unit_id=unit_id,
                    separator=str(ri_data.get("separator", "")),
                    ingredient_id=ing_id,
                    suffix=str(ri_data.get("suffix", "")),
                    unit_plural=bool(ri_data.get("unit_plural", False)),
                    ingredient_plural=bool(ri_data.get("ingredient_plural", False)),
                )
            )

        equipment: list[RecipeEquipment] = []
        for pos, re_data in enumerate(data.get("equipment", [])):
            if not isinstance(re_data, dict):
                continue
            eq_name = str(re_data.get("equipment", ""))
            eq_id = (
                self._resolve_ref(
                    eq_name,
                    eq_map,
                    db.save_equipment,
                    lambda n: Equipment(name=n),
                    "Matériel",
                )
                if eq_name
                else None
            )
            equipment.append(
                RecipeEquipment(
                    recipe_code=code,
                    position=int(re_data.get("position", pos)),
                    prefix=str(re_data.get("prefix", "")),
                    equipment_id=eq_id,
                    suffix=str(re_data.get("suffix", "")),
                    equipment_plural=bool(re_data.get("equipment_plural", False)),
                )
            )

        # Build media
        media: list[RecipeMedia] = []
        for pos, m_data in enumerate(data.get("media", [])):
            if not isinstance(m_data, dict):
                continue
            raw_data = m_data.get("data", "")
            try:
                media_bytes = base64.b64decode(raw_data) if raw_data else b""
            except binascii.Error:
                _log.warning(
                    "Média ignoré (base64 invalide) : code=%s", m_data.get("code")
                )
                continue
            if len(media_bytes) > MAX_MEDIA_BYTES:
                mb = len(media_bytes) / 1_048_576
                raise ValueError(
                    f"Recette « {code} », image « {m_data.get('code', '?')} » :"
                    f" {mb:.1f} Mo dépasse la limite de 16 Mo par image."
                )
            media.append(
                RecipeMedia(
                    recipe_code=code,
                    position=int(m_data.get("position", pos)),
                    code=str(m_data.get("code", "")).upper(),
                    mime_type=str(m_data.get("mime_type", "image/jpeg")),
                    data=media_bytes,
                )
            )

        existing = self._db.get_recipe(code)
        recipe = Recipe(
            code=code,
            name=str(data.get("name", "")),
            difficulty=int(data.get("difficulty", 0)),
            serving=str(data.get("serving", "")),
            prep_time=data.get("prep_time") or None,
            wait_time=data.get("wait_time") or None,
            cook_time=data.get("cook_time") or None,
            description=str(data.get("description", "")),
            comments=str(data.get("comments", "")),
            source_id=source_id,
            categories=category_ids,
            ingredients=ingredients,
            equipment=equipment,
            media=media,
        )
        self._db.save_recipe(recipe)
        if existing:
            stats["recipes_updated"] += 1
        else:
            stats["recipes_created"] += 1
