// Click on a subscription code / result number copies it (Home and All Mistakes).
function copyResultRef(event, text) {
    event.preventDefault();
    event.stopPropagation();
    navigator.clipboard.writeText(text).then(() => {
        const el = event.target;
        const original = el.textContent;
        const originalColor = el.style.color;
        el.textContent = t('✓ Copied');
        el.style.color = '#34d399';
        setTimeout(() => { el.textContent = original; el.style.color = originalColor; }, 1200);
    }).catch(() => {});
}
