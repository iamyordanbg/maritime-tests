// app/static/js/history.js
// User History страница — извлечена от app/templates/user/history.html (Правило 1).

document.querySelectorAll('.history-id-copy').forEach(el => {
    el.addEventListener('click', function() {
        const text = this.dataset.copy;
        navigator.clipboard.writeText(text).then(() => {
            const original = this.textContent;
            this.textContent = t('✓ Copied');
            this.classList.add('history-id-copied');
            setTimeout(() => {
                this.textContent = original;
                this.classList.remove('history-id-copied');
            }, 1200);
        }).catch(() => {});
    });
});

// Free plan: the review of a solved test is for paid plans - the shared popup (templates/user/history.html #reviewLockedModal) opens instead.
// /result/<id> sends a Free user here with ?review_locked=1 (the address is cleaned so the popup does not come back on reload).
function openReviewLocked() {
    const m = document.getElementById('reviewLockedModal');
    if (!m) return;
    m.style.display = 'block';
    document.getElementById('reviewLockedPlans').focus();
}

function closeReviewLocked() {
    const m = document.getElementById('reviewLockedModal');
    if (m) m.style.display = 'none';
}

document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape') closeReviewLocked();
});

if (new URLSearchParams(window.location.search).get('review_locked') === '1') {
    history.replaceState(null, '', window.location.pathname);
    openReviewLocked();
}
