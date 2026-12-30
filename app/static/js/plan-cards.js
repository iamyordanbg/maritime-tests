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
function newPlanNotice(btn) { btn.nextElementSibling.hidden = false; }
