// App language picker (templates/_app_lang.html, css/lang-switch.css): opens the list, saves the choice and reloads the page.
function closeAppLangMenus(except) {
  document.querySelectorAll('.app-lang.open').forEach(function (p) {
    if (p === except) return;
    p.classList.remove('open');
    var b = p.querySelector('.lang-btn');
    if (b) b.setAttribute('aria-expanded', 'false');
  });
}

function toggleAppLangMenu(btn) {
  var pick = btn.closest('.app-lang');
  var open = !pick.classList.contains('open');
  closeAppLangMenus(pick);
  pick.classList.toggle('open', open);
  btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}

async function chooseAppLang(el) {
  var fd = new FormData();
  fd.append('lang', el.dataset.lang);
  try {
    var r = await fetch('/set-language', { method: 'POST', body: fd });
    if (r.ok) window.location.reload();
  } catch (e) { /* network error: the language stays as it was */ }
}

document.addEventListener('click', function (e) {
  if (!e.target.closest('.app-lang')) closeAppLangMenus(null);
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') closeAppLangMenus(null);
});
