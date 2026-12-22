Database schema
===============

Tables of the recipe database and their relations.  The schema is the same for
SQLite, MariaDB and PostgreSQL; it is defined in
:mod:`pbrecipe.database.schema`, which is the reference for column sizes and
default values.

Each time a database is opened or exported,
:meth:`pbrecipe.database.database.Database.create_schema` creates the missing
tables and the columns it knows how to add.  A database that still lacks columns
after that is refused as incompatible.

.. mermaid::

   classDiagram
       class categories {
           int id PK
           string name
       }
       class units {
           int id PK
           string name
           string name_plural
       }
       class ingredients {
           int id PK
           string name
           string name_plural
       }
       class equipment {
           int id PK
           string name
           string name_plural
       }
       class sources {
           int id PK
           text name
           string shortcut
       }
       class techniques {
           string code PK
           string title
           text description
       }
       class difficulty_levels {
           int level PK
           string label
           bool hide_label
           string mime_type
           blob data
       }
       class globals {
           string key PK
           text value
       }
       class site_banner {
           int id PK
           string position
           int width
           int height
           string mime_type
           blob data
       }
       class recipes {
           string code PK
           string name
           int difficulty
           string serving
           int prep_time
           int wait_time
           int cook_time
           text description
           text comments
           int source_id FK
       }
       class recipe_categories {
           string recipe_code FK
           int category_id FK
       }
       class recipe_ingredients {
           int id PK
           string recipe_code FK
           int position
           string prefix
           string quantity
           int unit_id FK
           bool unit_plural
           string separator
           int ingredient_id FK
           bool ingredient_plural
           string suffix
       }
       class recipe_equipment {
           int id PK
           string recipe_code FK
           int position
           string prefix
           int equipment_id FK
           bool equipment_plural
           string suffix
       }
       class recipe_media {
           int id PK
           string recipe_code FK
           int position
           string code
           string mime_type
           blob data
       }

       recipes "0..*" --> "0..1" sources : source_id
       recipes "1" --> "0..*" recipe_categories
       categories "1" --> "0..*" recipe_categories
       recipes "1" --> "0..*" recipe_ingredients
       units "0..1" --> "0..*" recipe_ingredients : unit_id
       ingredients "0..1" --> "0..*" recipe_ingredients : ingredient_id
       recipes "1" --> "0..*" recipe_equipment
       equipment "0..1" --> "0..*" recipe_equipment : equipment_id
       recipes "1" --> "0..*" recipe_media

``techniques``, ``globals`` and ``site_banner`` are not linked to any other
table; techniques are referenced from the texts by ``[TECH:CODE]`` markers.
``difficulty_levels`` is linked to ``recipes`` by value only
(``recipes.difficulty`` = ``difficulty_levels.level``), without a foreign key.

The tables used by the generated website are described in :ref:`php-database-view`.
