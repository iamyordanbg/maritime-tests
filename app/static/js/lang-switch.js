/* Landing language picker (templates/_landing_lang.html, css/lang-switch.css).
   The choice is saved in the cookie "landing_lang"; "/" then opens the English landing for visitors who picked English. */
function setLangMenu(open) {
  var pick = document.getElementById('langPick');
  var btn = document.getElementById('langBtn');
  if (!pick || !btn) return;
  pick.classList.toggle('open', open);
  btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}

function toggleLangMenu() {
  var pick = document.getElementById('langPick');
  if (pick) setLangMenu(!pick.classList.contains('open'));
}

function chooseLandingLang(el) {
  var lang = el.dataset.lang;
  document.cookie = 'landing_lang=' + lang + '; path=/; max-age=31536000; SameSite=Lax';
}

document.addEventListener('click', function (e) {
  var pick = document.getElementById('langPick');
  if (pick && !pick.contains(e.target)) setLangMenu(false);
});
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') setLangMenu(false);
});
