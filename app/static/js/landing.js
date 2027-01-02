/*
 * landing.js — behaviour of the public landing page (landing.html).
 * Server-side values come from window.LANDING_DATA (set in landing.html).
 * Loaded with `defer`, so the DOM is fully parsed when this runs.
 */

// ---------------------------------------------------------------- URL params
// ?register=1 / ?login=1 open the matching auth modal (used by /login and /register redirects)
(function () {
  var params = new URLSearchParams(window.location.search);
  if (params.get('register') === '1') {
    window.addEventListener('load', function () { setTimeout(openRegisterModal, 100); });
  }
  if (params.get('login') === '1') {
    window.addEventListener('load', function () { setTimeout(openLoginModal, 100); });
  }
  // The account was signed in on another device (?replaced=1&ip=...): a warning popup explains why the app was closed
  if (params.get('replaced') === '1') {
    window.addEventListener('load', function () {
      var modal = document.getElementById('deviceNoticeModal');
      if (!modal) return;
      var ip = params.get('ip') || '';
      var ipBox = document.getElementById('deviceNoticeIp');
      if (ipBox && /^[0-9a-fA-F:.]{3,45}$/.test(ip)) {   // only a real-looking IP is ever shown
        ipBox.querySelector('strong').textContent = ip;
        ipBox.hidden = false;
      }
      modal.style.display = 'block';
      var primary = modal.querySelector('.auth-submit-btn');
      if (primary) primary.focus();
      // the notice is shown once: a refresh must not bring it back
      if (window.history && history.replaceState) history.replaceState(null, '', location.pathname + location.hash);
    });
  }
})();

// ------------------------------------------------------- pageshow (back button)
window.addEventListener('pageshow', function() {
    ['loginModal','registerModal','forgotModal','otpModal','termsModal','privacyModal'].forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.style.display = 'none';
    });
});

// ------------------------------------------------------------------ checkout
function submitCheckoutForm(plan) {
  var form = document.createElement('form');
  form.method = 'POST';
  form.action = '/billing/checkout/' + plan;
  form.target = '_blank';
  document.body.appendChild(form);
  form.submit();
}

// After a successful login: continue with the plan chosen before logging in
window.addEventListener('load', function () {
  var plan = sessionStorage.getItem('pendingPlan');
  if (window.LANDING_DATA.isLoggedIn && plan) {
    sessionStorage.removeItem('pendingPlan');
    submitCheckoutForm(plan);
  }
});

// ---------- legal modal ----------
const LANDING_BG = document.documentElement.lang === 'bg';
const legalTitles = LANDING_BG ? {
  terms:   'Общи условия',
  privacy: 'Поверителност и данни',
  cookies: 'Политика за бисквитки',
  about:   'За нас'
} : {
  terms:   'Terms of Service',
  privacy: 'Privacy & Data',
  cookies: 'Cookie Policy',
  about:   'About us'
};

async function openLegalModal(type) {
  const title = legalTitles[type] || '';
  document.getElementById('legalModalTitle').textContent = title;
  document.getElementById('legalModalBody').innerHTML = '<p style="color:#9ca3af;text-align:center;padding:32px 0">' + (LANDING_BG ? 'Зареждане...' : 'Loading...') + '</p>';
  document.getElementById('legalModal').style.display = 'block';
  document.body.style.overflow = 'hidden';
  try {
    const res = await fetch('/' + type);
    const html = await res.text();
    document.getElementById('legalModalBody').innerHTML = html;
    document.getElementById('legalModalBody').scrollTop = 0;
  } catch(e) {
    document.getElementById('legalModalBody').innerHTML = '<p style="color:#dc2626;text-align:center;padding:32px 0">' + (LANDING_BG ? 'Грешка при зареждането на съдържанието.' : 'Error loading content.') + '</p>';
  }
}

function closeDeviceNotice() {
  var m = document.getElementById('deviceNoticeModal');
  if (m) m.style.display = 'none';
}

function closeLegalModal() {
  document.getElementById('legalModal').style.display = 'none';
  document.body.style.overflow = '';
}

document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') { closeLegalModal(); closeDeviceNotice(); }
});

// ---------- FAQ ----------
// FAQ
function toggleFaq(el){
  const item=el.parentElement;
  const was=item.classList.contains('open');
  document.querySelectorAll('.faq-item').forEach(i=>i.classList.remove('open'));
  if(!was)item.classList.add('open');
}
