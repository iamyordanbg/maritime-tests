/* Landing language switch (templates/_landing_lang_link.html, css/landing.css .ll*): the translate icon + the code of the current language;
   tapping it shows the other language under it. The choice is saved in the cookie "landing_lang"; "/" then opens the English landing for visitors who picked English. */
function toggleLangRow(btn) {
  var box = btn.closest('.ll');
  if (!box) return;
  var open = box.classList.toggle('open');
  btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function chooseLandingLang(el) {
  var lang = el.dataset.lang;
  document.cookie = 'landing_lang=' + lang + '; path=/; max-age=31536000; SameSite=Lax';
}

document.addEventListener('click', function (e) {
  document.querySelectorAll('.ll.open').forEach(function (box) {
    if (!box.contains(e.target)) {
      box.classList.remove('open');
      var b = box.querySelector('.ll-btn');
      if (b) b.setAttribute('aria-expanded', 'false');
    }
  });
});
document.addEventListener('keydown', function (e) {
  if (e.key !== 'Escape') return;
  document.querySelectorAll('.ll.open').forEach(function (box) {
    box.classList.remove('open');
    var b = box.querySelector('.ll-btn');
    if (b) b.setAttribute('aria-expanded', 'false');
  });
});
