// app/static/js/all-mistakes.js
// Попъп "All Mistakes не е активен" (акаунт без тази функция, напр. Free): отваря се сам; X / Escape / извън него връщат към Home, "View plans" води към плановете.
(function () {
  var box = document.getElementById('amNotActiveModal');
  if (!box) return;
  function home() { window.location.href = box.dataset.home; }
  box.style.display = 'block';
  document.getElementById('amNotActiveX').addEventListener('click', home);
  document.getElementById('amNotActivePlans').addEventListener('click', function () { window.location.href = box.dataset.plans; });
  box.addEventListener('click', function (e) { if (e.target === box) home(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') home(); });
})();

// Попъп "All Mistakes е заключен": колко решени Test/Mix/Simulator са нужни и колко има клиентът.
(function () {
  var modal = document.getElementById('amLockedModal');
  if (!modal) return;

  function close() { modal.style.display = 'none'; }

  document.querySelectorAll('.js-am-locked').forEach(function (btn) {
    btn.addEventListener('click', function () {
      var needed = btn.dataset.needed, solved = btn.dataset.solved;
      document.getElementById('amNeeded').textContent = needed;
      document.getElementById('amNeededOf').textContent = needed;
      document.getElementById('amSolved').textContent = solved;
      modal.style.display = 'block';
    });
  });
  document.getElementById('amLockedClose').addEventListener('click', close);
  document.getElementById('amLockedX').addEventListener('click', close);
  modal.addEventListener('click', function (e) { if (e.target === modal) close(); });
  document.addEventListener('keydown', function (e) { if (e.key === 'Escape') close(); });
})();

// The order in which Load asks the mistakes: by number or shuffled. One choice for all cards, remembered in this browser.
(function () {
  var KEY = 'all_mistakes_order';
  var choices = document.querySelectorAll('[data-am-order]');
  if (!choices.length) return;

  function show(order) {
    choices.forEach(function (b) { b.setAttribute('aria-checked', String(b.dataset.amOrder === order)); });
    document.querySelectorAll('.js-am-load').forEach(function (a) { a.href = a.pathname + (order ? '?order=' + order : ''); });
  }

  choices.forEach(function (b) {
    b.addEventListener('click', function () {
      show(b.dataset.amOrder);
      try { localStorage.setItem(KEY, b.dataset.amOrder); } catch (e) { /* only until the page is closed */ }
    });
  });
  try { if (localStorage.getItem(KEY) === 'mix') show('mix'); } catch (e) { /* no storage: in order */ }
})();
