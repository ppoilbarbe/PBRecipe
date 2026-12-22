User Guide
==========

.. contents::
   :local:
   :depth: 2

Overview
--------

PBRecipe lets you manage culinary and cocktail recipes in a structured
database.  Each recipe is composed of:

- a title, category, difficulty, source and optional notes
- a list of ingredients with quantities and units
- preparation steps written in a rich-text HTML editor
- optional media (photos)

From the database, PBRecipe can generate a set of PHP files that constitute a
complete, autonomous web application ready to be deployed on any PHP-capable
server.

Installation
------------

Prerequisites
~~~~~~~~~~~~~

- Python 3.12 or later
- `pixi <https://pixi.sh>`_ (recommended) — see ``pyproject.toml``
- One of the supported database backends:

  - **SQLite** — no server required; suitable for single-user use
  - **MariaDB / MySQL** — recommended for shared or networked use
  - **PostgreSQL** — alternative relational backend

Create the pixi environment::

    pixi install

Install the package in editable mode::

    make install

Launching the application
--------------------------

::

    make run

or directly::

    python -m pbrecipe [FICHIER] [options]

Command-line options
~~~~~~~~~~~~~~~~~~~~

``FICHIER``
    Path to the YAML configuration file to open on start-up.  If omitted,
    PBRecipe opens the last used configuration or shows an empty state.

``--config-dir DIRECTORY``
    Redirect all configuration files (``app.yaml``, ``dialog_dirs.yaml``) to
    *DIRECTORY* instead of the platform default
    (``~/.config/pbrecipe`` on Linux, ``~/Library/Preferences/pbrecipe`` on
    macOS, ``%APPDATA%\pbrecipe`` on Windows).  Useful during development to
    avoid overwriting the real configuration.

``--export-php [DIRECTORY]``
    Generate the PHP export without opening the GUI.  If *DIRECTORY* is
    omitted, the directory configured in the YAML file is used.

``--export-yaml [FILE]``
    Export all recipes to a YAML file without opening the GUI.  If *FILE* is
    omitted, the path configured in the YAML file is used.

Database configuration
-----------------------

On first launch, PBRecipe displays the database configuration dialog.  Fill in:

- **Engine** — ``sqlite``, ``mysql`` or ``postgresql``
- **Host / Port** — for MySQL/PostgreSQL (ignored for SQLite)
- **Database name** — for SQLite, the path to the ``.db`` file
- **User / Password** — for MySQL/PostgreSQL

The configuration is saved in the YAML file (``app.yaml``).  PBRecipe creates
the schema automatically on first connection.

Managing reference data
-----------------------

Before adding recipes, populate the reference tables via the **Référentiels** menu:

Categories
~~~~~~~~~~

Each recipe belongs to one category (e.g. *Entrées*, *Cocktails*).  The
category list dialog lets you add, rename and delete categories, and control
whether the category label is shown in the web export.

Difficulties
~~~~~~~~~~~~

A difficulty level (e.g. *Easy*, *Medium*, *Expert*) is optional for each
recipe.

Units
~~~~~

Units are used for ingredient quantities (e.g. *g*, *cl*, *tbsp*).  A unit can
have a singular and plural form for display purposes.

Ingredients
~~~~~~~~~~~

Ingredients are shared across recipes.  Each ingredient belongs to a category
and can have a plural form.

Equipment
~~~~~~~~~

The equipment list holds the known kitchen equipment (e.g. *whisk*, *springform pan*)
that recipes can require.  Like an ingredient, each item has a singular and
an optional plural form.

Techniques
~~~~~~~~~~

Techniques are short preparation methods referenced from recipe steps (e.g.
*brunoise*, *bain-marie*).

Sources
~~~~~~~

A source (book, website, person) can be attached to a recipe to track its
origin.

Recipes
-------

Creating a recipe
~~~~~~~~~~~~~~~~~

Click **Nouvelle recette** or press :kbd:`Ctrl+R`.  Fill in:

- **Title** — required
- **Category**, **Difficulty**, **Source** — selected from drop-down lists
- **Quantité** — number of servings
- **Preparation / Rest / Cooking time** — in minutes

Adding ingredients
~~~~~~~~~~~~~~~~~~

The ingredient list editor allows you to add rows with:

- ingredient name (auto-completed from the database)
- quantity (numeric)
- unit (selected from the unit list)
- optional note (e.g. *finely chopped*)

Ingredients can be reordered by dragging rows.

Listing the equipment
~~~~~~~~~~~~~~~~~~~~~

The **Matériel** tab lists the equipment needed for the recipe and works like
the ingredient list.  Each row has a prefix (e.g. *2*), the equipment, a **Pl.**
checkbox to use its plural form, and a suffix (e.g. *of 24 cm*).  Rows are added
with **+**, removed with **−** and reordered by dragging.  On the web site, the
equipment is shown to the right of the ingredients (if any).

Writing preparation steps
~~~~~~~~~~~~~~~~~~~~~~~~~

Steps are written in the embedded **HTML editor**, which provides:

- bold, italic, underline formatting
- paragraph / heading styles (Normal, H1–H3)
- hyperlinks
- undo / redo

Writing comments
~~~~~~~~~~~~~~~~

The **Commentaires** tab (below the preparation steps) holds a second rich-text
field for personal notes, variations, wine pairings, etc.

Spell checking
~~~~~~~~~~~~~~

Click the **Vérifier…** button (or press :kbd:`F7`) in the recipe editor to open
the spell-check panel.  PBRecipe supports two backends, configured in
**Outils → Préférences du programme** :

- `Grammalecte <https://grammalecte.net/>`_ — French grammar and spell checker;
  install with ``pip install pygrammalecte``
- `LanguageTool <https://languagetool.org/>`_ — multilingual checker via a remote
  server (public API or self-hosted); install the Python wrapper with
  ``pip install language-tool-python``

Grammalecte takes priority when both are enabled.  The spell-check window is
non-modal; it reports each error with its line number and suggested corrections.

For LanguageTool, the preferences also accept two comma-separated lists to
silence false positives:

- **Règles désactivées** — LanguageTool rule identifiers sent to the server
  as disabled rules; each error in the report shows its rule identifier
  (*règle : …*);
- **Mots ignorés** — words or expressions (case-insensitive); any error whose
  flagged text is exactly one of them is dropped from the report.

Media
~~~~~

The **Media** tab displays photos attached to the recipe.  Photos are stored
in the database as binary blobs.

Saving and discarding
~~~~~~~~~~~~~~~~~~~~~

- :kbd:`Ctrl+S` — save the current recipe
- :kbd:`Escape` or clicking another recipe — prompts to save, discard or cancel

Consistency check
-----------------

**Référentiels → Vérifier la cohérence** scans the entire database for broken
cross-references and reports them grouped by context (recipes, techniques,
global presentation field):

- ``[IMG:RECIPE:CODE]`` — image code not found in the recipe's media list
- ``[IMG:CODE]`` — old single-argument format (should be ``[IMG:RECIPE:CODE]``)
- ``[RECIPE:CODE]`` — reference to a recipe that does not exist
- ``[TECH:CODE]`` — reference to a technique that does not exist

Each issue shows the marker type, the unresolved code, and the field where it
was found (description, commentaires, présentation).  If no issues are found,
an information dialog confirms that the database is consistent.

Globals
-------

**Outils → Contenu et apparence…** manages the content shared by the whole site:

- **Présentation** — text shown at the top of the home page, in a block that
  visitors can collapse (their browser remembers the choice);
- **Bannière/logo** — image shown with that text.  *Définir…* picks an image
  file and *Retirer* removes it; the image can be placed above, to the left or
  to the right of the text.  Its width and height are given in percent of the
  image's own size (100 = actual size, 0 = automatic: with a single value the
  proportions are kept), and the dimensions before and after applying the
  percentages are shown.  An image narrower than the frame is centred above the
  text; an image shorter than the text is centred vertically beside it.  The
  preview uses the presentation text as currently edited and is only an
  approximation of the browser rendering;
- **Libellés** — application and site labels (site title, etc.);
- **Médias** — maximum image sizes and JPEG quality.

Changes, including the image, are stored in the database when the dialog is
validated with *OK*.

PHP web export
--------------

**Fichier → Export PHP** (or ``--export-php``) generates a set of PHP files in
the configured output directory.  The export includes:

- ``index.php`` — single entry point for all pages (listing, search, recipe,
  technique)
- ``media.php`` — serves the images stored in the database
- ``lib/`` — PHP code, not directly accessible from a browser:

  - ``config.php`` — generated configuration (DB credentials, site settings)
  - ``db.php`` — database connection
  - ``recipe.php`` — recipe queries and search
  - ``display.php`` — HTML rendering
  - ``search.php`` — search form
  - ``technique.php`` — technique loading and rendering

- ``css/`` and ``js/`` — style sheets and scripts, including Tom Select
- ``media/`` — image cache, filled by ``media.php``

The generated site requires only PHP 7.4+ and a database accessible from the
web server; no framework is needed.

YAML import / export
--------------------

**Fichier → Exporter YAML** (or ``--export-yaml``) serialises all recipes to a
single YAML file.  The same file can be used to seed a fresh database or
transfer data between instances.

Makefile targets
----------------

.. code-block:: none

    make help          Show all available targets
    make run           Launch PBRecipe
    make test          Run Python test suite
    make test-php      Run PHP test suite
    make coverage      Run tests and open HTML coverage report
    make lint          Check code style (ruff)
    make format        Auto-format source code
    make docs          Build HTML documentation
    make docs-live     Build docs with live reload
    make live-test     Serve a local PHP export (PREFIX=/path PORT=8080)
    make dist          Build a standalone executable (PyInstaller)
    make srcdist       Build a source distribution
    make bump-release  Bump the release counter (2026.5 → 2026.6)
    make bump-year     Start a new year (2026.x → 2027.1)
