// app/static/js/registration-gate.js
// While new sign-ups are paused (window.REG_PAUSED, from services/registration_gate.py) the register form never opens:
// openRegisterModal() / submitRegister() in base.js call openMaintenanceModal() instead.
function openMaintenanceModal() {
  var m = document.getElementById('maintenanceModal');
  if (!m) return;
  m.style.display = 'block';
  var ok = m.querySelector('.auth-submit-btn');
  if (ok) ok.focus();
}

function closeMaintenanceModal() {
  var m = document.getElementById('maintenanceModal');
  if (m) m.style.display = 'none';
}

document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape') closeMaintenanceModal();
});
