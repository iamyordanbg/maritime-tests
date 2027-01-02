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
document.addEventListener('keydown', function(e) {
  if (e.key === 'Escape') closePlansModal();
});
