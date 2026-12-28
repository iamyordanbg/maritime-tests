'use strict';
/* Places the lamp of the lighthouse photo (and so the beam) over the lamp of the picture, for any window size - the same maths as the website's landing page. */
(function () {
  var scene = document.getElementById('lhScene');
  if (!scene) return;
  var photo = scene.querySelector('.lh-photo');
  var pivot = scene.querySelector('.lamp-pivot');
  var NW = 1552, NH = 1013, LX = 395, LY = 285, FOCUS_X = 0.12, FOCUS_Y = 0.5;
  function place() {
    var cw = scene.clientWidth, ch = scene.clientHeight;
    if (!cw || !ch) return;
    var s = Math.max(cw / NW, ch / NH);
    var ox = -(NW * s - cw) * FOCUS_X, oy = -(NH * s - ch) * FOCUS_Y;
    photo.style.width = (NW * s) + 'px';
    photo.style.left = ox + 'px';
    photo.style.top = oy + 'px';
    pivot.style.left = (ox + LX * s) + 'px';
    pivot.style.top = (oy + LY * s) + 'px';
    pivot.style.transform = 'scale(' + s + ')';
  }
  window.addEventListener('resize', place);
  new MutationObserver(place).observe(document.body, { attributes: true, attributeFilter: ['class'] });
  place();
}());
