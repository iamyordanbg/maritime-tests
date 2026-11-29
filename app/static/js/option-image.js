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
        var img = (opt && typeof opt === 'object' && opt.image)
            ? '<img src="' + esc(opt.image) + '" alt="Answer image" class="opt-image" loading="lazy">' : '';
        return img ? '<span class="opt-body"><span' + cls + '>' + textHtml + '</span>' + img + '</span>' : '<span' + cls + '>' + textHtml + '</span>';
    };
})();
