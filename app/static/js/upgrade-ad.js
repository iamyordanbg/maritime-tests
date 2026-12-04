// app/static/js/upgrade-ad.js
// The card shown to a free-plan user on every 10th question (simulator: in the place of the question; test / mix / mistakes: between the questions).
// An active ad of Admin -> Ads comes first (/api/random-ad); otherwise a random paid plan is offered. All numbers come from services/plans.py
// (window.*_DATA.upgradePlans); only the headline per plan is written here. Style: static/css/upgrade-ad.css.
const UPGRADE_HEADLINES = {
    basic: 'Ready to pass your exam?',
    plus: 'Most students choose Plus',
    gold: 'Go Gold: the full package',
};

const UPGRADE_ICONS = { basic: '\u2191', plus: '\u2605', gold: '\u2666' };

function upgEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function upgradePlanCard(plan, upgradeUrl) {
    const card = upgEl('div', `upg-card upg-${plan.key}`);
    if (plan.key === 'plus') card.appendChild(upgEl('span', 'upg-badge', 'Most popular'));
    const icon = upgEl('div', 'dn-icon');
    icon.textContent = UPGRADE_ICONS[plan.key];
    card.appendChild(icon);
    card.appendChild(upgEl('h2', 'auth-title', UPGRADE_HEADLINES[plan.key]));
    card.appendChild(upgEl('div', 'auth-subtitle', plan.description));
    const price = upgEl('div', 'upg-price', `${plan.price} ${plan.currency}`);
    price.appendChild(upgEl('span', 'upg-price-note', ` / ${plan.days} days · ${plan.tests} tests`));
    card.appendChild(price);
    const list = upgEl('ul', 'upg-features');
    plan.features.forEach(f => list.appendChild(upgEl('li', '', f)));
    card.appendChild(list);
    const cta = upgEl('a', 'auth-submit-btn upg-cta', `Get ${plan.name} →`);
    cta.href = upgradeUrl;
    card.appendChild(cta);
    return card;
}

function externalAdCard(ad) {
    const card = upgEl('div', 'upg-card upg-external');
    if (ad.image_url) { const img = upgEl('img', 'upg-ad-image'); img.src = ad.image_url; card.appendChild(img); }
    card.appendChild(upgEl('h2', 'auth-title', ad.title));
    if (ad.body) card.appendChild(upgEl('div', 'auth-subtitle', ad.body));
    if (!ad.link_url) return card;
    const link = upgEl('a', 'auth-submit-btn upg-cta', 'Learn more →');
    link.href = ad.link_url; link.target = '_blank'; link.rel = 'noopener';
    link.addEventListener('click', () => fetch(`/api/ad-click/${ad.id}`, { method: 'POST' }));
    card.appendChild(link);
    return card;
}

// Fills `body` with the card. Resolves after it is in place.
async function fillUpgradeAd(body, plans, upgradeUrl) {
    let ad = null;
    try { ad = (await (await fetch('/api/random-ad')).json()).ad; } catch (e) { /* no external ad: offer a plan */ }
    const card = ad ? externalAdCard(ad) : (plans.length ? upgradePlanCard(plans[Math.floor(Math.random() * plans.length)], upgradeUrl) : null);
    body.replaceChildren(...(card ? [card] : []));
}
