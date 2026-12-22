<?php
// SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
// SPDX-License-Identifier: AGPL-3.0-or-later

require_once __DIR__ . '/db.php';

/** HTML-escape a string. */
function h(string $s): string {
    return htmlspecialchars($s, ENT_QUOTES | ENT_SUBSTITUTE, 'UTF-8');
}

/**
 * URL of a CSS or JS file of the site, with a version taken from its content:
 * browsers reload the file as soon as an export changes it, and only then.
 */
function asset_url(string $path): string {
    $file = dirname(__DIR__) . '/' . $path;
    $hash = is_file($file) ? md5_file($file) : false;
    return h($hash === false ? $path : $path . '?v=' . substr($hash, 0, 8));
}

/**
 * HTML-escape a string, re-enabling only plain <b>, <i>, <u> tags (and their
 * closing counterparts). No attributes are ever allowed: escaping first and
 * then unescaping exact "&lt;b&gt;"-style patterns means anything like
 * "<b onmouseover=...>" stays inert as literal text.
 */
function h_tags(string $s): string {
    $escaped = h($s);
    return preg_replace_callback(
        '/&lt;(\/?)(b|i|u)&gt;/i',
        fn(array $m): string => '<' . $m[1] . strtolower($m[2]) . '>',
        $escaped
    );
}

/**
 * Render a readable error block for a database failure, instead of PHP's
 * "Fatal error: Uncaught PDOException…". The technical message is logged
 * (error_log) and only displayed when SITE_DEBUG is true.
 */
function render_db_error(Throwable $e): string {
    error_log('PBRecipe — erreur de base de données : ' . $e->getMessage());
    if ($e instanceof DbConnectionError) {
        $title = 'Connexion à la base de données impossible.';
        $hint  = 'Vérifiez les paramètres de connexion de l\'export PHP'
               . ' (lib/config.php) et que le serveur de base de données est accessible.';
    } else {
        $title = 'Erreur lors de la lecture de la base de données.';
        $hint  = 'Le site et la base de données ne sont probablement pas'
               . ' à la même version de PBRecipe. Ouvrez la base avec PBRecipe'
               . ' (ce qui met son schéma à jour), puis réexportez le site PHP.';
    }
    $html  = "<div class=\"db-error error\">\n";
    $html .= "  <p><strong>" . h($title) . "</strong></p>\n";
    $html .= "  <p>" . h($hint) . "</p>\n";
    if (defined('SITE_DEBUG') && SITE_DEBUG) {
        $html .= "  <pre class=\"db-error-detail\">" . h($e->getMessage()) . "</pre>\n";
    }
    $html .= "</div>\n";
    return $html;
}

/** Return true if $html contains visible text (handles Qt rich-text boilerplate). */
function has_visible_text(?string $html): bool {
    if ($html === null || $html === '') return false;
    $s = preg_replace(['/<style\b[^>]*>.*?<\/style>/si', '/<!DOCTYPE[^>]*>/i'], '', $html);
    $s = html_entity_decode(strip_tags($s), ENT_QUOTES | ENT_HTML5, 'UTF-8');
    return trim($s, " \t\n\r\0\x0B\u{00A0}") !== '';
}

/**
 * Optional shown text of the RECIPE and TECH markers (regex fragment, one
 * group). The text stays within one block, so that an unclosed marker does not
 * swallow what follows. Same syntax as REF_RE in pbrecipe/markers.py.
 */
const MARKER_TEXT = '(?::((?:(?!<\/(?:p|li|h[1-6])>)[^\]])*))?';

/**
 * Return the HTML shown for a marker matched with MARKER_TEXT: its own text,
 * already HTML like the content around it, or $default (plain text).
 */
function marker_text(array $match, string $default): string {
    $text = $match[2] ?? '';
    return has_visible_text($text) ? $text : h($default);
}

/** Return the URL to serve a recipe image via media.php. */
function media_url(string $recipe_code, string $code): string {
    return 'media.php?recipe=' . urlencode($recipe_code) . '&code=' . urlencode($code);
}

/**
 * Return difficulty levels as [level => ['label' => …, 'icon' => …]].
 * Uses global $DIFFICULTY_LEVELS if set (injection de tests ou index.php),
 * sinon interroge la DB et met en cache le résultat.
 */
function get_difficulty_levels(): array {
    global $DIFFICULTY_LEVELS;
    if (!empty($DIFFICULTY_LEVELS)) return $DIFFICULTY_LEVELS;
    static $cache = null;
    if ($cache !== null) return $cache;
    $cache = [];
    $stmt = db_connect()->query(
        'SELECT level, label, hide_label, data FROM difficulty_levels ORDER BY level'
    );
    foreach ($stmt->fetchAll(PDO::FETCH_ASSOC) as $row) {
        $d    = (int)$row['level'];
        $data = $row['data'];
        if (is_resource($data)) { $data = stream_get_contents($data); }
        $icon = ($data !== null && $data !== '')
              ? 'media.php?diff=' . $d
              : '';
        $cache[$d] = [
            'label'      => (string)$row['label'],
            'hide_label' => (bool)$row['hide_label'],
            'icon'       => $icon,
        ];
    }
    return $cache;
}

/**
 * Parse special markers in HTML recipe content:
 *   [RECIPE:CODE]          → lien cliquable vers la recette
 *   [RECIPE:CODE:TEXTE]    → idem, affiche TEXTE au lieu du nom
 *   [IMG:RECETTE:IMAGE]    → vignette avec agrandissement au survol
 *   [TECH:CODE]            → ancre vers le panneau technique
 *   [TECH:CODE:TEXTE]      → idem, affiche TEXTE au lieu du titre
 */
/** Return code→name map for all recipes (loaded once per request). */
function recipe_name_map(): array {
    static $map = null;
    if ($map === null) {
        $map = [];
        foreach (db_connect()->query('SELECT code, name FROM recipes')->fetchAll() as $r) {
            $map[strtoupper($r['code'])] = $r['name'];
        }
    }
    return $map;
}

/** Return code→title map for all techniques (loaded once per request). */
function tech_title_map(): array {
    static $map = null;
    if ($map === null) {
        $map = [];
        foreach (db_connect()->query('SELECT code, title FROM techniques')->fetchAll() as $r) {
            $map[strtoupper($r['code'])] = $r['title'];
        }
    }
    return $map;
}

/**
 * $tech_standalone: true  → [TECH:CODE] produit un lien de page (?tech=CODE)
 *                   false → [TECH:CODE] produit une ancre interne (#tech-CODE, défaut)
 */
function parse_markers(string $html, bool $tech_standalone = false): string {
    // [RECIPE:CODE] — affiche le nom de la recette
    $html = preg_replace_callback(
        '/\[RECIPE:([A-Z0-9_]+)' . MARKER_TEXT . '\]/i',
        function ($m) {
            $code = strtoupper($m[1]);
            $name = recipe_name_map()[$code] ?? $code;
            return '<a href="?RECIPE=' . urlencode($code) . '">' . marker_text($m, $name) . '</a>';
        },
        $html
    );

    // [IMG:RECETTE:IMAGE] → vignette avec agrandissement au survol
    $html = preg_replace_callback(
        '/\[IMG:([A-Z0-9_]+):([A-Z0-9_]+)\]/i',
        function ($m) {
            $recipe_code = strtoupper($m[1]);
            $img_code    = strtoupper($m[2]);
            $src = media_url($recipe_code, $img_code);
            return '<span class="recipe-img-ref">'
                 . '<img src="' . h($src) . '" alt="' . h($img_code) . '" class="recipe-thumb" loading="lazy">'
                 . '<span class="recipe-img-preview"><img src="' . h($src) . '" alt="' . h($img_code) . '"></span>'
                 . '</span>';
        },
        $html
    );

    // [TECH:CODE] — lien vers la technique
    $html = preg_replace_callback(
        '/\[TECH:([A-Z0-9_]+)' . MARKER_TEXT . '\]/i',
        function ($m) use ($tech_standalone) {
            $code  = strtoupper($m[1]);
            $title = tech_title_map()[$code] ?? $code;
            $href  = $tech_standalone
                ? '?tech=' . urlencode($code)
                : '#tech-' . h($code);
            return '<a href="' . $href . '" class="tech-link">' . marker_text($m, $title) . '</a>';
        },
        $html
    );

    return $html;
}

/** Return the inline CSS giving the banner its requested size (0 = auto). */
function banner_style(int $width, int $height): string {
    if ($width > 0 && $height > 0) {
        // aspect-ratio : les proportions demandées survivent à max-width
        return "width:{$width}px;height:auto;aspect-ratio:{$width}/{$height}";
    }
    if ($width > 0)  return "width:{$width}px";
    if ($height > 0) return "height:{$height}px;object-fit:contain";
    return '';
}

/**
 * Inline script restoring the open/closed state chosen by the visitor for the
 * element just before it. Inline and right after the block, so that a closed
 * block is never seen open first. localStorage is shared by the whole domain:
 * the key contains the site directory, each recipe site keeps its own state.
 */
function presentation_state_script(): string {
    return <<<'HTML'
<script>
(function () {
  var block = document.currentScript.previousElementSibling;
  // Répertoire du site, identique avec ou sans « index.php »
  var key = 'pbrecipe:presentation:' + location.pathname.replace(/[^\/]*$/, '');
  // localStorage peut être interdit par le navigateur : le bloc reste utilisable
  try {
    if (localStorage.getItem(key) === 'closed') block.open = false;
  } catch (e) {}
  var last = block.open;
  block.addEventListener('toggle', function () {
    if (block.open === last) return;  // événement émis au chargement
    last = block.open;
    try { localStorage.setItem(key, last ? 'open' : 'closed'); } catch (e) {}
  });
})();
</script>

HTML;
}

/**
 * Collapsible presentation block of the home page: text and optional banner
 * (see get_site_banner()). The banner position is only a CSS class on
 * .site-presentation. Open by default, then as the visitor last left it.
 * Returns '' if there is neither text nor banner.
 */
function render_presentation(string $presentation, ?array $banner, string $label): string {
    if ($presentation === '' && $banner === null) return '';
    $class = 'site-presentation';
    $img   = '';
    if ($banner !== null) {
        $position = in_array($banner['position'], ['above', 'left', 'right'], true)
                  ? $banner['position'] : 'above';
        $class .= ' banner-' . $position;
        $style  = banner_style($banner['width'], $banner['height']);
        $img    = '    <img class="site-banner" src="' . h($banner['src']) . '" alt=""'
                . ($style !== '' ? ' style="' . $style . '"' : '') . ">\n";
    }
    $html  = "<details class=\"site-presentation-block\" open>\n";
    $html .= "  <summary>" . h($label) . "</summary>\n";
    $html .= "  <div class=\"$class\">\n" . $img;
    if ($presentation !== '') {
        $html .= "    <div class=\"site-presentation-text\">" . parse_markers($presentation, true) . "</div>\n";
    }
    $html .= "  </div>\n</details>\n" . presentation_state_script();
    return $html;
}

/**
 * Return the display name of reference $kind ('unit', 'ingredient',
 * 'equipment') in a recipe row: the plural form when "{$kind}_plural" is set
 * and "{$kind}_name_plural" is not empty, else "{$kind}_name" ('' if none).
 */
function pick_name(array $row, string $kind): string {
    if (!empty($row["{$kind}_plural"]) && !empty($row["{$kind}_name_plural"])) {
        return (string)$row["{$kind}_name_plural"];
    }
    return (string)($row["{$kind}_name"] ?? '');
}

/**
 * Render "before <strong>name</strong> after" for an ingredient or equipment
 * row. $before and $after may contain <b>/<i>/<u> (see h_tags()). No space is
 * inserted between $before and the name when $before ends with an apostrophe
 * or a quote (e.g. "d'" + "huile").
 */
function render_named_item(string $before, string $name, string $after): string {
    $html = $before !== '' ? h_tags($before) : '';
    if ($name !== '') {
        $last = mb_substr($before, -1, 1, 'UTF-8');
        $glue = in_array($last, ["'", "\u{2019}", "\u{2018}", '"', "\u{201C}", "\u{201D}",
                                 "\u{201A}", "\u{201B}", "\u{2039}", "\u{203A}"], true)
                ? '' : ' ';
        $html .= ($html !== '' ? $glue : '') . '<strong>' . h($name) . '</strong>';
    }
    if ($after !== '') {
        $html .= ($html !== '' ? ' ' : '') . h_tags($after);
    }
    return $html;
}

/** Render a difficulty badge from the difficulty_levels table. */
function render_difficulty(int $level): string {
    $levels = get_difficulty_levels();
    if ($level <= 0 || !isset($levels[$level])) return '';
    $info       = $levels[$level];
    $label      = $info['label']      ?? '';
    $hide_label = $info['hide_label'] ?? false;
    $icon       = $info['icon']       ?? '';
    // title toujours présent pour l'infobulle au survol
    $html  = '<span class="difficulty" title="' . h($label) . '">';
    if ($icon !== '') {
        $html .= '<span class="diff-icon">'
               . '<img src="' . h($icon) . '" alt="' . h($label) . '" class="diff-icon-img">'
               . '</span>';
    }
    if ($label !== '' && !$hide_label) {
        $html .= '<span class="diff-label">' . h($label) . '</span>';
    }
    $html .= '</span>';
    return $html;
}

/** Render a duration in minutes as "Xh Ymin". */
function render_duration(int $minutes): string {
    if ($minutes <= 0) return '';
    $h   = intdiv($minutes, 60);
    $min = $minutes % 60;
    if ($h > 0 && $min > 0) return "{$h}h{$min}min";
    if ($h > 0)              return "{$h}h";
    return "{$min}min";
}

/** Render the full recipe page HTML (body content only). */
function render_recipe(array $recipe, array $strings): string {
    // Construction de l'image héro et de la galerie depuis les médias de la recette.
    $hero_src  = '';
    $hero_code = '';
    $gallery   = [];
    foreach ($recipe['media'] ?? [] as $item) {
        $src  = $item['url'];
        $code = $item['code'];
        if ($hero_src === '') { $hero_src = $src; $hero_code = $code; }
        else                  { $gallery[] = ['code' => $code, 'src' => $src]; }
    }

    $html = "<article class=\"recipe\">\n";

    // Title
    $html .= "  <h1 class=\"recipe-title\">" . h($recipe['name']) . "</h1>\n";

    // Categories (top-right)
    if (!empty($recipe['categories'])) {
        $cats = array_map('h', $recipe['categories']);
        $html .= "  <p class=\"recipe-categories\">" . implode(', ', $cats) . "</p>\n";
    }

    $html .= "  <div class=\"recipe-card\">\n";

    // Serving
    $serving_html = '';
    if (!empty($recipe['serving'])) {
        $serving_html = '<span class="serving">'
                      . h($strings['serving_label'] ?? 'Quantité') . ' : '
                      . h($recipe['serving'])
                      . '</span>';
    }

    // Difficulty + duration row
    $diff_html = render_difficulty((int)$recipe['difficulty']);
    $total = (int)($recipe['prep_time'] ?? 0)
           + (int)($recipe['wait_time'] ?? 0)
           + (int)($recipe['cook_time'] ?? 0);
    $dur_html = '';
    if ($total > 0) {
        $dur_html = '<span class="duration">';
        $dur_html .= h($strings['duration_label'] ?? 'Durée') . ' : '
                   . render_duration($total);
        $parts = [];
        if ($recipe['prep_time']) {
            $parts[] = h($strings['prep_label'] ?? 'Prép.') . ' '
                     . render_duration((int)$recipe['prep_time']);
        }
        if ($recipe['wait_time']) {
            $parts[] = h($strings['wait_label'] ?? 'Attente') . ' '
                     . render_duration((int)$recipe['wait_time']);
        }
        if ($recipe['cook_time']) {
            $parts[] = h($strings['cook_label'] ?? 'Cuisson') . ' '
                     . render_duration((int)$recipe['cook_time']);
        }
        if (count($parts) > 1) {
            $dur_html .= ' (' . implode(' + ', $parts) . ')';
        }
        $dur_html .= '</span>';
    }
    if ($serving_html || $diff_html || $dur_html) {
        $html .= "    <div class=\"recipe-meta\">" . $serving_html . $dur_html . $diff_html . "</div>\n";
    }

    // Ingredients row: up to 3 columns (hero image, ingredients, equipment),
    // each present only if it has content.
    $has_ingredients = !empty($recipe['ingredients']);
    $has_equipment   = !empty($recipe['equipment']);
    if ($has_ingredients || $has_equipment) {
        $html .= "    <div class=\"recipe-ingredients-block recipe-section\">\n";
        if ($hero_src !== '') {
            $html .= "      <figure class=\"hero-item\">\n";
            $html .= "        <img src=\"" . h($hero_src) . "\" alt=\"" . h($hero_code) . "\"\n";
            $html .= "             class=\"recipe-hero-img\" loading=\"lazy\">\n";
            $html .= "        <span class=\"hero-preview\">\n";
            $html .= "          <img src=\"" . h($hero_src) . "\" alt=\"" . h($hero_code) . "\">\n";
            $html .= "        </span>\n";
            $html .= "      </figure>\n";
        }
        if ($has_ingredients) {
            $html .= "      <section class=\"recipe-ingredients\">\n";
            $html .= "        <h2>" . h($strings['ingredients_label'] ?? 'Ingrédients') . "</h2>\n";
            // Premier passage : détecter si au moins un ingrédient a un préfixe
            $has_prefix = false;
            foreach ($recipe['ingredients'] as $ing) {
                if (!empty($ing['prefix'])) { $has_prefix = true; break; }
            }

            $html .= "        <table class=\"ingredients-table\">\n";
            $html .= "          <tbody>\n";
            foreach ($recipe['ingredients'] as $ing) {
                $unit_name = pick_name($ing, 'unit');
                // Colonne "reste" : séparateur + nom en gras + suffixe
                $rest = render_named_item(
                    (string)($ing['separator'] ?? ''),
                    pick_name($ing, 'ingredient'),
                    (string)($ing['suffix'] ?? '')
                );

                $html .= "            <tr>\n";
                if ($has_prefix) {
                    $html .= "              <td class=\"ing-prefix\">" . h_tags((string)($ing['prefix'] ?? '')) . "</td>\n";
                }
                $qty_cell = trim(h((string)($ing['quantity'] ?? '')) . ' ' . h($unit_name));
                $html .= "              <td class=\"ing-qty\">" . $qty_cell . "</td>\n";
                $html .= "              <td class=\"ing-rest\">" . $rest . "</td>\n";
                $html .= "            </tr>\n";
            }
            $html .= "          </tbody>\n";
            $html .= "        </table>\n";
            $html .= "      </section>\n";
        }
        if ($has_equipment) {
            $html .= "      <section class=\"recipe-equipment\">\n";
            $html .= "        <h2>" . h($strings['equipment_label'] ?? 'Matériel') . "</h2>\n";
            $html .= "        <ul class=\"equipment-list\">\n";
            foreach ($recipe['equipment'] as $eq) {
                // Préfixe + nom en gras (singulier/pluriel) + suffixe
                $item = render_named_item(
                    (string)($eq['prefix'] ?? ''),
                    pick_name($eq, 'equipment'),
                    (string)($eq['suffix'] ?? '')
                );
                $html .= "          <li>" . $item . "</li>\n";
            }
            $html .= "        </ul>\n";
            $html .= "      </section>\n";
        }
        $html .= "    </div>\n";
    } elseif ($hero_src !== '') {
        // Neither ingredients nor equipment — demote hero to gallery
        array_unshift($gallery, ['code' => $hero_code, 'src' => $hero_src]);
        $hero_src = '';
    }

    // Description
    if (has_visible_text($recipe['description'])) {
        $html .= "    <section class=\"recipe-description recipe-section\">\n";
        $html .= "      <h2>" . h($strings['description_label'] ?? 'Réalisation') . "</h2>\n";
        $html .= "      <div class=\"recipe-body\">" . parse_markers($recipe['description']) . "</div>\n";
        $html .= "    </section>\n";
    }

    // Comments
    if (has_visible_text($recipe['comments'])) {
        $html .= "    <section class=\"recipe-comments recipe-section\">\n";
        $html .= "      <h2>" . h($strings['comments_label'] ?? 'Commentaires') . "</h2>\n";
        $html .= "      <div class=\"recipe-body\">" . parse_markers($recipe['comments']) . "</div>\n";
        $html .= "    </section>\n";
    }

    // Techniques (resolved recursively)
    require_once __DIR__ . '/technique.php';
    $combined_html = ($recipe['description'] ?? '') . ($recipe['comments'] ?? '');
    $techniques    = resolve_techniques($combined_html);
    if ($techniques) {
        $html .= render_techniques_panel($techniques, $strings['techniques_label'] ?? 'Techniques', '    ');
    }

    // Gallery (remaining images, no-print)
    if (!empty($gallery)) {
        $html .= "    <div class=\"recipe-gallery no-print\">\n";
        foreach ($gallery as $item) {
            $html .= "      <figure class=\"gallery-item\">\n";
            $html .= "        <img src=\"" . h($item['src']) . "\" alt=\"" . h($item['code']) . "\"\n";
            $html .= "             class=\"gallery-thumb\" loading=\"lazy\">\n";
            $html .= "        <span class=\"gallery-preview\">\n";
            $html .= "          <img src=\"" . h($item['src']) . "\" alt=\"" . h($item['code']) . "\">\n";
            $html .= "        </span>\n";
            $html .= "      </figure>\n";
        }
        $html .= "    </div>\n";
    }

    // Source (may contain HTML)
    if (!empty($recipe['source'])) {
        $html .= "    <p class=\"recipe-source\">"
               . h($strings['source_label'] ?? 'Source') . ' : '
               . $recipe['source']
               . "</p>\n";
    }

    $html .= "  </div>\n"; // .recipe-card
    $html .= "</article>\n";
    return $html;
}

/** Render the category listing (collapsible). */
function render_category_listing(array $grouped): string {
    if (empty($grouped)) {
        return "<p>Aucune recette disponible.</p>\n";
    }
    $html = "<div class=\"category-listing\">\n";
    foreach ($grouped as $cat_name => $recipes) {
        $html .= "  <details class=\"category-block\" open>\n";
        $html .= "    <summary class=\"category-name\">" . h($cat_name) . "</summary>\n";
        $html .= "    <ul class=\"recipe-links\">\n";
        foreach ($recipes as $r) {
            $html .= "      <li>"
                   . "<a href=\"?RECIPE=" . urlencode($r['code']) . "\">" . h($r['name']) . "</a>"
                   . "</li>\n";
        }
        $html .= "    </ul>\n";
        $html .= "  </details>\n";
    }
    $html .= "</div>\n";
    return $html;
}
