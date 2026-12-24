<?php
// SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
// SPDX-License-Identifier: AGPL-3.0-or-later
declare(strict_types=1);

require_once __DIR__ . '/lib/config.php';

if (SITE_DEBUG) {
    ini_set('display_errors', 1);
    ini_set('display_startup_errors', 1);
    error_reporting(E_ALL);
}
require_once __DIR__ . '/lib/db.php';
require_once __DIR__ . '/lib/recipe.php';
require_once __DIR__ . '/lib/display.php';
require_once __DIR__ . '/lib/search.php';
require_once __DIR__ . '/lib/technique.php';

$SITE_TITLE = 'Mes Recettes';  // remplacé par la valeur en base si lisible
$page_title = $SITE_TITLE;
$page_description = '';  // home and search pages only
$body       = '';

// Toute erreur de base de données (site et base de versions différentes,
// connexion impossible…) produit une page lisible au lieu d'une Fatal error.
try {
    // ── Globals depuis la base de données ────────────────────────────────────────
    $_globals = get_globals_map();
    $STRINGS  = array_merge([
        'site_title'           => 'Mes Recettes',
        'site_description'     => 'Ma collection de recettes',
        'serving_label'        => 'Quantité',
        'duration_label'       => 'Durée',
        'prep_label'           => 'Préparation',
        'wait_label'           => 'Attente',
        'cook_label'           => 'Cuisson',
        'ingredients_label'    => 'Ingrédients',
        'equipment_label'      => 'Matériel',
        'description_label'    => 'Réalisation',
        'comments_label'       => 'Commentaires',
        'source_label'         => 'Source',
        'techniques_label'     => 'Techniques',
        'search_placeholder'   => 'Rechercher une recette...',
        'all_categories'       => 'Par catégorie',
        'all_sources'          => 'Par source',
        'search_by_ingredient' => 'Par ingrédient',
        'search_by_equipment'  => 'Par matériel',
        'show_techniques'      => 'Afficher une technique',
        'no_results'           => 'Aucune recette trouvée.',
        'no_group_label'       => 'Ne pas grouper',
    ], array_filter($_globals, fn($v) => $v !== ''));
    $SITE_TITLE        = $STRINGS['site_title'];
    $page_title        = h($SITE_TITLE);
    $SITE_PRESENTATION = $_globals['presentation'] ?? '';

    // ── Routing ──────────────────────────────────────────────────────────────────

    $recipe_code = isset($_GET['RECIPE']) ? trim($_GET['RECIPE']) : '';
    $tech_code   = isset($_GET['tech'])   ? trim($_GET['tech'])   : '';
    $q           = isset($_GET['q'])      ? trim($_GET['q'])      : '';
    $cat_ids  = isset($_GET['cat'])  ? array_values(array_filter(array_map('intval', (array)$_GET['cat']),  fn($v) => $v > 0)) : [];
    $ing_ids  = isset($_GET['ing'])  ? array_values(array_filter(array_map('intval', (array)$_GET['ing']),  fn($v) => $v > 0)) : [];
    $eq_ids   = isset($_GET['eq'])   ? array_values(array_filter(array_map('intval', (array)$_GET['eq']),   fn($v) => $v > 0)) : [];
    $diff_ids = isset($_GET['diff']) ? array_values(array_filter(array_map('intval', (array)$_GET['diff']), fn($v) => $v > 0)) : [];
    $src_ids  = isset($_GET['src'])  ? array_values(array_filter(array_map('intval', (array)$_GET['src']),  fn($v) => $v > 0)) : [];
    $cat_mode  = ($_GET['cat_mode']  ?? 'or') === 'and' ? 'and' : 'or';
    $ing_mode  = ($_GET['ing_mode']  ?? 'or') === 'and' ? 'and' : 'or';
    $eq_mode   = ($_GET['eq_mode']   ?? 'or') === 'and' ? 'and' : 'or';
    $diff_mode = ($_GET['diff_mode'] ?? 'or') === 'and' ? 'and' : 'or';
    $no_group  = !empty($_GET['no_group']);

    $is_search = ($q !== '' || !empty($cat_ids) || !empty($ing_ids) || !empty($eq_ids) || !empty($diff_ids) || !empty($src_ids));

    // ── Page content ─────────────────────────────────────────────────────────────

    if ($recipe_code !== '') {
        // ── Recipe detail ────────────────────────────────────────────────────────
        $recipe = get_recipe($recipe_code);
        if ($recipe === null) {
            $body = '<p class="error">Recette introuvable : ' . h($recipe_code) . '</p>';
        } else {
            $page_title = h($recipe['name']) . ' — ' . h($SITE_TITLE);
            $body       = render_recipe($recipe, $STRINGS);
        }

    } elseif ($tech_code !== '') {
        // ── Single technique display ─────────────────────────────────────────────
        require_once __DIR__ . '/lib/technique.php';
        $tech = get_technique($tech_code);
        if ($tech === null) {
            $body = '<p class="error">Technique introuvable : ' . h($tech_code) . '</p>';
        } else {
            $resolved = resolve_techniques($tech['description'], []);
            $body  = render_techniques_panel([$tech_code => $tech] + $resolved,
                                             $STRINGS['techniques_label'] ?? 'Techniques');
        }

    } else {
        // ── Home: search + category listing ─────────────────────────────────────
        $page_description = $STRINGS['site_description'];

        $categories  = get_all_categories();
        $ingredients = get_all_ingredients();
        $equipment   = get_all_equipment();
        $techniques  = get_all_techniques();
        $sources     = get_all_sources();

        $body .= render_presentation($SITE_PRESENTATION, get_site_banner(),
                                     $STRINGS['presentation_label'] ?? $SITE_TITLE);

        $body .= render_search_form(
            $categories, $ingredients, $techniques, $STRINGS, $sources,
            ['q' => $q, 'cats' => $cat_ids, 'ings' => $ing_ids, 'eqs' => $eq_ids,
             'diffs' => $diff_ids, 'srcs' => $src_ids, 'tech' => $tech_code,
             'no_group' => $no_group, 'cat_mode' => $cat_mode, 'ing_mode' => $ing_mode,
             'eq_mode' => $eq_mode, 'diff_mode' => $diff_mode],
            $equipment
        );

        if ($is_search) {
            $results = search_recipes($q, $cat_ids, $ing_ids, $diff_ids, $src_ids, $cat_mode, $ing_mode, $diff_mode,
                                      $eq_ids, $eq_mode);
            $body .= render_search_results($results, $STRINGS['no_results'] ?? 'Aucune recette trouvée.');
        } elseif ($no_group) {
            $recipes = get_recipes_flat();
            $body   .= render_search_results($recipes, 'Aucune recette disponible.');
        } else {
            $grouped = get_recipes_by_category();
            $body   .= render_category_listing($grouped);
        }
    }
} catch (PDOException | DbConnectionError $e) {
    http_response_code(500);
    $page_title = h($SITE_TITLE);
    $page_description = '';
    $body       = render_db_error($e);
}

// ── HTML skeleton ────────────────────────────────────────────────────────────

$_site_lib = __DIR__ . '/../include/recipe_integration.lib.php';
if (file_exists($_site_lib)) {
    require_once $_site_lib;
}
$_integrated = function_exists('recipe_header');

if ($_integrated):
    recipe_header(SITE_TYPE);
?>
<body>
<?php recipe_body(SITE_TYPE) ?>
  <?= $body ?>
  <script src="<?= asset_url('js/tom-select.min.js') ?>"></script>
  <script src="<?= asset_url('js/recipe.js') ?>"></script>
<?php
    recipe_footer(SITE_TYPE);
?>
</body>
</html>
<?php else: ?>
<!DOCTYPE html>
<html lang="fr">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title><?= $page_title ?></title>
<?php if ($page_description !== ''): ?>
  <meta name="description" content="<?= h($page_description) ?>">
<?php endif; ?>
  <link rel="stylesheet" href="<?= asset_url('css/base.css') ?>">
  <link rel="stylesheet" href="<?= asset_url('css/recipes.css') ?>">
</head>
<body>
  <header class="site-header">
    <a href="?" class="site-title"><?= h($SITE_TITLE) ?></a>
  </header>

  <main class="site-main">
    <?= $body ?>
  </main>

  <footer class="site-footer">
    <p><?= h($SITE_TITLE) ?></p>
  </footer>

  <script src="<?= asset_url('js/tom-select.min.js') ?>"></script>
  <script src="<?= asset_url('js/recipe.js') ?>"></script>
</body>
</html>
<?php endif;
