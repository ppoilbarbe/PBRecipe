<?php
// SPDX-FileCopyrightText: Philippe Poilbarbe <philippe@cardolan.net>
// SPDX-License-Identifier: AGPL-3.0-or-later
/**
 * Sert les images directement depuis la base de données.
 *
 * GET ?recipe=RECIPE_CODE&code=IMG_CODE  → recipe_media (recette + code image)
 * GET ?diff=N                            → difficulty_levels (icône du niveau N)
 * GET ?banner=VERSION                    → site_banner (VERSION : anti-cache navigateur, non vérifiée)
 *
 * Cache disque optionnel dans media/ : évite de relire le BLOB à chaque
 * requête. Si le répertoire n'est pas accessible en écriture, l'image est
 * servie directement depuis la mémoire sans erreur.
 */
// Supprimer tout affichage d'erreur avant les headers — un warning PHP
// injecté avant Content-Type corrompt irrémédiablement une réponse binaire.
ini_set('display_errors', 0);
ini_set('display_startup_errors', 0);

require_once __DIR__ . '/lib/config.php';
require_once __DIR__ . '/lib/db.php';

$_mime_ext = [
    'image/jpeg' => '.jpg',
    'image/png'  => '.png',
    'image/gif'  => '.gif',
    'image/webp' => '.webp',
    'image/bmp'  => '.bmp',
];

$_recipe_code = isset($_GET['recipe']) ? strtoupper(trim((string)$_GET['recipe'])) : null;
$_code = isset($_GET['code']) ? strtoupper(trim((string)$_GET['code'])) : null;
$_diff = isset($_GET['diff'])  ? (int)$_GET['diff'] : null;

try {
if ($_recipe_code !== null && $_recipe_code !== '' && $_code !== null && $_code !== '') {
    $_cache_key = 'img_' . preg_replace('/[^A-Z0-9_]/', '_', $_recipe_code . '_' . $_code);
    $_stmt = db_connect()->prepare(
        'SELECT mime_type, data FROM recipe_media WHERE UPPER(recipe_code) = ? AND UPPER(code) = ? LIMIT 1'
    );
    $_stmt->execute([$_recipe_code, $_code]);
} elseif ($_diff !== null) {
    $_cache_key = 'diff_' . $_diff;
    $_stmt = db_connect()->prepare(
        'SELECT mime_type, data FROM difficulty_levels WHERE level = ? LIMIT 1'
    );
    $_stmt->execute([$_diff]);
} elseif (isset($_GET['banner'])) {
    $_cache_key = 'banner';
    $_stmt = db_connect()->query('SELECT mime_type, data FROM site_banner WHERE id = 1');
} else {
    http_response_code(400);
    exit;
}

$_row = $_stmt->fetch(PDO::FETCH_ASSOC);
} catch (PDOException | DbConnectionError $e) {
    // Réponse binaire : pas de page HTML, seulement le journal du serveur.
    error_log('PBRecipe media.php — erreur de base de données : ' . $e->getMessage());
    http_response_code(500);
    exit;
}
if (!$_row) {
    http_response_code(404);
    exit;
}

$_mime = (string)($_row['mime_type'] ?: 'application/octet-stream');
$_data = $_row['data'];
// PostgreSQL PDO peut retourner un BYTEA comme ressource de flux
if (is_resource($_data)) {
    $_data = stream_get_contents($_data);
}
$_data = (string)$_data;

if ($_data === '') {
    http_response_code(404);
    exit;
}

// Cache disque optionnel
$_cache_dir  = __DIR__ . '/media';
$_ext        = $_mime_ext[$_mime] ?? '.bin';
$_cache_file = $_cache_dir . '/' . $_cache_key . $_ext;

if (!is_file($_cache_file) || (time() - filemtime($_cache_file) > 7200)) {
    if (!is_dir($_cache_dir)) {
        @mkdir($_cache_dir, 0755, true);
    }
    @file_put_contents($_cache_file, $_data);
}

// Vider les buffers de sortie éventuels (ob_gzhandler, mb_output_handler…)
// pour éviter toute corruption des données binaires.
while (ob_get_level()) { ob_end_clean(); }

header('Content-Type: ' . $_mime);
header('Cache-Control: public, max-age=86400');
header('Content-Length: ' . strlen($_data));
echo $_data;
