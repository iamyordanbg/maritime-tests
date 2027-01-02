// app/static/js/close-test.js - the close button of a test on Home and All Mistakes (user/_close_test.html).
// The test only leaves the list: the page is drawn again, because an older test may take the free place.
async function closeTest(btn) {
    btn.disabled = true;
    await fetch('/library/close', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ test_id: Number(btn.dataset.testId) }) }).catch(() => null);
    window.location.reload();
}
