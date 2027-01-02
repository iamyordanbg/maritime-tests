// app/static/js/plan-cards.js - the plans as tickets (templates/billing/_plan_cards.html).

// Phones: a tap on a ticket opens it in its place and closes the other one; a tap on the head of the open one closes it.
function togglePlanCard(el) {
  var plan = el.closest('.pl-plan'), list = el.closest('.pl-list'), open = !plan.classList.contains('is-open');
  list.querySelectorAll('.pl-plan').forEach(function (p) {
    p.classList.toggle('is-open', open && p === plan);
    p.querySelector('.pl-ticket').setAttribute('aria-expanded', String(open && p === plan));
  });
  list.classList.toggle('has-open', open);
  if (open) plan.scrollIntoView({ block: 'nearest', behavior: 'smooth' });
}
// "Choose": Stripe in a new tab; a guest registers first and the plan is bought after that.
function checkoutFromModal(plan) {
  if (document.getElementById('plansList').dataset.signedIn) {
  const form = document.createElement('form');
  form.method = 'POST';
  form.action = '/billing/checkout/' + plan;
  form.target = '_blank';
  document.body.appendChild(form);
  form.submit();
  } else {
  sessionStorage.setItem('pendingPlan', plan);
  if (document.getElementById('plansModal')) document.getElementById('plansModal').style.display = 'none';
  document.body.style.overflow = '';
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
