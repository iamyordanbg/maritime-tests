// The greeting in the header of the signed-in pages (templates/layouts/_page_header.html): shown for a few seconds.
(function() {
    const bar = document.getElementById('headerGreeting');
    const el = document.getElementById('headerGreetingText');
    if (!el || !bar) return;
    const name = bar.dataset.name || t('Sailor');
    const withName = (text) => t(text).replace('%s', name);
    const msgs = [
        withName('Welcome, %s! ⚓ The compass is set — ready for your next test?'),
        withName('Hello, %s! ☕ The coffee can wait — one test first.'),
        withName('Welcome, %s! 🌊 The sea is calm — a perfect day to study.'),
        withName('Hey, %s! 📜 A message from the captain: study every day.'),
        t('⚓ Every question is a step toward your certificate.'),
        t('🚢 Knowledge is an anchor — hold fast.'),
        t('🌊 The sea does not forgive ignorance.'),
        t('🧭 A good sailor studies while on land.'),
    ];

    el.textContent = msgs[Math.floor(Math.random() * msgs.length)];
    // desktop greeting (the phone has no slogan)
    setTimeout(() => { bar.style.opacity = '1'; }, 300);
    setTimeout(() => { bar.style.opacity = '0'; }, 6300);
})();
