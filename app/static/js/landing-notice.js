// app/static/js/landing-notice.js
// Small notice popup of the landing page (same look as the maintenance / device notices, templates/landing.html #landingNoticeModal):
// footer "News" (visitors without an account are asked to log in first) and footer "Blog" (under construction).
function openLandingNotice(title, text, withLogin) {
  document.getElementById('landingNoticeTitle').textContent = title;
  document.getElementById('landingNoticeText').textContent = text;
  document.getElementById('landingNoticeLogin').style.display = withLogin ? 'block' : 'none';
  document.getElementById('landingNoticeOk').style.display = withLogin ? 'none' : 'block';
  document.getElementById('landingNoticeModal').style.display = 'block';
  (withLogin ? document.getElementById('landingNoticeLogin') : document.getElementById('landingNoticeOk')).focus();
}

function closeLandingNotice() {
  document.getElementById('landingNoticeModal').style.display = 'none';
}

function landingNoticeLogin() {
  closeLandingNotice();
  openLoginModal();
}

// Footer "News": the news feed is for logged-in users; a visitor gets a prompt to log in first.
function newsClick() {
  if (window.LANDING_DATA.isLoggedIn) { window.location.href = '/feed'; return; }
  var bg = document.documentElement.lang === 'bg';
  openLandingNotice(bg ? 'Първо влез в акаунта' : 'Log in first', bg ? 'Новините са достъпни за регистрирани потребители. Влез в акаунта си, за да ги прочетеш.' : 'The news is available to registered users. Please log in to read it.', true);
}

// Contact popup (header / mobile menu / footer "Contact").
function openContactModal() {
  document.getElementById('contactModal').style.display = 'block';
}

function closeContactModal() {
  document.getElementById('contactModal').style.display = 'none';
}

// Contact popup: a tap on an e-mail copies the address (no mail program is opened) and the row says "Copied" for a moment.
function copyContactEmail(btn) {
  var email = btn.dataset.email;
  var value = btn.querySelector('.ct-value');
  var done = function () {
    value.textContent = btn.dataset.copied;
    btn.classList.add('is-copied');
    clearTimeout(btn._copyTimer);
    btn._copyTimer = setTimeout(function () { value.textContent = email; btn.classList.remove('is-copied'); }, 1500);
  };
  if (navigator.clipboard && navigator.clipboard.writeText) { navigator.clipboard.writeText(email).then(done, function () { copyContactFallback(email) && done(); }); return; }
  if (copyContactFallback(email)) done();
}

function copyContactFallback(text) {
  var ta = document.createElement('textarea');
  ta.value = text; ta.setAttribute('readonly', ''); ta.style.position = 'fixed'; ta.style.opacity = '0';
  document.body.appendChild(ta); ta.select();
  var ok = false;
  try { ok = document.execCommand('copy'); } catch (e) {}
  document.body.removeChild(ta);
  return ok;
}

// Footer "Blog": counts the interest and tells the visitor the blog is under construction.
function blogClick() {
  fetch('/blog/interest', { method: 'POST' }).catch(function () {});
  var bg = document.documentElement.lang === 'bg';
  openLandingNotice(bg ? 'В процес на изграждане' : 'Under construction', bg ? 'Блогът е в процес на изграждане. Скоро ще има истории, съвети и наблюдения от хора с морски опит.' : 'The blog is under construction. Stories, tips and insights from people with maritime experience are coming soon.', false);
}

document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') { closeLandingNotice(); closeContactModal(); }
});
