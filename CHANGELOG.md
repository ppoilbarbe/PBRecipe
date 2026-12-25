# Changelog

All notable changes to this project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to **YYYY.x** versioning (calendar year + sequence).

## [Unreleased]

### Added

- **CI**: failed jobs are re-run automatically when GitHub had no runner
  available (frequent with macOS arm64), up to 10 attempts in total.

## [2026.16] — 2026-12-24

### Added

- **Content and appearance — "Bannière/logo" tab** (#3): an image can be shown
  with the presentation text on the home page of the PHP site, above, to the
  left or to the right of it, with an optional display width and height, in
  percent of the image's own size (0 = auto). The tab shows the image dimensions
  before and after the percentages are applied, and has a live preview using the
  presentation text being edited, even unsaved.
- **Database**: new `site_banner` table holding the image and its settings. It
  is created automatically when an existing database is opened or exported. A
  PHP site exported with this version needs the upgraded database.
- **YAML export/import**: the banner is included (`site_banner` key).
- **PHP site**: `media.php?banner=…` serves the banner; the position is only a
  CSS class (`banner-above`, `banner-left`, `banner-right`). The banner is
  centred horizontally above the text, vertically beside it, and always above
  the text on narrow screens.
- **Text of recipe and technique links** (#4): `[RECIPE:CODE:text]` and
  `[TECH:CODE:text]` show the given text instead of the recipe name or technique
  title. The [RECETTE] and [TECH] buttons of the editor have a "Texte affiché"
  field, filled with the selected text. The PHP site must be exported again.
- **PHP site — images on touch screens** (#6): touching a recipe image enlarges
  it, touching anywhere closes it without activating what is underneath. An
  image used as a link still follows the link. Images can also be enlarged with
  the keyboard (Tab, Enter, Esc). Nothing changes with a mouse. The PHP site
  must be exported again.
- **PHP site — description**: the "Description du site web" label, unused until
  now, is written in the `<meta name="description">` tag of the home and search
  pages, for search engines. Not in integration mode, where the host site writes
  the page header. The PHP site must be exported again.

### Changed

- **PHP site — presentation block**: open by default instead of collapsed; the
  visitor's choice to collapse or reopen it is remembered by the browser
  (`localStorage`), separately for each recipe site of the same domain.
- **Consistency check**: much faster on large databases, as is the PHP export
  from the GUI, which runs it first. Recipe texts and image codes are now read
  with one query each, instead of loading every recipe with its images.
- **Documentation**: the database schema diagram moves from the README to a new
  developer page of the Sphinx documentation, next to the API reference; the
  missing `sources.shortcut` column is added.

### Removed

- **Content and appearance — labels**: five fields that had no effect are
  removed: application window title, singular and plural names of the recipes,
  and singular and plural category labels. The title bar still shows the name of
  the recipe database.

### Fixed

- **YAML export/import — sources**: the shortcut of the sources is now included;
  it was lost when restoring a backup. Older files are still accepted, but
  earlier versions cannot read the sources of the new files correctly.
- **PHP site — browser cache**: the addresses of the scripts and style sheets
  now include a version that follows their content; browsers could keep using
  the old files after an export (#6). In integration mode, the host site loads
  `recipes.css` itself and must do the same.
- **PHP site on PostgreSQL**: reading the site labels and presentation used
  MariaDB-only quoting, a syntax error on PostgreSQL that broke every page.
- **PHP site — page title**: the browser tab of the home, search and technique
  pages now shows the configured site title instead of always "Mes Recettes";
  special characters in it are escaped.
- **Documentation**: wrong menu names, list of exported files, Python export
  example and page structure diagrams; missing modules added to the API
  reference.
- **User guide**: the four link and image buttons of the text editor ([LIEN],
  [RECETTE], [IMG], [TECH]) are now described in a dedicated section (#4), and
  the list of editor functions is corrected.

## [2026.15] — 2026-12-21

### Added

- **LanguageTool — false positives**: two new Preferences fields, a list of
  disabled rule identifiers (sent to the server) and a list of ignored words
  (filtered from the report, case-insensitive).
- **LanguageTool — report**: each error now shows its rule identifier, so it
  can be added to the disabled rules.

### Changed

- **GitHub issue templates**: the Markdown bug report and feature request
  templates are replaced by YAML issue forms (required fields, drop-down lists
  for system, installation, database and affected area); blank issues are
  disabled in favour of a link to the user guide.

## [2026.14] — 2026-12-16

### Changed

- **README**: download table and launch instructions now use the actual
  release file names, which include the OS and architecture.

### Removed

- **Releases**: the bare macOS executable (`pbrecipe-macos-arm64`) is no
  longer published; the zipped `PBRecipe.app` already contains it.

## [2026.13] — 2026-12-16

### Fixed

- **PHP export**: on phones in portrait mode, the recipe photo no longer
  overflows the recipe frame. The default `<figure>` margins (browser or host
  site stylesheet) are now reset in `recipes.css` for the hero image and the
  gallery thumbnails.

## [2026.12] — 2026-10-04

### Added

- **Equipment reference list**: new `equipment` table holding the known
  kitchen equipment with singular and plural names (like ingredients),
  managed from *Référentiels → Matériel…* and the reference toolbar
  (`kitchen-utensils.svg` icon, synced from PBIcons). Each recipe can list
  the equipment it needs (new `recipe_equipment` table: ordered rows with
  prefix, equipment, plural flag and suffix); both tables are created
  automatically when an existing database is opened.
- **Recipe editor**: new *Matériel* tab between *Ingrédients* and
  *Réalisation*, working like the ingredient list: rows with prefix,
  equipment, *Pl.* checkbox and suffix, +/− buttons, drag-and-drop
  reordering. Recipe copy duplicates the equipment rows.
- **YAML export/import**: equipment reference list (`name`/`name_plural`)
  and per-recipe equipment rows; missing equipment is created on import.
- **PHP export**: equipment filter on the home page (Tom Select
  multi-select `eq[]` with OR/AND toggle `eq_mode`, offering only equipment
  used by at least one recipe, by singular name). The recipe card shows the
  equipment (prefix, singular or plural name, suffix) to the right of the
  ingredients: the row now holds 0 to 3 columns (hero image,
  ingredients, equipment) depending on available content. New
  `equipment_label` and `search_by_equipment` strings in *Contenu et
  apparence*.

### Fixed

- **PHP: database errors**: a database error (site and database from
  different PBRecipe versions, e.g. `no such table: recipe_equipment`, or a
  failed connection) no longer ends in PHP's raw *Fatal error: Uncaught
  PDOException…*. `index.php` catches it and shows a readable message with
  a hint (re-open the database with PBRecipe then re-export the site, or
  check the connection parameters), with HTTP status 500; the technical
  message goes to the server log and is displayed only when `SITE_DEBUG` is
  enabled. `db_connect()` now throws `DbConnectionError` instead of calling
  `die()`, and `media.php` answers 500 without output.
- **Unhandled database errors in the GUI**: a SQLAlchemy error raised in a
  Qt slot (e.g. a database whose schema is incompatible with this version)
  was only printed on the console, leaving the program running with empty
  views and inactive actions. It is now logged, shown in an error dialog
  (short message, full SQL error in the details), and the program quits.
- **Incompatible database detected on opening**: after creating missing
  tables and applying the known column migrations, `create_schema()` now
  checks that every existing table has all the columns of the current schema
  and raises `SchemaMismatchError` listing the missing ones. The GUI shows
  a *Base incompatible* error then quits (at startup, the main window is not
  even shown) instead of failing later on the first query; headless exports
  exit with an error, and `--check-connect` reports the missing columns.
- **Recipe copy**: the *Pl.* (plural) checkboxes of the ingredients were
  lost when copying a recipe; all ingredient row fields are now copied.

- **PHP search, AND mode**: the category and ingredient filters in AND mode
  never matched anything on SQLite, because the expected count was bound as
  a string (`COUNT(DISTINCT …) = '2'` is always false in SQLite). The count
  is now inlined as an integer (also used by the new equipment filter).
- **Headless exports** (`--export-yaml`, `--export-php`): the database
  schema is now brought up to date before exporting, as when opening the
  database in the GUI (missing tables and columns are created). Previously a
  database not yet reopened in the GUI after an upgrade could make the YAML
  export fail or produce a PHP site querying missing tables/columns. An empty
  or foreign database is now refused with an explicit error instead of
  failing on the first query.

### Changed

- **Reference dialogs and row editors refactored**: units, ingredients and
  equipment share one singular/plural list dialog (`PluralListDialog`);
  ingredient and equipment rows share one row-editor base
  (`ui/_row_list_editor.py`: drag handle, +/− buttons, drag-and-drop,
  reference combos). Recipe child rows are loaded/saved by shared database
  helpers, and YAML import shares the singular/plural list import and the
  on-the-fly creation of missing references. In PHP, the category,
  ingredient and equipment filters share `get_used_references()`,
  `link_filter()` and `render_multi_filter()` (also used by difficulty and
  sources), and ingredient and equipment display share `pick_name()` and
  `render_named_item()`.
- **Build system**: migrated from Conda (`environment.yml`) to
  [pixi](https://pixi.sh) — `pyproject.toml` now carries the full
  `[tool.pixi.*]` manifest (conda-forge dependencies + the editable PyPI
  install of the project itself) and `pixi.lock` pins every dependency
  per-platform. `make venv` installs pixi itself if absent and syncs the
  environment; all other Makefile targets are unchanged (`CONDA_RUN` now
  wraps commands with `pixi run` instead of `conda run -n pbrecipe`). CI
  (`.github/workflows/ci.yml`) swaps `conda-incubator/setup-miniconda` for
  `prefix-dev/setup-pixi` across all four jobs. The local `php-syntax`
  pre-commit hook switches from `language: conda` to `language: system`,
  relying on the PHP provided by the pixi environment.
- **Icons**: `make icons` (which generated `pbrecipe.ico`/`pbrecipe.icns`
  from the source PNG via `tools/make_icons.py` and Pillow) is replaced by
  `make update-icons`, which syncs both the app icon (`pbrecipe.ico`,
  `pbrecipe.icns`, `pbrecipe-128x128.png`, `pbrecipe-512x512.png`) and the
  toolbar/action SVG icons byte-for-byte from the PBIcons reference project
  (local checkout or GitHub), via the new `tools/update_icons.py`. Pillow is
  no longer a build dependency.
- **Toolbar icons**: `delete.svg`, `duplicate.svg`, `help-about.svg`,
  `open.svg` and `preferences-system.svg` refreshed from PBIcons, dropping a
  stale `style="width:100%;height:100%"` override no longer present upstream.

### Removed

- `tools/make_icons.py` and the unused source image
  `resources/icons/pbrecipe-1024x1024-orig.jpg` (superseded by the icon
  files now synced directly from PBIcons).

## [2026.11] — 2026-08-03

### Added

- **PHP recipe page**: the ingredient prefix, separator and suffix fields
  now allow `<b>`, `<i>` and `<u>` formatting tags (and their closing
  counterparts only); any other markup is escaped as plain text.

### Changed

- **Ingredient prefix/separator/suffix**: max length raised from 20/30/30 to
  60 characters, unified under a single `MAX_INGREDIENT_AFFIX` constant.
  Existing databases have their `recipe_ingredients` columns widened
  automatically on the next open.

### Fixed

- **Ingredient list editor**: quickly navigating the recipe list with the
  "Ingredients" tab selected no longer spawns a cascade of stray top-level
  windows, one per discarded ingredient row. `IngredientListEditor` used to
  drop rows via `setParent(None)`, which turns a still-visible `QWidget`
  into an independent top-level window instead of hiding it; rows are now
  detached from the layout and hidden before being scheduled for deletion.
- **Ingredient list editor**: switching between recipes could take up to
  ~1s, scaling with both the recipe's ingredient count and the total number
  of ingredients/units in the database. Each ingredient/unit `QComboBox`
  used Qt's default `AdjustToContentsOnFirstShow` size policy, which
  measures every item's text width on first display; replaced with
  `AdjustToMinimumContentsLengthWithIcon`, since the actual width is
  already governed by the row layout's stretch factors.

## [2026.10] — 2026-07-17

### Added

- **README**: link to the published documentation on Read the Docs.
- **Media dialog**: double-clicking a thumbnail in the "Gestion des médias"
  window now opens a resizable preview showing the image at full size,
  scaled to fit the window.
- **Source shortcut**: sources can now have an optional short display text.
  When set, it is shown instead of the full source text in the recipe
  editor's source combobox and in the PHP search page's source filter; the
  full recipe page keeps showing the complete original source text either
  way.
- **Toolbar icon size preference**: a new setting (0 = Qt default, or 16 to
  64 px) controls the icon size of the main window's toolbar buttons,
  applied immediately when saved.

### Fixed

- `docs/conf.py`: the `## [Unreleased]` section of `CHANGELOG.md` was
  dropped by the RST changelog generator except for its orphaned
  `### Added`/`### Changed`/... subheadings, which were emitted without
  content and at an incorrect nesting level. `[Unreleased]` is now
  recognised like a dated release and included only when it has actual
  content.

## [2026.9] — 2026-07-07

### Added

- **Documentation icon**: the Sphinx docs now display the app's own icon as
  logo and favicon, copied at build time from
  `src/pbrecipe/resources/icons/pbrecipe-512x512.png` so the artwork has a
  single source of truth.
- **`live-test` Makefile target**: serves a local PHP export for manual
  testing.
- **"No group" search toggle**: a checkbox next to the search field switches
  the home page from a category-grouped listing to a flat, alphabetically
  sorted list, taking less vertical space.

### Fixed

- **PyInstaller build**: bundled `language_tool_python`'s missing
  `integrity.toml`/`logging.toml` data files (read via `importlib.resources`
  at import time, which broke the module entirely in the frozen build), and
  pinned the conda-provided OpenSSL libraries so they take precedence over
  the system copies bundled by PySide6's Qt hook, fixing HTTPS connections
  (including the LanguageTool remote check).

## [2026.8] — 2026-07-01

### Added

- **Media manager**: new dialog (`Tools → Médias…`) listing all media in the database
  with thumbnail, code, type (JPEG, PNG, MP4…), dimensions, size, resize and
  JPEG-convert buttons (greyed out for non-image files).
- **Drag & drop on the Media tab**: dropping an image file opens the code-entry dialog
  directly, equivalent to clicking "Ajouter".
- **Icon overhaul**: all SVG icons reviewed and renamed to kebab-case; `ref_`,
  `recipe_` and `db_` prefixes removed. New icons: `new`, `open`, `save`, `medias`,
  `help-about`, `preferences-system`. Icons added to: Nouvelle base, Ouvrir,
  Enregistrer, Médias, Préférences du programme, À propos.
- **Multi-tier licensing**: Python → GPL v3, PHP → AGPL v3, icons → CC BY-NC-SA 4.0.
  SPDX headers added to all source files. `LICENSE-AGPL` and `LICENSE-CC-BY-NC-SA`
  files added. About dialog updated to display the three-tier licence breakdown.
- **Configurable JPEG quality**: new "Qualité JPEG" spinner (1–100 %, default 85 %)
  in `Content and appearance → Médias → Médias des recettes`, stored in the DB
  globals table. Applied to every JPEG write: image import, resize and → JPEG
  conversion in the media manager.

### Changed

- **Performance — recipe navigation**: image references for the HTML editors are
  now loaded once per database session instead of on every recipe click, eliminating
  multi-second delays when the database contains many large media files.
- **Performance — image BLOBs**: the image picker (`[IMG]` button in the HTML editor)
  now loads BLOBs on demand (one entry at a time, when the user selects an image for
  preview) instead of fetching all BLOBs upfront. `list_all_media_keys()` and
  `get_media_data()` added to `Database`.

## [2026.7] — 2026-06-25

### Fixed

- Linux bundle: Ubuntu is now explicitly set as the application font after
  registering bundled fonts. The bundled `libfontconfig.so` has its default
  config path hardcoded to the build machine's conda prefix, which does not
  exist on target machines; fontconfig therefore fails silently and Qt falls
  back to an unpredictable font. Forcing Ubuntu bypasses fontconfig for font
  selection; rendering settings (anti-aliasing, hinting) are still inherited
  from `/etc/fonts/fonts.conf` via the runtime hook's generated `fonts.conf`.

### Added

- **LanguageTool remote server**: new option in Preferences to use LanguageTool
  without Java or a local download. Supports the public API (`api.languagetool.org`,
  default when the URL field is empty) and any self-hosted server (e.g. Docker).
  The URL field is disabled when the checkbox is unchecked; an HTML tooltip describes
  the public API rate limits and the Docker self-hosting alternative. When neither
  Grammalecte nor LanguageTool is enabled, clicking "Vérifier…" shows an informational
  dialog inviting the user to enable a checker in Preferences.
- **LanguageTool — connection error**: when the server is unreachable or the URL is
  wrong, the spell-check window displays a clear error message (yellow banner) with
  a contextual hint (network issue for the public API; start command for a local
  server). No traceback is shown to the user.
- **Spell check — line numbers**: each reported error now shows the line number in
  the source text (both Grammalecte and LanguageTool).
- **Tools menu**: "Paramètres de la base…", "Présentation et libellés…" and
  "Préférences du programme…" moved from the File menu to a new "&Outils" menu,
  between "Référentiels" and "Aide".
- **Sphinx documentation** (`docs/`): user guide, Python API reference (autodoc),
  and PHP web export documentation (overview, routing, marker syntax, CSS reference,
  library reference, YAML backup, DOM structure pages with 11 Mermaid diagrams);
  RST files for changelog and DOM pages are regenerated from their Markdown sources
  at build time by `docs/conf.py`.
- **Mermaid diagrams** in DOM pages: rendered via `sphinxcontrib-mermaid`; node
  labels with line breaks use `<br/>` (was `\n`, rendered literally); click-to-zoom
  lightbox with zoom-in / zoom-out / reset buttons and keyboard shortcuts.
- **ReadTheDocs** (`.readthedocs.yaml`): configuration for automated hosted builds.
- **CI — `docs` job**: builds HTML documentation and uploads it as a workflow
  artifact; runs after the `test` job.
- **`make docs`** / **`make docs-live`**: build documentation locally, with optional
  live-reload via `sphinx-autobuild`.

### Changed

- Documentation translated to English: README, CHANGELOG, SPECS, CLAUDE.md.
- README: database schema diagram replaced with `classDiagram` (Mermaid) and updated
  to include all missing columns (`name_plural`, `hide_label`, `unit_plural`,
  `ingredient_plural`) and the `globals` table.
- **Preferences — Grammalecte**: checkbox label changed from "Utiliser Grammalecte
  en priorité" to "Utiliser Grammalecte"; tooltip updated to mention that Grammalecte
  handles French text only; "Installer / Mettre à jour" button is disabled when the
  checkbox is unchecked.
- **Preferences — LanguageTool**: status label added showing whether the
  `language-tool-python` module is installed and which version, consistent with the
  Grammalecte section.
- `language-tool-python>=3.0` added to dev dependencies (`pyproject.toml`) and to
  PyInstaller hidden imports (`pbrecipe.spec`); minimum version set to 3.0 (API
  change: `errorLength` → `error_length`).

## [2026.6] — 2026-06-23

### Added

- **`--config-dir DIRECTORY` option**: redirects all configuration
  (`app.yaml`, `dialog_dirs.yaml`) to an alternative directory. Intended for
  development to avoid overwriting the real configuration.
- **Makefile targets `bump-release` / `bump-year` / `bump-set VERSION=YYYY.x`**:
  increment the version in `src/pbrecipe/__init__.py` and `pyproject.toml`
  via `tools/bump_version.py`.
- **Cross-platform configuration directory** (`config/_config_root.py`):
  Linux (`$XDG_CONFIG_HOME/pbrecipe` or `~/.config/pbrecipe`),
  macOS (`~/Library/Preferences/pbrecipe`),
  Windows (`%APPDATA%\pbrecipe`).

### Changed

- **Spell check — internal references**: `[RECIPE:CODE]` and `[TECH:CODE]` markers
  are replaced by the recipe or technique title before being sent to the checker,
  instead of being simply removed (which caused truncated sentences and false positives).
- **Spell check window — persistent geometry**: position and size stored in the YAML
  configuration file (integers), restored on next open.
- **Spell check window — focus**: opening and updating content no longer steals focus
  from the main window.
- **Spell check window — close**: automatically closes when the main window closes.
- **Standalone `GeometryMixin`**: no longer requires an `app_config` parameter; the
  mixin reloads the configuration itself as needed.
- **Recipe list position**: scroll position is preserved when saving a recipe (no more
  unwanted scroll-to-top).
- **Save / Cancel / Discard dialogue**: fixed three anomalies when clicking a recipe
  while another has unsaved changes — selection, highlight and display are now
  consistent for all three buttons.
- **HTML editors**: visual spacing between paragraphs doubled (CSS `margin: 0.5em 0`)
  to improve readability; stored content is unchanged.
- **Direct HTML editing**: non-breaking spaces (`&nbsp;`) are no longer converted to
  regular spaces when validating the HTML source dialogue (Qt serialised non-breaking
  spaces as `\xa0` which `QPlainTextEdit` lost; the fix normalises to `&nbsp;` before
  display).
- **"À propos" dialogue**: version is read from `pbrecipe.__version__`
  (declared in `__init__.py`) instead of `importlib.metadata`, consistent with
  version management in PBRenamer.
- **Version**: `pyproject.toml` and `__init__.py` aligned to `2026.6` (were at `0.1.0`).

### Fixed

- Linux bundle: identical fonts between the local build and the CI build. The
  `fonts.conf` embedded by PyInstaller contained absolute paths to the conda
  environment of the build machine; on another machine, those paths are not found
  and Qt fell back to system fonts only.
  Fix: conda fonts (`fonts-conda-ecosystem`: Ubuntu, DejaVu, Inconsolata,
  SourceCodePro) are now included in the bundle via `pbrecipe.spec`, and a runtime
  hook (`hooks/pyi_rth_fonts.py`) generates a portable `fonts.conf` pointing to
  `_MEIPASS/fonts/` at frozen binary startup.

## [2026.5] — 2026-06-23

### Added

- **Recipe list filter**: text field below the list, case- and diacritics-insensitive
  (e.g. "gateau" finds "Gâteau au chocolat"). The filter persists across refreshes
  without hiding the recipe selected by code.
- **F7 shortcut** on the "Vérifier…" button in the recipe editor and in the technique
  edit dialogue (standard word-processor shortcut: LibreOffice, Word…).
- **Difficulty levels — "Masquer le libellé" checkbox** in `DifficultyDialog`: displays
  the icon alone; label visible only in the tooltip on hover.
- PHP: Tom Select vendored (`css/tom-select.min.css` + `js/tom-select.min.js`);
  updated via `make update-vendors`.
- PHP: search form — category, ingredient and source passed as `<select multiple>`
  with Tom Select; each filter offers an OR/AND radio (`.search-mode-toggle`).
  AND logic between dimensions; source multi-selects in AND mode always return 0 results
  (source_id is a direct 1:1 FK on recipes).
- `make run ARGS="…"`: pass CLI arguments to the program (e.g. `ARGS="--debug"`).
- `Makefile`: `update-vendors` target — downloads the latest Tom Select version
  from jsDelivr.
- Regression tests:
  - `tests/test_spellcheck.py` (37 tests) — `_html_to_plain` and `_patch_pygrammalecte`
    (JSON fix, NBSP, spell suggestions)
  - `tests/test_recipe_filter.py` (14 tests) — `MainWindow._normalize_filter`
  - 17 new Python test files (321 tests total); coverage 20% → 91%.
- **PHP coverage**: `make coverage` generates an HTML report for PHP code
  (`htmlcov/php/index.html`) via Xdebug (`XDEBUG_MODE=coverage`); coverage limited to
  `lib/` modules. Automatically detects the available driver: conda PHP (ideal), system
  PHP with Xdebug (fallback), or graceful skip with warning if no driver is present (CI).
- `argparse_qt.py`: parsing of Qt options (`--style`, `--platform`, `--display`, etc.)
  from the command line, imported from PBRenamer.
- **PyInstaller bundle**: `pygrammalecte` and `grammalecte` (modules + dictionaries
  `graphspell/_dictionaries/`) included in the executable.
- `README.md`: **Development** section documenting system prerequisites for PHP coverage
  (`php-xdebug`, `php-xml`, `php-sqlite3`) and the future migration to conda.

### Changed

- Spell check: **non-modal window** — remains open while editing text; a second click
  on "Vérifier…" updates the content without opening a new window.
- Spell check (Grammalecte): **spell suggestions enabled** (`bSpellSugg=True`) — e.g.
  "cannelle" suggested for "canelle".
- Spell check: switched from `get_plain_text()` to `get_html()` + `_html_to_plain()`
  to preserve non-breaking spaces (`\xa0`) when sending to the checker.
- PHP: `media.php` moved from `lib/` to the export root (`.htaccess` protects all of
  `lib/`; `media.php` must be directly accessible by the browser).
- `Makefile`: `designer` target removed (unused).
- Tests: `grammalecte_info()` and `_run_with_suggestions()` marked `# pragma: no cover` —
  running the full Grammalecte engine under coverage multiplies runtime by ×250; tests
  that build `PreferencesDialog` now mock `grammalecte_info`.
  Gain: Python suite 61 s → 26 s.

### Fixed

- Grammalecte: `JSONDecodeError` when checking texts with empty paragraphs
  (pygrammalecte produced an invalid JSON array with orphan commas).
- Grammalecte: non-breaking space incorrectly flagged as missing — `QTextEdit.toPlainText()`
  converts `\xa0` to a regular space; fixed by using the raw HTML as source.
- PHP `render_difficulty()`: `hide_label` respected — icon displayed alone when the
  option is checked.
- CI: `pygrammalecte` added to `[dev]` extras in `pyproject.toml` — `test_spellcheck.py`
  module tests were failing (`ModuleNotFoundError`) on GitHub Actions runners.
- Bundle: `_patch_pygrammalecte` was looking for `grammalecte-cli.py` via
  `get_paths()["scripts"]`, an invalid path inside a PyInstaller executable — replaced
  by direct module import.
- `make coverage`: PHP coverage now working (PHPUnit 11 no longer supports `phpdbg`;
  `XDEBUG_MODE=coverage` required for Xdebug 3; `php-sqlite3` required to avoid a fatal
  `die()` in `db.php` before the report is written).

## [2026.4] — 2026-06-03

### Added

- PHP: source filter in the search form (`search.php`).
- Preferences: **PHP DEBUG mode** option (`SITE_DEBUG` in `config.php`).
- `AppConfig`: geometry persistence (position + size) for each dialogue via
  `GeometryMixin`; all reference dialogues benefit from it.
- Database: automatic `BLOB → MEDIUMBLOB` migration on MariaDB; column declared
  `LargeBinary(16_777_215)`.
- `Makefile`: `dist` and `srcdist` targets with git versioning via `tools/git_version.sh`.
- YAML export and import: modal progress window showing recipe-by-recipe progress
  ("Recette N/M: CODE"); only appears after 500 ms to avoid disrupting fast operations.
- Spell and grammar checking in the recipe editor (Réalisation + Commentaires) and in
  the technique edit dialogue (Titre + Description), via the **Vérifier…** button.
- Two checkers supported as optional dependencies:
  - **Grammalecte** (`pip install pygrammalecte`) — used in priority if enabled; the
    displayed version is that of the embedded engine (e.g. 2.1.1), not the wrapper.
  - **LanguageTool** (`pip install language-tool-python`, requires Java) — used as fallback.
- **Preferences**: new "Vérification grammaticale" section to enable/disable Grammalecte,
  view its status (installed/not installed + version), and install or update Grammalecte
  directly from the dialogue (via `pip`, without blocking the interface).
- YAML import: explicit error message if an image exceeds 16 MB
  (e.g. "Recette CARBONARA, image PHOTO1: 18.3 Mo dépasse la limite de 16 Mo par image")
  instead of the raw MariaDB message.
- `MAX_MEDIA_BYTES = 16_777_215` constant in `constants.py`; `schema.py` now uses it
  instead of the literal value.

### Changed

- PHP: `strings` and `presentation` moved to `index.php` (loaded from DB);
  `config.php.tpl` simplified accordingly.
- `IngredientListEditor`: column widths proportional to `MAX_*` constants instead of
  fixed pixels.
- YAML export: unlimited line width to avoid breaks in long strings.
- pre-commit: updated `pre-commit-hooks` → v6.0.0, `ruff` → v0.15.13.

### Fixed

- `SearchTest`: fixed calls to `render_search_form` after the `$sources` parameter was
  added in version 2026.3; `$current` was passed in 5th position instead of 6th.

## [2026.3] — 2026-05-08

### Added

- **Présentation et libellés dialogue** (`GlobalsDialog`): editing of the site HTML
  presentation and application labels, saved to the database in the `globals` table;
  accessible from the Fichier menu and the toolbar.
- `DbConfig`: `php_host`, `php_port`, `php_user`, `php_password` fields for PHP export
  access credentials separate from the program credentials (fallback to program values if
  empty); dedicated "Accès export PHP" panel in the settings dialogue.
- CLI argument `--check-connect`: diagnoses the database connection in 6 steps (read
  config, parameters, URL construction, connection, schema verification) without opening
  the graphical interface.
- Dual image format `[IMG:RECIPE_CODE:IMAGE_CODE]` in the HTML editor: avoids code
  collisions between recipes; the image picker offers a "current recipe only" filter.
- `pbrecipe/constants.py` module: all SQL column lengths and business rules centralised
  as constants; `schema.py` and UI widgets (`setMaxLength`, `setRange`) import them directly.
- `Database.get_globals()` / `set_globals()`: CRUD for the `globals` table.
- `Database.list_all_media()`: lists all media across all recipes.
- YAML export/import: the `globals` table is included in the exported document (`globals`
  key) and reloaded on import.
- `SITE_PRESENTATION` in `config.php.tpl` / `index.php`: the presentation text entered in
  the dialogue is displayed at the top of the PHP search page.
- CSS `.site-presentation` in `recipes.css` for the presentation block.
- Toolbar state persistence (`AppConfig.toolbar_state`).
- Consistency check extended to the global presentation (broken links in
  `globals.presentation`).

### Changed

- Application labels (`strings`) are no longer stored in the YAML configuration file;
  they are managed exclusively in the database via the Présentation et libellés dialogue.
  `RecipeConfig`: `strings` field and `string()` method removed.
- `save_recipe()` accepts an `original_code` parameter to handle recipe renaming:
  sub-tables (categories, ingredients, media) are migrated to the new code.
- PHP `media.php`: parameters `?recipe=RECIPE_CODE&code=IMAGE_CODE` (instead of
  `?code=CODE`); composite cache key to avoid collisions.
- PHP `display.php`: `parse_markers()` uses dynamic calls to `media.php` for images;
  `$tech_standalone` parameter replaces the old `$url_map`.
- Toolbars reorganised into 5 named groups (Base de données, Export PHP, YAML, Recettes,
  Référentiels); the consistency check action moved to Référentiels.
- Consistency check automatically proposed before a PHP export if problems are detected.
- `_ensure_all_varchar_sizes()`: iterates over SQLAlchemy metadata to automatically adjust
  all `VARCHAR` columns to their declared length (MariaDB, PostgreSQL); SQLite ignored.
- `clear_all_data()` now also clears the `globals` table.
- `_migrate()`: migration history (v2, v3) removed; all databases are up to date.

## [2026.2] — 2026-05-07

### Added

- Plural form for units (`Unit.name_plural`) and ingredients (`Ingredient.name_plural`):
  field entered in the edit dialogues, stored in the database, propagated in YAML
  export/import and displayed on the PHP side when the "Pl." checkbox is checked on an
  ingredient row.
- "Pl." checkboxes in `IngredientListEditor` (after the unit and after the ingredient)
  to enable the plural form row by row (`unit_plural`, `ingredient_plural`).
- **Ctrl+S** keyboard shortcut to save the current recipe; action also added to the
  **Recette** menu.
- Drag handle (⠿) in the ingredient list to reorder rows; replaces the ↑↓ buttons.
- Automatic focus on the Préfixe field when adding a new ingredient row.
- Explicit tooltips on the ingredient list buttons and the `HtmlEditor` toolbar.
- PHP DOM documentation: main page (`index.php`) and recipe card (`?RECIPE=CODE`),
  with Mermaid diagrams (now part of the Sphinx documentation).
- Extended unit tests for `HtmlEditor._clean_html()` (`tests/test_html_editor.py`).

### Changed

- **+** and **−** buttons in the ingredient list moved after the Suffixe field (right
  end of the row).
- DB schema: new columns `units.name_plural`, `ingredients.name_plural`,
  `recipe_ingredients.unit_plural`, `recipe_ingredients.ingredient_plural`; automatic
  migration (v3).
- YAML export/import: units and ingredients exported as dicts `{name, name_plural}`
  instead of plain strings; backward compatibility ensured on import.
- PHP `recipe.php`: `recipe_ingredients` query extended with `u.name_plural` and
  `i.name_plural`.
- PHP `display.php`: conditional rendering — uses the plural form if the flag is active
  and the plural form is set.
- CI: release artefacts named with OS and architecture
  (`pbrecipe-<os>-<arch>[.ext]`, e.g. `pbrecipe-linux-x86_64`).
- PHP tests: the SQLite test database is now created by `tests/test_php_fixtures.py`
  via `Database.create_schema()`, eliminating schema duplication with `bootstrap.php`;
  `make test-php` drives the sequence via `PBRECIPE_TEST_DB`.

## [2026.1] — 2026-05-04

### Added

- PySide6 graphical interface: recipe list, editor, toolbar with SVG icons.
- Reference management: categories, difficulties, ingredients, sources, techniques, units.
- Multi-database engine via SQLAlchemy: SQLite, MariaDB/MySQL, PostgreSQL.
- YAML file configuration (`app.yaml`, `dialog_dirs.yaml`, `recipe_config.yaml`) stored in `$XDG_CONFIG_HOME/pbrecipe/`.
- PHP export: generation of a complete PHP website (PDO) from the recipe database.
- YAML import/export of recipes.
- Single-file cross-platform executable via PyInstaller (`make dist`, `pbrecipe.spec`).
- Python test suite (pytest + pytest-qt + pytest-cov) and PHP (PHPUnit).
- Quality chain: ruff (lint + format), pre-commit.
- Makefile with targets `venv`, `install`, `run`, `test`, `test-php`, `coverage`, `lint`, `format`, `dist`, `clean`, `icons`.
- Native icons per platform: `pbrecipe.ico` (Windows) and `pbrecipe.icns` (macOS) generated from the source PNG via `tools/make_icons.py` (Pillow).
