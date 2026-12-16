// Base layout логика - извлечена от app/templates/layouts/base.html
// (keep-alive ping, глобални UI помощни функции и т.н.)

// Реален "keep-alive" ping — само докато потребителят действително е активен
// (мърда мишка/клавиатура/клик). При INACTIVITY_TIMEOUT_MINUTES (подадена стойност)
// минути без реално действие спираме всички фонови заявки и връщаме към login,
// вместо да продължаваме да питаме сървъра безкрайно.
(function() {
    const TIMEOUT_MS = INACTIVITY_TIMEOUT_MINUTES * 60 * 1000;
    let lastActivity = Date.now();
    let pingTimer = null;

    ['mousemove', 'keydown', 'click', 'scroll', 'touchstart'].forEach(evt =>
        document.addEventListener(evt, () => { lastActivity = Date.now(); }, { passive: true })
    );

    pingTimer = setInterval(() => {
        const idleMs = Date.now() - lastActivity;
        if (idleMs > TIMEOUT_MS) {
            clearInterval(pingTimer);
            window.location.href = LOGIN_URL;
            return;
        }
        // 401 = this account was signed in on another device -> back to the login with a notice
        // renews the server's inactivity timer only if the user really did something since the last ping
        const active = (Date.now() - lastActivity) < 4 * 60 * 1000;
        fetch(active ? '/ping?active=1' : '/ping').then(r => { if (r.status === 401) r.json().then(d => window.location.replace(d.error === 'account_deleted' ? '/' : '/?replaced=1' + (d.ip ? '&ip=' + encodeURIComponent(d.ip) : ''))); }).catch(() => {});
    }, 4 * 60 * 1000);
})();

// Signed in on another device -> this device must learn about it right away (not only on its next click):
// poll every 15 s while the page is visible, check at once when the tab/app comes back to the front or the network
// returns (phones pause timers in the background), and react to a 401 from ANY request of the page.
(function() {
    function leave(d) {
        window.location.replace(d && d.error === 'account_deleted' ? '/'
            : '/?replaced=1' + (d && d.ip ? '&ip=' + encodeURIComponent(d.ip) : ''));
    }
    var leaving = false;
    function handle(r) {
        if (leaving || r.status !== 401) return;
        r.clone().json().then(function(d) {
            if (d && d.error === 'session_expired') { leaving = true; window.location.replace(LOGIN_URL); return; }
            if (d && (d.error === 'session_replaced' || d.error === 'account_deleted')) { leaving = true; leave(d); }
        }).catch(function() {});
    }
    var nativeFetch = window.fetch.bind(window);
    window.fetch = function() {
        return nativeFetch.apply(null, arguments).then(function(r) { handle(r); return r; });
    };
    function check() { if (!document.hidden) nativeFetch('/session-check', {cache: 'no-store'}).then(handle).catch(function() {}); }
    setInterval(check, 15 * 1000);
    document.addEventListener('visibilitychange', check);
    window.addEventListener('focus', check);
    window.addEventListener('pageshow', check);
    window.addEventListener('online', check);
})();


// Cloudflare Turnstile (login / register), run on submit: the widget stays invisible, the check starts when the
// user presses Login / Create account and only shows something if Cloudflare needs an interaction or fails.
// api.js is loaded with render=explicit. No-op ('' token) when the protection is off (no widget on the page).
const TURNSTILE_ERROR_BOX = {loginModal: 'loginError', registerModal: 'registerError'};
const _turnstileWaiting = {};
function _turnstileDone(modalId, token) {
  const resolve = _turnstileWaiting[modalId];
  if (resolve) { delete _turnstileWaiting[modalId]; resolve(token); }
}
function _turnstileWidget(modalId) {
  const el = document.querySelector('#' + modalId + ' .cf-turnstile');
  if (!window.turnstile || !el) return null;
  if (!el.dataset.widgetId) {
    el.dataset.widgetId = turnstile.render(el, {
      sitekey: el.dataset.sitekey,
      theme: 'dark',
      appearance: 'interaction-only',
      execution: 'execute',
      callback: function (token) { _turnstileDone(modalId, token); },
      'timeout-callback': function () { _turnstileDone(modalId, null); },
      'error-callback': function (code) {
        const box = document.getElementById(TURNSTILE_ERROR_BOX[modalId]);
        if (box) { box.textContent = t('Anti-bot check failed (error ') + code + t('). Please reload the page and try again.'); box.style.display = 'block'; }
        _turnstileDone(modalId, null);
        return true;
      },
    });
  }
  return el.dataset.widgetId;
}
// New check for one modal's form (clears an old token). Safe to call when the protection is off.
function resetTurnstile(modalId) {
  const id = _turnstileWidget(modalId);
  if (id) turnstile.reset(id);
}
// Runs the check: '' = protection off, token string = passed, null = failed / not loaded / timed out.
function getTurnstileToken(modalId) {
  return new Promise(function (resolve) {
    if (!document.querySelector('#' + modalId + ' .cf-turnstile')) { resolve(''); return; }
    const id = _turnstileWidget(modalId);
    if (!id) { resolve(null); return; }
    _turnstileWaiting[modalId] = resolve;
    turnstile.reset(id);
    turnstile.execute(id);
    setTimeout(function () { _turnstileDone(modalId, null); }, 25000);
  });
}
// Shown when the check did not pass and nothing more specific (an error code) is already on screen.
function turnstileFailed(errBox, btn, label) {
  if (errBox.style.display !== 'block') {
    errBox.textContent = t('Anti-bot verification failed. Please try again.');
    errBox.style.display = 'block';
  }
  btn.textContent = label; btn.disabled = false;
}

function openLoginModal(keepPlan) {
  // От директния "Login" бутон чистим остатъчен pendingPlan от sessionStorage, за да не
  // се прикачи неволно стар избран план към login заявката и да пренасочи потребителя
  // към checkout без да е искал. Изключение: "Login here" от регистрацията в plan-selection
  // flow (keepPlan=true) - там избраният план трябва да стигне до плащането.
  if (!keepPlan) sessionStorage.removeItem('pendingPlan');
  document.getElementById('loginModal').style.display = 'block';
  document.getElementById('loginError').style.display = 'none';
  resetTurnstile('loginModal');
  // Clear fields but keep autocomplete for dropdown on click
  document.getElementById('loginEmail').value = '';
  document.getElementById('loginPassword').value = '';
  setTimeout(() => document.getElementById('loginEmail').focus(), 100);
}
function closeLoginModal() {
  document.getElementById('loginModal').style.display = 'none';
}
function toggleModalPass() {
  const i = document.getElementById('loginPassword');
  const ic = document.getElementById('modalEyeIcon');
  i.type = i.type === 'password' ? 'text' : 'password';
  ic.className = i.type === 'password' ? 'fa-solid fa-eye' : 'fa-solid fa-eye-slash';
}
document.addEventListener('keydown', e => { if(e.key==='Escape') closeLoginModal(); });
async function submitLogin(e) {
  e.preventDefault();
  const email = document.getElementById('loginEmail').value;
  const pass = document.getElementById('loginPassword').value;
  const btn = document.getElementById('loginSubmit');
  const err = document.getElementById('loginError');
  btn.textContent = t('Verifying...'); btn.disabled = true; err.style.display = 'none';
  const token = await getTurnstileToken('loginModal');
  if (token === null) { turnstileFailed(err, btn, t('Login')); return; }
  btn.textContent = t('Signing in...');
  const fd = new FormData();
  fd.append('email', email);
  fd.append('password', pass);
  if (token) fd.append('cf-turnstile-response', token);
  const pendingPlan = sessionStorage.getItem('pendingPlan');
  if (pendingPlan) fd.append('pending_plan', pendingPlan);
  const res = await fetch('/login', {method:'POST', body:fd, redirect:'manual', headers:{'X-Requested-With':'XMLHttpRequest'}});
  
  // Handle JSON response from AJAX login
  const ct = res.headers.get('Content-Type') || '';
  if (ct.includes('application/json')) {
    const data = await res.clone().json();
    if (data.success) {
      // Show loading overlay immediately to hide landing page flash
      document.body.style.opacity = '0';
      document.body.style.transition = 'opacity 0.1s';
      window.location.replace(data.redirect || '/dashboard');
      return;
    }
    if (data.message) {   // e.g. the anti-bot verification failed
      err.textContent = data.message;
      err.style.display = 'block';
      resetTurnstile('loginModal');
      btn.textContent = t('Login'); btn.disabled = false;
      return;
    }
  }
  
  if (res.type === 'opaqueredirect' || res.status === 302 || res.redirected) {
    // Check if redirected to verify-otp
    closeRegisterModal();
    // Get email from form
    const regEmail = document.getElementById('regEmail').value;
    openOtpModal(regEmail);
    return;
  }
  const text = await res.text();
  if (text.includes('Wrong') || text.includes('Invalid') || res.status >= 400) {
    err.textContent = t('Wrong email or password.');
    err.style.display = 'block';
    resetTurnstile('loginModal');
  } else {
    window.location.href = '/';
  }
  btn.textContent = t('Login'); btn.disabled = false;
}


function openRegisterModal() {
  if (window.REG_PAUSED) { openMaintenanceModal(); return; }   // sign-ups paused: no form
  document.getElementById('registerModal').style.display = 'block';

  document.getElementById('regEmail').value = '';
  document.getElementById('regPassword').value = '';
  document.getElementById('registerError').style.display = 'none';
  document.getElementById('registerSuccess').style.display = 'none';
  // След успешна регистрация бутонът остава "Please wait..." - връщаме го всеки път.
  const regBtn = document.getElementById('regSubmit');
  regBtn.textContent = t('Create account');
  regBtn.disabled = false;
  checkRegStrength('');
  resetTurnstile('registerModal');
}
function closeRegisterModal() {
  document.getElementById('registerModal').style.display = 'none';
}
function toggleRegPass() {
  const i = document.getElementById('regPassword');
  const ic = document.getElementById('regEyeIcon');
  i.type = i.type === 'password' ? 'text' : 'password';
  ic.className = i.type === 'password' ? 'fa-solid fa-eye' : 'fa-solid fa-eye-slash';
}
function checkRegStrength(val) {
  const bars = [document.getElementById('rbar1'), document.getElementById('rbar2'), document.getElementById('rbar3')];
  const label = document.getElementById('regStrengthLabel');
  if (!bars[0]) return;
  const score = passwordScore(val);
  const colors = ['#EF4444','#F59E0B','#22C55E'];
  const labels = ['',t('Weak'),t('Medium'),t('Strong')];
  const lcolors = ['','#EF4444','#F59E0B','#22C55E'];
  bars.forEach((b,i) => b.style.background = val.length === 0 ? '#e5e7eb' : i < score ? colors[score-1] : '#e5e7eb');
  if (label) { label.textContent = val.length > 0 ? labels[score] : ''; label.style.color = lcolors[score] || ''; }
}

// Ясен стандарт за сложност на парола (NIST/OWASP базиран):
// Минимум 8 символа, и поне 3 от 4-те категории: главна буква, малка буква, цифра, специален знак.
// Връща 0 (празно), 1 (слаба), 2 (средна) или 3 (силна).
function passwordScore(val) {
  if (!val) return 0;
  if (val.length < 8) return 1; // под минимума — винаги слаба

  const hasUpper = /[A-Z]/.test(val);
  const hasLower = /[a-z]/.test(val);
  const hasDigit = /[0-9]/.test(val);
  const hasSpecial = /[^a-zA-Z0-9]/.test(val);
  const categories = [hasUpper, hasLower, hasDigit, hasSpecial].filter(Boolean).length;

  if (categories <= 1) return 1;                          // слаба
  if (categories === 2) return 2;                          // средна
  if (categories === 3) return val.length >= 12 ? 3 : 2;    // 3 категории: силна само ако е и достатъчно дълга
  return 3;                                                 // всичките 4 категории — силна
}
function onTurnstileSuccess(token) {
  // Token received - enable submit button
  const btn = document.getElementById('regSubmit');
  if (btn) btn.disabled = false;
}

// Execute Turnstile automatically when modal opens
function executeTurnstile() {
  resetTurnstile('registerModal');
}

document.addEventListener('keydown', e => { if(e.key==='Escape') closeRegisterModal(); });
async function submitRegister(e) {
  e.preventDefault();
  if (window.REG_PAUSED) { closeRegisterModal(); openMaintenanceModal(); return; }
  const name = '';
  const email = document.getElementById('regEmail').value;
  const pass = document.getElementById('regPassword').value;
  const err = document.getElementById('registerError');
  const suc = document.getElementById('registerSuccess');
  const btn = document.getElementById('regSubmit');
  if (pass.length < 6) { err.textContent=t('Password must be at least 6 characters.'); err.style.display='block'; return; }
  if (!/[0-9]/.test(pass) || !/[a-zA-Z]/.test(pass)) { err.textContent=t('Password must contain letters AND numbers.'); err.style.display='block'; return; }
  btn.textContent=t('Verifying...'); btn.disabled=true; err.style.display='none';
  const token = await getTurnstileToken('registerModal');
  if (token === null) { turnstileFailed(err, btn, t('Create account')); return; }
  btn.textContent=t('Please wait...');
  const fd = new FormData();
  fd.append('name', name);
  fd.append('email', email);
  fd.append('password', pass);
  if (token) fd.append('cf-turnstile-response', token);
  const pendingPlan = sessionStorage.getItem('pendingPlan');
  if (pendingPlan) fd.append('pending_plan', pendingPlan);
  const res = await fetch('/register', {method:'POST', body:fd, redirect:'manual'});
  
  // 302 redirect = success
  if (res.type === 'opaqueredirect' || res.status === 302 || res.redirected) {
    // Check if redirected to verify-otp
    closeRegisterModal();
    // Get email from form
    const regEmail = document.getElementById('regEmail').value;
    openOtpModal(regEmail);
    return;
  }
  
  // 200 = error, read the flash message
  const text = await res.text();
  const parser = new DOMParser();
  const doc = parser.parseFromString(text, 'text/html');
  
  // Try to find flash message in response
  const flashEl = doc.querySelector('[class*="bg-red"], [class*="rose"], [class*="error"]');
  let errMsg = flashEl ? flashEl.textContent.trim() : '';
  
  if (!errMsg) {
    if (text.includes('already registered')) errMsg = t('This email is already registered.');
    else if (text.includes('Invalid email')) errMsg = t('Invalid email address.');
    else if (text.includes('Too many')) errMsg = t('Too many attempts. Try again in 1 hour.');
    else if (text.includes('verification')) errMsg = t('Anti-bot verification failed.');
    else errMsg = t('Registration error. Please try again.');
  }
  
  err.textContent = errMsg;
  err.style.display = 'block';
  resetTurnstile('registerModal');
  btn.textContent=t('Create account'); btn.disabled=false;
}


let otpTimerInterval = null;

function openOtpModal(email) {
  document.getElementById('otpModal').style.display = 'block';
  document.getElementById('otpEmailDisplay').textContent = email;
  document.getElementById('otpError').style.display = 'none';
  // Clear inputs
  document.querySelectorAll('.otp-digit').forEach(d => d.value = '');
  // Start timer
  startOtpTimer();
  setTimeout(() => document.querySelector('.otp-digit').focus(), 100);
}

function closeOtpModal() {
  document.getElementById('otpModal').style.display = 'none';
  if (otpTimerInterval) clearInterval(otpTimerInterval);
}

// X горе вдясно + Esc затварят OTP прозореца (и Esc затваря "Forgot password").
// Регистрацията остава в сесията - потребителят може да поиска нов код.
(function () {
  // Делегиране: base.js може да се зареди преди разметката на модала.
  document.addEventListener('click', function (e) {
    if (e.target.closest && e.target.closest('#otpCloseBtn')) closeOtpModal();
  });
  document.addEventListener('keydown', function (e) {
    if (e.key !== 'Escape') return;
    closeOtpModal();
    closeForgotModal();
  });
})();

function startOtpTimer() {
  if (otpTimerInterval) clearInterval(otpTimerInterval);
  let seconds = 300;
  const timerEl = document.getElementById('otpTimer');
  const resendBtn = document.getElementById('resendOtpBtn');
  if (resendBtn) {
    resendBtn.style.display = 'none';
    resendBtn.textContent = t('Resend code');
    resendBtn.disabled = false;
  }
  if (timerEl) timerEl.style.color = '';
  otpTimerInterval = setInterval(() => {
    seconds--;
    const m = Math.floor(seconds / 60);
    const s = seconds % 60;
    timerEl.textContent = m + ':' + (s < 10 ? '0' : '') + s;
    if (seconds <= 0) {
      clearInterval(otpTimerInterval);
      timerEl.textContent = '0:00';
      timerEl.style.color = '#ef4444';
      if (resendBtn) resendBtn.style.display = 'inline-block';
    }
  }, 1000);
}

function otpMoveNext(input) {
  const digits = document.querySelectorAll('.otp-digit');
  const idx = Array.from(digits).indexOf(input);
  if (input.value && idx < digits.length - 1) {
    digits[idx + 1].focus();
  }
  const code = Array.from(digits).map(d => d.value).join('');
  document.getElementById('otpHidden').value = code;
  if (code.length === 6 && Array.from(digits).every(d => d.value)) {
    setTimeout(() => document.getElementById('otpForm').dispatchEvent(new Event('submit', {bubbles: true, cancelable: true})), 120);
  }
}

function otpMovePrev(e, input) {
  if (e.key === 'Backspace' && !input.value) {
    const digits = document.querySelectorAll('.otp-digit');
    const idx = Array.from(digits).indexOf(input);
    if (idx > 0) digits[idx - 1].focus();
  }
}

document.addEventListener('paste', function(e) {
  if (!document.getElementById('otpModal').style.display || document.getElementById('otpModal').style.display === 'none') return;
  const text = (e.clipboardData || window.clipboardData).getData('text').replace(/\D/g, '').slice(0, 6);
  const digits = document.querySelectorAll('.otp-digit');
  text.split('').forEach((c, i) => { if (digits[i]) digits[i].value = c; });
  document.getElementById('otpHidden').value = Array.from(digits).map(d => d.value).join('');
  if (digits[text.length - 1]) digits[text.length - 1].focus();
  if (text.length === 6) {
    setTimeout(() => document.getElementById('otpForm').dispatchEvent(new Event('submit', {bubbles: true, cancelable: true})), 120);
  }
});

let _otpSubmitting = false;
async function submitOTP(e) {
  e.preventDefault();
  if (_otpSubmitting) return;   // the code is sent automatically after the 6th digit AND by the Verify button - never twice at once
  const otp = document.getElementById('otpHidden').value;
  const err = document.getElementById('otpError');
  const btn = document.getElementById('otpSubmit');

  if (otp.length < 6) {
    err.textContent = t('Enter all 6 digits.');
    err.style.display = 'block';
    return;
  }

  _otpSubmitting = true;
  btn.textContent = t('Verifying...');
  btn.disabled = true;
  err.style.display = 'none';
  let leaving = false;   // true when the page is on its way to the dashboard: keep everything locked

  try {
    const fd = new FormData();
    fd.append('otp', otp);

    const res = await fetch('/verify-otp', {
      method: 'POST', body: fd,
      headers: {'Accept': 'application/json'}
    });

    if (res.ok) {
      const data = await res.clone().json().catch(() => null);
      if (data && data.success) {
        leaving = true;
        clearInterval(otpTimerInterval);
        document.body.style.opacity = '0';
        window.location.replace(data.redirect || '/dashboard');
        return;
      }
    }

    if (res.status === 302 || res.redirected) {
      leaving = true;
      clearInterval(otpTimerInterval);
      document.body.style.opacity = '0';
      window.location.replace('/dashboard');
      return;
    }

    const text = await res.text();
    if (text.includes('Wrong')) {
      err.textContent = t('Wrong code. Try again.');
    } else if (text.includes('expired')) {
      err.textContent = t('Code expired. Please register again.');
    } else {
      err.textContent = t('Something went wrong. Try again.');
    }
    err.style.display = 'block';
  } catch (ex) {
    err.textContent = t('Something went wrong. Try again.');   // network error: the form must stay usable
    err.style.display = 'block';
  } finally {
    if (!leaving) {
      _otpSubmitting = false;
      btn.textContent = t('Verify');
      btn.disabled = false;
    }
  }
}


let forgotTimerInt = null;

function openForgotModal() {
  closeLoginModal();
  document.getElementById('forgotModal').style.display = 'block';
  fShowStep(1);
  document.getElementById('forgotEmail').value = '';
  document.getElementById('fStep1Error').style.display = 'none';
  setTimeout(() => document.getElementById('forgotEmail').focus(), 100);
}

function closeForgotModal() {
  document.getElementById('forgotModal').style.display = 'none';
  if (forgotTimerInt) clearInterval(forgotTimerInt);
}

function fShowStep(n) {
  [1,2,3].forEach(i => document.getElementById('fStep'+i).style.display = i===n?'block':'none');
}

let _forgotSending = false;
async function forgotSendOTP(btn) {
  if (_forgotSending) return;   // a 2nd click while the request is running would send a 2nd email with a new code (the first one stops working)
  const email = document.getElementById('forgotEmail').value;
  const err = document.getElementById('fStep1Error');
  if (!email) { err.textContent=t('Enter an email'); err.style.display='block'; return; }
  _forgotSending = true;
  const label = btn.textContent;
  btn.disabled = true; btn.textContent = t('Sending...');
  err.style.display = 'none';
  try {
    const fd = new FormData(); fd.append('email', email);
    const r = await fetch('/reset-password', {method:'POST', body:fd});
    const d = await r.json();
    if (d.success) {
      document.getElementById('fStep2Email').textContent = email;
      document.querySelectorAll('.fotp').forEach(i => i.value='');
      document.getElementById('fStep2Error').style.display='none';
      document.getElementById('forgotResendBtn').style.display='none';
      fShowStep(2);
      startForgotTimer();
      setTimeout(() => document.querySelector('.fotp').focus(), 100);
    } else {
      err.textContent = d.message||t('Error'); err.style.display='block';
    }
  } catch (e) {
    err.textContent = t('Something went wrong. Try again.'); err.style.display='block';
  } finally {
    _forgotSending = false;
    btn.disabled = false; btn.textContent = label;
  }
}

function startForgotTimer() {
  if (forgotTimerInt) clearInterval(forgotTimerInt);
  let sec = 300;
  const el = document.getElementById('forgotTimer');
  el.style.color = '#635BFF';
  forgotTimerInt = setInterval(() => {
    sec--;
    const m = Math.floor(sec/60), s = sec%60;
    el.textContent = m+':'+(s<10?'0':'')+s;
    if (sec <= 0) {
      clearInterval(forgotTimerInt);
      el.textContent='0:00'; el.style.color='#ef4444';
      document.getElementById('forgotResendBtn').style.display='inline';
    }
  }, 1000);
}

function fotpNext(input) {
  const d = document.querySelectorAll('.fotp');
  const i = Array.from(d).indexOf(input);
  if (input.value && i < d.length-1) d[i+1].focus();
  // Автоматично изпращане при 6 попълнени цифри - огледално на otpMoveNext()
  // (регистрационната OTP форма), без нужда от видим "Confirm" бутон.
  if (Array.from(d).every(x => x.value) && Array.from(d).map(x => x.value).join('').length === 6) {
    setTimeout(() => forgotVerifyOTP(), 120);
  }
}
function fotpPrev(e, input) {
  if (e.key==='Backspace' && !input.value) {
    const d = document.querySelectorAll('.fotp');
    const i = Array.from(d).indexOf(input);
    if (i>0) d[i-1].focus();
  }
}

document.addEventListener('paste', function(e) {
  const modal = document.getElementById('forgotModal');
  const step2 = document.getElementById('fStep2');
  if (!modal || modal.style.display === 'none' || !step2 || step2.style.display === 'none') return;
  const text = (e.clipboardData || window.clipboardData).getData('text').replace(/\D/g, '').slice(0, 6);
  const digits = document.querySelectorAll('.fotp');
  text.split('').forEach((c, i) => { if (digits[i]) digits[i].value = c; });
  if (digits[text.length - 1]) digits[text.length - 1].focus();
  if (text.length === 6) {
    setTimeout(() => forgotVerifyOTP(), 120);
  }
});

async function forgotResend() {
  const email = document.getElementById('fStep2Email').textContent;
  const btn = document.getElementById('forgotResendBtn');
  btn.textContent=t('Sending...'); btn.disabled=true;
  const fd = new FormData(); fd.append('email', email);
  const r = await fetch('/reset-password', {method:'POST', body:fd});
  const d = await r.json();
  if (d.success) {
    document.querySelectorAll('.fotp').forEach(i=>i.value='');
    btn.style.display='none'; btn.disabled=false;
    btn.textContent=t('Resend code');
    startForgotTimer();
    document.querySelector('.fotp').focus();
  } else {
    btn.textContent=t('Error. Please try again.'); btn.disabled=false;
  }
}

async function forgotVerifyOTP() {
  const otp = Array.from(document.querySelectorAll('.fotp')).map(d=>d.value).join('');
  const err = document.getElementById('fStep2Error');
  if (otp.length<6) { err.textContent=t('Enter all 6 digits'); err.style.display='block'; return; }
  const fd = new FormData(); fd.append('otp', otp);
  const r = await fetch('/reset-password', {method:'POST', body:fd});
  const d = await r.json();
  if (d.success) {
    if (forgotTimerInt) clearInterval(forgotTimerInt);
    document.getElementById('fNewPass').value='';
    document.getElementById('fConfPass').value='';
    document.getElementById('fStep3Error').style.display='none';
    fShowStep(3);
    setTimeout(() => document.getElementById('fNewPass').focus(), 100);
  } else {
    err.textContent=d.message||t('Wrong code'); err.style.display='block';
  }
}

function fToggle(id, iconId) {
  const i=document.getElementById(id), ic=document.getElementById(iconId);
  i.type=i.type==='password'?'text':'password';
  ic.className=i.type==='password'?'fa-solid fa-eye':'fa-solid fa-eye-slash';
}

function fCheckStr(val) {
  const bars=[document.getElementById('fb1'),document.getElementById('fb2'),document.getElementById('fb3')];
  const label=document.getElementById('fStrLabel');
  const score = passwordScore(val);
  const colors=['#EF4444','#F59E0B','#22C55E'];
  bars.forEach((b,i)=>b.style.background=val.length===0?'#e5e7eb':i<score?colors[score-1]:'#e5e7eb');
  label.textContent=val.length>0?['',t('Weak'),t('Medium'),t('Strong')][score]:'';
  label.style.color=['','#EF4444','#F59E0B','#22C55E'][score];
}

function fCheckMatch() {
  const p1=document.getElementById('fNewPass').value, p2=document.getElementById('fConfPass').value;
  const msg=document.getElementById('fMatchMsg');
  if(!p2){msg.style.display='none';return;}
  msg.textContent=p1===p2?t('✓ Passwords match'):t('✗ Passwords do not match');
  msg.style.color=p1===p2?'#22C55E':'#EF4444';
  msg.style.display='block';
}

async function forgotSubmitPass() {
  const p=document.getElementById('fNewPass').value, c=document.getElementById('fConfPass').value;
  const err=document.getElementById('fStep3Error');
  if(p!==c){err.textContent=t('Passwords do not match');err.style.display='block';return;}
  if(p.length<6){err.textContent=t('Password is too short');err.style.display='block';return;}
  const fd=new FormData(); fd.append('password',p); fd.append('confirm_password',c);
  const r=await fetch('/reset-password',{method:'POST',body:fd});
  const d=await r.json();
  if(d.success){
    closeForgotModal();
    window.location.replace(d.redirect||'/?login=1');
  } else {
    err.textContent=d.message||t('Error'); err.style.display='block';
  }
}
// OTP resend
function resendOTP() {
  const btn = document.getElementById('resendOtpBtn');
  btn.textContent = t('Sending...');
  btn.disabled = true;
  fetch('/resend-otp', {method: 'POST'})
    .then(r => r.json())
    .then(d => {
      if (d.success) {
        btn.textContent = t('Code sent!');
        // Restart timer
        startOtpTimer();
        setTimeout(() => {
          btn.textContent = t('Resend code');
          btn.disabled = false;
          btn.style.display = 'none';
        }, 3000);
      } else {
        btn.textContent = t('Something went wrong. Try again.');
        btn.disabled = false;
      }
    });
}

function googleUrl() {
    // Избраният план тръгва с Google входа (сървърът го пази за след callback-а).
    var plan = sessionStorage.getItem('pendingPlan');
    return '/auth/google' + (plan ? '?plan=' + encodeURIComponent(plan) : '');
}

function googleRegisterWithTerms(e) {
    e.preventDefault();
    window.location.href = googleUrl();
}

// "Login with Google" в login модала също носи избрания план.
document.addEventListener('click', function (e) {
    var a = e.target.closest && e.target.closest('a.auth-google-btn[href="/auth/google"]');
    if (!a) return;
    e.preventDefault();
    window.location.href = googleUrl();
});

function openTerms(e) { if(e) e.preventDefault(); const m=document.getElementById('termsModal'); m.style.display='flex'; m.style.alignItems='center'; m.style.justifyContent='center'; }
function openPrivacy(e) { if(e) e.preventDefault(); const m=document.getElementById('privacyModal'); m.style.display='flex'; m.style.alignItems='center'; m.style.justifyContent='center'; }
document.addEventListener('keydown', function(e) {
    if(e.key==='Escape') {
        document.getElementById('termsModal').style.display='none';
        document.getElementById('privacyModal').style.display='none';
    }
});


window.addEventListener('pageshow', function() {
    ['loginModal','registerModal','forgotModal','termsModal','privacyModal'].forEach(function(id) {
        var el = document.getElementById(id);
        if (el) el.style.display = 'none';
    });
});

// Support Center popup логиката е ЕДИНСТВЕНО в admin_sidebar.js (admin панела) -
// тук преди имаше пълен дубликат (стара, inline-style базирана версия), който
// причиняваше global function name collision с правилната версия (последно
// зареденият файл презаписваше openSupportPopup/closeSupportPopup за ЦЯЛАТА
// страница, включително бутони wire-нати от admin_sidebar.js).

// ── Flash message auto-remove ──
setTimeout(() => { const el = document.getElementById('flash-container'); if(el) el.remove(); }, 7000);

// ── Animated favicon (M -> lighthouse transition) ──
(function(){
var c=document.createElement('canvas');c.width=c.height=32;
var x=c.getContext('2d'),lk=document.getElementById('dynFav');
if(!window._lhStart)window._lhStart=Date.now();
var S=window._lhStart,CY=73000,SLIDE=800,ME=60000,LE=71000,BK=72000;

function bg(){x.clearRect(0,0,32,32);x.fillStyle='#0B132B';x.beginPath();x.moveTo(5,0);x.lineTo(27,0);x.quadraticCurveTo(32,0,32,5);x.lineTo(32,27);x.quadraticCurveTo(32,32,27,32);x.lineTo(5,32);x.quadraticCurveTo(0,32,0,27);x.lineTo(0,5);x.quadraticCurveTo(0,0,5,0);x.closePath();x.fill();}

function M(ox){x.save();x.fillStyle='#fff';x.font='bold 26px Georgia,serif';x.textAlign='center';x.textBaseline='middle';x.fillText('M',16+ox,17);x.restore();}

function LH(ox,bt){
  var cx=16+ox,top=7,bot=26;
  x.save();x.fillStyle='#fff';
  x.beginPath();x.moveTo(cx-1.3,top+3);x.lineTo(cx+1.3,top+3);x.lineTo(cx+2.2,bot);x.lineTo(cx-2.2,bot);x.closePath();x.fill();
  x.fillRect(cx-3.5,bot,7,1.8);
  x.fillStyle='#0B132B';
  x.fillRect(cx-0.9,top+6,1.8,1);x.fillRect(cx-0.9,top+9,1.8,1);x.fillRect(cx-0.9,top+12,1.8,1);
  x.fillStyle='#fff';x.fillRect(cx-2.2,top,4.4,3.5);x.beginPath();x.arc(cx,top,2.2,Math.PI,0);x.fill();
  var cosA=Math.cos(bt*Math.PI*2),bv=Math.abs(cosA);
  if(bv>0.03){
    var dir=cosA>0?1:-1,len=dir>0?(31-cx):(cx-1);
    x.save();x.translate(cx,top);
    var g=x.createLinearGradient(0,0,dir*len,0);
    g.addColorStop(0,'rgba(255,255,255,1)');
    g.addColorStop(0.4,'rgba(255,255,255,'+(bv*0.8)+')');
    g.addColorStop(1,'rgba(255,255,255,0)');
    x.fillStyle=g;var sp=bv*7;
    x.beginPath();x.moveTo(0,0);x.lineTo(dir*len,-sp);x.lineTo(dir*len,sp);x.closePath();x.fill();
    x.fillStyle='rgba(255,255,255,1)';x.beginPath();x.arc(0,0,2,0,6.28);x.fill();
    x.restore();
  }
  x.restore();
}

function fr(){
  var now=Date.now(),t=(now-S)%CY,bt=(now%6000)/6000;
  bg();
  if(t<ME){M(0);}
  else if(t<ME+SLIDE){var p=(t-ME)/SLIDE;M(-32*p);LH(32*(1-p),bt);}
  else if(t<LE){LH(0,bt);}
  else if(t<BK){var p=(t-LE)/SLIDE;LH(-32*p,bt);M(32*(1-p));}
  else{M(0);}
  lk.href=c.toDataURL();
}
setInterval(fr,50);fr();
})();


// iOS Safari ignores user-scalable=no for pinch gestures - block them explicitly so the page never zooms.
['gesturestart', 'gesturechange', 'gestureend'].forEach(function (name) {
    document.addEventListener(name, function (e) { e.preventDefault(); });
});
