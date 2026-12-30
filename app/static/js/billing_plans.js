// app/static/js/billing_plans.js - the window with the plans (templates/billing/plans.html).

function openPlansModal() {
  document.getElementById('plansModal').style.display = 'flex';
  document.body.style.overflow = 'hidden';
}
function closePlansModal() {
  if (window.BILLING_PLANS_STANDALONE) {
    // ФИКС: преди тук беше хардкоднат redirect към '/dashboard', независимо
    // откъде е дошъл потребителят (напр. от /library, кликвайки заключен
    // Premium тест) - затварянето винаги го връщаше на dashboard-а, вместо
    // обратно към страницата, от която е дошъл. history.back() връща
    // коректно там, откъдето реално е навигирал; fallback към /dashboard
    // само ако няма предишна страница в history (напр. директен линк).
    if (window.history.length > 1) {
      window.history.back();
    } else {
      window.location.href = '/dashboard';
    }
    return;
  }
  document.getElementById('plansModal').style.display = 'none';
  document.body.style.overflow = '';
}
// Not called while the new plans are only shown (newPlanNotice): the button "Choose" gets it back together with their logic.
function checkoutFromModal(plan) {
  if (window.BILLING_PLANS_DATA.isLoggedIn) {
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = '/billing/checkout/' + plan;
  form.target = '_blank';
  document.body.appendChild(form);
  form.submit();
  } else {
  sessionStorage.setItem('pendingPlan', plan);
  closePlansModal();
  if (typeof openRegisterModal === 'function') {
    var existing = document.getElementById('registerPlanField');
    if (!existing) {
      var inp = document.createElement('input');
      inp.type = 'hidden'; inp.name = 'pending_plan'; inp.id = 'registerPlanField';
      var f = document.getElementById('registerForm');
      if (f) f.appendChild(inp);
    }
    if (document.getElementById('registerPlanField')) document.getElementById('registerPlanField').value = plan;
    openRegisterModal();
  } else {
    window.location.href = '/billing/checkout/' + plan;
  }
  }
}
document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') closePlansModal();
});
