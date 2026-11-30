// app/static/js/admin_result_detail.js
// Admin Result Detail — извлечена от app/templates/admin/result_detail.html (Правило 1+2).
// Очаква window.RESULT_DATA = {id}

document.getElementById('rd-delete-btn').addEventListener('click', () => deleteResult(window.RESULT_DATA.id, '/admin'));
document.getElementById('reviewPrefsBtn').addEventListener('click', toggleReviewPrefsPanel);
document.getElementById('reviewSizeSlider').addEventListener('input', function() { setReviewFontSize(this.value); });
document.querySelectorAll('.review-theme-btn').forEach(btn => {
    btn.addEventListener('click', () => setReviewTheme(btn.dataset.reviewTheme));
});
document.querySelectorAll('[data-lightbox-trigger]').forEach(img => {
    img.addEventListener('click', function() { toggleLightbox(this.src, this); });
});

function toggleReviewPrefsPanel() {
    document.getElementById('reviewPrefsPanel').classList.toggle('hidden');
}
document.addEventListener('click', function(e) {
    const panel = document.getElementById('reviewPrefsPanel');
    const btn = document.getElementById('reviewPrefsBtn');
    if (panel && !panel.classList.contains('hidden') && !panel.contains(e.target) && e.target !== btn && !btn.contains(e.target)) {
        panel.classList.add('hidden');
    }
});

function setReviewFontSize(val) {
    document.getElementById('reviewSizeVal').textContent = val;
    const px = 11 + (parseInt(val) * 0.6);
    document.getElementById('resultReviewRoot').style.setProperty('--review-q-size', px + 'px');
    document.getElementById('resultReviewRoot').style.setProperty('--review-a-size', (px - 1) + 'px');
}

function setReviewTheme(theme) {
    const root = document.getElementById('resultReviewRoot');
    root.classList.remove('theme-dark', 'theme-light', 'theme-sepia');
    root.classList.add('theme-' + theme);
    document.querySelectorAll('.review-theme-btn').forEach(b => {
        b.classList.toggle('review-theme-btn-active', b.dataset.reviewTheme === theme);
    });
}
setReviewTheme('dark');

// Image viewer (toggleLightbox/closeImgModal/drag): js/image-lightbox.js
