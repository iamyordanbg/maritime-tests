// app/static/js/library-flags.js
// Flag carousel of the library and the free demo (layouts/_library_flags.html). A flag is the administration (country) whose tests the
// page shows. The choice is saved in the cookie named by data-cookie (read by services/library_admin.py) and the page reloads with it.
// A tap on a flag, an arrow or a swipe on the carousel changes it.
function libSetAdmin(code) {
  var nav = document.getElementById('libFlags');
  if (!nav || !code || code === nav.dataset.current) return;
  document.cookie = nav.dataset.cookie + '=' + code + '; path=/; max-age=31536000; SameSite=Lax';
  try { sessionStorage.setItem('libFlagsReveal', '1'); } catch (e) {}     // phones: after the reload the flags go to the top of the screen
  window.location.reload();
}

function libPickAdmin(code) { libSetAdmin(code); }

function libStepAdmin(dir) {
  var nav = document.getElementById('libFlags');
  if (!nav) return;
  if (nav.classList.contains('is-solo')) return;       // only the chosen flag is left: no way to another country from here
  var codes = nav.dataset.codes.split(',');
  var i = codes.indexOf(nav.dataset.current);
  libSetAdmin(codes[(i + dir + codes.length) % codes.length]);
}

(function () {
  var nav = document.getElementById('libFlags');
  if (!nav) return;
  var x0 = null;
  nav.addEventListener('touchstart', function (e) { x0 = e.touches[0].clientX; }, { passive: true });
  nav.addEventListener('touchend', function (e) {
    if (x0 === null) return;
    var dx = e.changedTouches[0].clientX - x0;
    x0 = null;
    if (Math.abs(dx) > 40) libStepAdmin(dx < 0 ? 1 : -1);
  }, { passive: true });
})();

// Phones, after a flag was chosen: bring the flags to the top, so the choice below them (Maritime card / tonnage) is fully visible.
(function () {
  var pending = false;
  try { pending = sessionStorage.getItem('libFlagsReveal') === '1'; sessionStorage.removeItem('libFlagsReveal'); } catch (e) {}
  if (!pending || !window.matchMedia('(max-width: 767px)').matches) return;
  window.addEventListener('load', function () {
    setTimeout(function () {
      var nav = document.getElementById('libFlags');
      if (nav) nav.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }, 250);
  });
})();
