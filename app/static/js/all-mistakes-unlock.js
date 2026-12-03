// app/static/js/all-mistakes-unlock.js
// Offer popup of the All Mistakes unlock page (templates/user/all_mistakes_unlock.html): a click outside the panel closes it.
function closeAmUnlock() {
  window.location.href = document.getElementById('amUnlockModal').dataset.href;
}
document.addEventListener('keydown', function (e) {
  if (e.key === 'Escape' && document.getElementById('amUnlockModal')) { closeAmUnlock(); }
});
