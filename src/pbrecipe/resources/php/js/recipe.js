/* PBRecipe — minimal JS for interactive behaviours */

// ── Tom Select — filtres de recherche multi-sélection ─────────────────────────
['ts-cat', 'ts-ing', 'ts-eq', 'ts-diff', 'ts-src'].forEach(function(id) {
  var el = document.getElementById(id);
  if (el && typeof TomSelect !== 'undefined') {
    new TomSelect(el, {
      plugins: ['remove_button'],
      maxOptions: null,
      placeholder: el.dataset.placeholder || '',
    });
  }
});

// Ensure all <details> category blocks start open (already set in PHP via `open`,
// but keep this for any dynamically inserted content).
document.querySelectorAll('details.category-block').forEach(el => {
  el.open = true;
});

// ── Images manquantes ─────────────────────────────────────────────────────────
// Si l'image héros ne se charge pas, on retire sa colonne du bloc flex :
// ingrédients et matériel récupèrent alors toute la largeur.
document.querySelectorAll('.recipe-hero-img').forEach(img => {
  const fix = () => {
    const figure = img.closest('.hero-item');
    if (figure) figure.remove();
    else img.style.display = 'none';
  };
  if (img.complete && img.naturalWidth === 0) fix();
  else img.addEventListener('error', fix);
});

// Si une vignette de galerie ne se charge pas, on supprime son gallery-item.
// Si la galerie est alors vide, on la supprime également.
document.querySelectorAll('.gallery-item').forEach(item => {
  const img = item.querySelector('.gallery-thumb');
  if (!img) return;
  const remove = () => {
    item.remove();
    const gallery = document.querySelector('.recipe-gallery');
    if (gallery && gallery.querySelector('.gallery-item') === null)
      gallery.remove();
  };
  if (img.complete && img.naturalWidth === 0) remove();
  else img.addEventListener('error', remove);
});

// ── Agrandissement des images : tactile et clavier ────────────────────────────
// À la souris, l'agrandissement au survol est entièrement géré par recipes.css.
(function () {
  // Navigateur trop ancien : on garde le survol simulé après un toucher
  if (typeof HTMLDialogElement === 'undefined' || !window.PointerEvent) return;

  // Le survol ne vaut que pour la souris. Le dernier pointeur utilisé décide :
  // un même ordinateur peut avoir une souris et un écran tactile.
  let pointer = '';
  const track = e => {
    if (e.pointerType === pointer) return;
    pointer = e.pointerType;
    document.documentElement.classList.toggle('touch-input', pointer !== 'mouse');
  };
  window.addEventListener('pointerdown', track, true);
  window.addEventListener('pointermove', track, { capture: true, passive: true });

  let viewer = null;
  const createViewer = () => {
    viewer = document.createElement('dialog');
    viewer.className = 'image-viewer no-print';
    const close = document.createElement('button');
    close.type = 'button';
    close.className = 'image-viewer-close';
    close.setAttribute('aria-label', 'Fermer');
    close.textContent = '×';
    viewer.append(document.createElement('img'), close);
    // Un toucher n'importe où ferme ; Échap est géré par <dialog>
    viewer.addEventListener('click', () => viewer.close());
    document.body.append(viewer);
  };

  const enlarge = thumb => {
    if (!viewer) createViewer();
    const img = viewer.querySelector('img');
    img.src = thumb.src;
    img.alt = thumb.alt;
    viewer.setAttribute('aria-label', thumb.alt);
    viewer.showModal();
  };

  document.querySelectorAll('.recipe-img-ref, .hero-item, .gallery-item').forEach(item => {
    const thumb = item.querySelector('img');
    // Image servant de lien : le lien est prioritaire
    if (!thumb || item.closest('a[href]')) return;
    item.tabIndex = 0;
    item.setAttribute('role', 'button');
    item.setAttribute('aria-haspopup', 'dialog');
    item.setAttribute('aria-label', 'Agrandir l’image ' + thumb.alt);
    item.addEventListener('click', e => {
      // Clic de souris : le survol montre déjà l'image. detail vaut 0 pour un
      // clic émis par une aide technique (lecteur d'écran).
      if (pointer === 'mouse' && e.detail !== 0) return;
      enlarge(thumb);
    });
    item.addEventListener('keydown', e => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault();  // Espace ferait défiler la page
      if (!e.repeat) enlarge(thumb);
    });
  });
})();
