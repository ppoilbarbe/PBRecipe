import os
from pathlib import Path

import pytest
from PySide6.QtCore import QBuffer, QIODevice
from PySide6.QtGui import QImage

from pbrecipe.database.database import Database
from pbrecipe.models import (
    Category,
    Equipment,
    Ingredient,
    Recipe,
    RecipeEquipment,
    RecipeIngredient,
    SiteBanner,
    Source,
    Technique,
    Unit,
)


def _png(width: int, height: int) -> bytes:
    img = QImage(width, height, QImage.Format.Format_RGB32)
    img.fill(0)
    buf = QBuffer()
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    assert img.save(buf, "PNG")
    return bytes(buf.data())


def test_create_php_test_db():
    """Crée la base SQLite utilisée par la suite PHPUnit.

    Skippé quand PBRECIPE_TEST_DB n'est pas défini (make test normal).
    """
    path_str = os.environ.get("PBRECIPE_TEST_DB")
    if not path_str:
        pytest.skip("PBRECIPE_TEST_DB non défini — réservé à make test-php")

    db_path = Path(path_str)
    if db_path.exists():
        db_path.unlink()

    db = Database(f"sqlite:///{db_path}")
    db.connect()
    db.create_schema()

    cat_dessert = db.save_category(Category(name="Dessert"))
    cat_entree = db.save_category(Category(name="Entrée"))
    unit_g = db.save_unit(Unit(name="g", name_plural="g"))
    unit_ml = db.save_unit(Unit(name="ml", name_plural="ml"))
    ing_farine = db.save_ingredient(Ingredient(name="Farine", name_plural="Farines"))
    ing_sucre = db.save_ingredient(Ingredient(name="Sucre", name_plural="Sucres"))
    source = db.save_source(Source(name="Mon livre"))
    eq_moule = db.save_equipment(
        Equipment(name="Moule à manqué", name_plural="Moules à manqué")
    )
    eq_fouet = db.save_equipment(Equipment(name="Fouet", name_plural="Fouets"))
    db.save_equipment(Equipment(name="Mandoline"))  # inutilisé

    db.save_technique(
        Technique(
            code="BRUNOISE",
            title="Brunoise",
            description="<p>Couper en petits dés.</p>",
        )
    )
    db.save_technique(
        Technique(
            code="JULIENNE",
            title="Julienne",
            description="<p>Couper en fines lamelles. [TECH:BRUNOISE]</p>",
        )
    )

    db.save_recipe(
        Recipe(
            code="GATEAU",
            name="Gâteau au chocolat",
            difficulty=2,
            prep_time=30,
            wait_time=45,
            description="<p>Mélanger les ingrédients. [TECH:BRUNOISE]</p>",
            comments="<p>Excellent avec de la crème. [RECIPE:TARTE]</p>",
            source_id=source.id,
            categories=[cat_dessert.id],
            ingredients=[
                RecipeIngredient(
                    recipe_code="GATEAU",
                    position=0,
                    quantity="200",
                    unit_id=unit_g.id,
                    separator="de",
                    ingredient_id=ing_farine.id,
                ),
                RecipeIngredient(
                    recipe_code="GATEAU",
                    position=1,
                    quantity="100",
                    unit_id=unit_ml.id,
                    separator="de",
                    ingredient_id=ing_sucre.id,
                    suffix="vanillé",
                ),
            ],
            equipment=[
                RecipeEquipment(
                    position=0,
                    prefix="2",
                    equipment_id=eq_moule.id,
                    equipment_plural=True,
                    suffix="de 24 cm",
                ),
                RecipeEquipment(position=1, equipment_id=eq_fouet.id),
            ],
        )
    )
    db.save_recipe(
        Recipe(
            code="TARTE",
            name="Tarte aux pommes",
            difficulty=1,
            prep_time=20,
            wait_time=40,
            description="<p>Préparer la pâte brisée.</p>",
            categories=[cat_entree.id],
            equipment=[RecipeEquipment(position=0, equipment_id=eq_fouet.id)],
        )
    )

    db.set_globals({"site_title": "Site de test"})
    db.save_site_banner(
        SiteBanner(position="left", width=50, mime_type="image/png", data=_png(40, 20))
    )

    db.disconnect()

    assert db_path.exists()
