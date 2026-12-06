// app/static/js/news_lightbox.js
// Tap / click the picture of an OPENED news post (reader popup on laptops, post page on phones) and it opens on the whole screen,
// like in the social networks: the whole picture, fitted to any screen size. Tap anywhere, press x or Esc to close.
// Pictures inside the list cards are not touched: there a tap opens the post.
(function () {
    function closeNewsLightbox() {
        const box = document.getElementById('newsLightbox');
        if (box) box.remove();
        document.removeEventListener('keydown', onKey);
    }
    function onKey(e) { if (e.key === 'Escape') closeNewsLightbox(); }

    function openNewsLightbox(src) {
        closeNewsLightbox();
        const box = document.createElement('div');
        box.id = 'newsLightbox';
        box.className = 'nl-overlay';
        box.setAttribute('role', 'dialog');
        box.setAttribute('aria-modal', 'true');
        const img = document.createElement('img');
        img.className = 'nl-img';
        img.alt = '';
        img.src = src;
        const x = document.createElement('button');
        x.type = 'button';
        x.className = 'nl-close';
        x.setAttribute('aria-label', typeof t === 'function' ? t('Close') : 'Close');
        x.textContent = '\u2715';
        box.appendChild(img);
        box.appendChild(x);
        box.addEventListener('click', closeNewsLightbox);
        document.body.appendChild(box);
        document.addEventListener('keydown', onKey);
    }

    document.addEventListener('click', function (e) {
        const img = e.target.closest ? e.target.closest('.dash-news-modal-img, #newsPostImage img') : null;
        if (img && img.src) openNewsLightbox(img.src);
    });
    window.openNewsLightbox = openNewsLightbox;
    window.closeNewsLightbox = closeNewsLightbox;
})();
