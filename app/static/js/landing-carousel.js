// Landing photo carousel (templates/_landing_bridge.html): crossfade to the next slide every 3 s.
// Pauses while the tab is hidden, while the section is off screen and while the user hovers/touches it;
// a click/tap anywhere on the photo (or a swipe) goes to the next/previous slide, the dots (bridgeGo) jump to a slide; both restart the timer. Does nothing when there is one slide.
(function () {
  'use strict';
  var sec = document.getElementById('bridge');
  if (!sec) return;
  var slides = sec.querySelectorAll('.bridge-slide');
  var dots = sec.querySelectorAll('.bridge-dot');
  if (slides.length < 2) return;
  var INTERVAL = 3000, cur = 0, timer = null, visible = false, held = false;

  function show(i) {
    cur = (i + slides.length) % slides.length;
    slides.forEach(function (s, n) {
      var on = n === cur;
      s.classList.toggle('on', on);
      if (on) s.removeAttribute('aria-hidden'); else s.setAttribute('aria-hidden', 'true');
      var img = s.querySelector('img');
      if (img && img.loading === 'lazy' && (on || n === (cur + 1) % slides.length)) img.loading = 'eager';
    });
    dots.forEach(function (d, n) { d.classList.toggle('on', n === cur); });
  }
  function stop() { if (timer) { clearInterval(timer); timer = null; } }
  function start() {
    stop();
    if (visible && !held && !document.hidden) timer = setInterval(function () { show(cur + 1); }, INTERVAL);
  }

  window.bridgeGo = function (i) { show(i); start(); };

  document.addEventListener('visibilitychange', start);
  // hover pause is for a real mouse only (on touch screens mouseenter fires on tap and would freeze the carousel)
  sec.addEventListener('pointerenter', function (e) { if (e.pointerType === 'mouse') { held = true; start(); } });
  sec.addEventListener('pointerleave', function (e) { if (e.pointerType === 'mouse') { held = false; start(); } });

  // click/tap on the photo -> next slide (dots have their own handler)
  sec.addEventListener('click', function (e) {
    if (e.target.closest('.bridge-dots')) return;
    if (sec.dataset.swiped) { delete sec.dataset.swiped; return; }
    window.bridgeGo(cur + 1);
  });
  // swipe left/right on touch screens
  var x0 = null;
  sec.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  sec.addEventListener('touchend', function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0; x0 = null;
    if (Math.abs(dx) > 50) { sec.dataset.swiped = '1'; window.bridgeGo(cur + (dx < 0 ? 1 : -1)); }
  }, { passive: true });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) show(cur); start(); }, { threshold: 0.3 }).observe(sec);
  } else { visible = true; start(); }
})();
