// Landing photo carousel (templates/_landing_bridge.html): crossfade to the next slide every 5 s.
// Pauses while the tab is hidden, while the section is off screen and while the user hovers/touches it;
// the dots (bridgeGo) jump to a slide and restart the timer. Does nothing when there is one slide.
(function () {
  'use strict';
  var sec = document.getElementById('bridge');
  if (!sec) return;
  var slides = sec.querySelectorAll('.bridge-slide');
  var dots = sec.querySelectorAll('.bridge-dot');
  if (slides.length < 2) return;
  var INTERVAL = 5000, cur = 0, timer = null, visible = false, held = false;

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
  sec.addEventListener('mouseenter', function () { held = true; start(); });
  sec.addEventListener('mouseleave', function () { held = false; start(); });
  if ('IntersectionObserver' in window) {
    new IntersectionObserver(function (e) { visible = e[0].isIntersecting; if (visible) show(cur); start(); }, { threshold: 0.3 }).observe(sec);
  } else { visible = true; start(); }
})();
