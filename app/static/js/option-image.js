// Shared markup helper for an answer option's picture (opt.image is a URL injected by the server; see app/utils/images.py).
// Used by simulator.js and test.js; server-rendered pages use the Jinja macro layouts/_option_image.html.
(function () {
    'use strict';
    function esc(s) {
        return String(s).replace(/&/g, '&amp;').replace(/"/g, '&quot;').replace(/</g, '&lt;').replace(/>/g, '&gt;');
    }
    // textHtml: already-escaped option text; opt: option object; textClass: optional class for the text span.
    window.optionBodyHtml = function (textHtml, opt, textClass) {
        var cls = textClass ? ' class="' + textClass + '"' : '';
        // The picture opens in the image viewer through the small magnifier; a tap anywhere else on the answer picks it.
        var label = (typeof t === 'function') ? t('Enlarge image') : 'Enlarge image';
        var img = (opt && typeof opt === 'object' && opt.image)
            ? '<span class="opt-image-box"><img src="' + esc(opt.image) + '" alt="Answer image" class="opt-image" loading="lazy">'
              + '<span class="opt-zoom" role="button" tabindex="0" aria-label="' + esc(label) + '" title="' + esc(label) + '"><i class="fa-solid fa-magnifying-glass-plus"></i></span></span>' : '';
        return img ? '<span class="opt-body"><span' + cls + '>' + textHtml + '</span>' + img + '</span>' : '<span' + cls + '>' + textHtml + '</span>';
    };
    // Capture phase: runs before the answer's own click handler, so opening the picture never picks the answer.
    function openZoom(e) {
        var z = e.target.closest && e.target.closest('.opt-zoom');
        if (!z) return false;
        e.preventDefault();
        e.stopPropagation();
        var im = z.parentNode.querySelector('.opt-image');
        if (im && typeof window.toggleLightbox === 'function') window.toggleLightbox(im.src, im);
        return true;
    }
    document.addEventListener('click', openZoom, true);
    document.addEventListener('keydown', function (e) {
        if ((e.key === 'Enter' || e.key === ' ') && e.target.classList && e.target.classList.contains('opt-zoom')) openZoom(e);
    }, true);
})();
