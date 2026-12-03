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
  openLandingNotice('Log in first', 'The news is available to registered users. Please log in to read it.', true);
}

// Contact popup (header / mobile menu / footer "Contact").
function openContactModal() {
  document.getElementById('contactModal').style.display = 'block';
}

function closeContactModal() {
  document.getElementById('contactModal').style.display = 'none';
}

// Header "News": a visitor goes straight to the login popup; a logged-in user opens the feed.
function newsHeaderClick() {
  if (window.LANDING_DATA.isLoggedIn) { window.location.href = '/feed'; return; }
  openLoginModal();
}

// Footer "Blog": counts the interest and tells the visitor the blog is under construction.
function blogClick() {
  fetch('/blog/interest', { method: 'POST' }).catch(function () {});
  openLandingNotice('Under construction', 'The blog is under construction. Stories, tips and insights from people with maritime experience are coming soon.', false);
}

document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') { closeLandingNotice(); closeContactModal(); }
});
