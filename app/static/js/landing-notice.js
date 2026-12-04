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

// Footer "Blog": counts the interest and tells the visitor the blog is under construction.
function blogClick() {
  fetch('/blog/interest', { method: 'POST' }).catch(function () {});
  var bg = document.documentElement.lang === 'bg';
  openLandingNotice(bg ? 'В процес на изграждане' : 'Under construction', bg ? 'Блогът е в процес на изграждане. Скоро ще има истории, съвети и наблюдения от хора с морски опит.' : 'The blog is under construction. Stories, tips and insights from people with maritime experience are coming soon.', false);
}

document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') { closeLandingNotice(); closeContactModal(); }
});
