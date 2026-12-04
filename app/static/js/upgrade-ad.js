// app/static/js/upgrade-ad.js
// The card shown to a FREE-plan user on every 10th question (simulator: in the place of the question; test / mix / mistakes: between the questions).
// An active ad of Admin -> Ads comes first (/api/random-ad); otherwise one of the upgrade models below is shown. All numbers come from
// services/plans.py (window.*_DATA.upgradePlans); the headlines and the weights are written here. Style: static/css/upgrade-ad.css.
// Every button opens the plans page in a NEW tab, so the test the user is solving is never lost (CLAUDE.md rule 13).
//
// Weights (how often a group is shown): Plus three times as often as Basic or the overview of all plans; Gold only inside the overview
// (it is bought by a class or crew, not by one person).
const UPGRADE_WEIGHTS = { overview: 1, basic: 1, plus: 3 };
const UPGRADE_ICONS = { basic: '↑', plus: '★', overview: '★' };

function upgEl(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined) node.textContent = text;
    return node;
}

function perDay(plan) { return (plan.price / plan.days).toFixed(2); }
function planByKey(plans, key) { return plans.find(p => p.key === key); }

// The shared frame: white popup panel, round icon, title, text.
function upgradeShell(kind, title, sub, badge) {
    const card = upgEl('div', `upg-card upg-${kind}`);
    if (badge) card.appendChild(upgEl('span', 'upg-badge', badge));
    card.appendChild(upgEl('div', 'dn-icon', UPGRADE_ICONS[kind]));
    card.appendChild(upgEl('h2', 'auth-title', title));
    if (sub) card.appendChild(upgEl('div', 'auth-subtitle', sub));
    return card;
}

function upgradePrice(card, plan) {
    const price = upgEl('div', 'upg-price', `${plan.price} ${plan.currency}`);
    price.appendChild(upgEl('span', 'upg-price-note', ` / ${plan.days} days · ${plan.tests} tests`));
    card.appendChild(price);
}

function upgradeList(card, items) {
    const list = upgEl('ul', 'upg-features');
    items.forEach(f => list.appendChild(upgEl('li', '', f)));
    card.appendChild(list);
}

// The button opens the plans page in a new tab (never leaves the test).
function upgradeCta(card, label, url) {
    const cta = upgEl('a', 'auth-submit-btn upg-cta', label);
    cta.href = url; cta.target = '_blank'; cta.rel = 'noopener';
    card.appendChild(cta);
}

// ---- Overview: the three plans side by side (the common look) ----
function overviewModel(plans, url) {
    const card = upgradeShell('overview', 'Pick the plan that fits you', 'Full access to every test, until you pass.');
    const grid = upgEl('div', 'upg-grid');
    plans.forEach(plan => {
        const col = upgEl('div', `upg-col upg-col-${plan.key}`);
        if (plan.key === 'plus') col.appendChild(upgEl('span', 'upg-col-badge', 'Most popular'));
        col.appendChild(upgEl('div', 'upg-col-name', plan.name));
        col.appendChild(upgEl('div', 'upg-col-price', `${plan.price} ${plan.currency}`));
        col.appendChild(upgEl('div', 'upg-col-note', plan.codes ? `${plan.codes} codes for a class or crew` : `${plan.days} days · ${plan.tests} tests`));
        grid.appendChild(col);
    });
    card.appendChild(grid);
    upgradeCta(card, 'Compare plans →', url);
    return card;
}

// ---- Basic only ----
function basicStartModel(plans, url) {
    const plan = planByKey(plans, 'basic');
    const card = upgradeShell('basic', 'Start with Basic', plan.description);
    upgradePrice(card, plan);
    upgradeList(card, plan.features);
    upgradeCta(card, `Get ${plan.name} →`, url);
    return card;
}

function basicDayModel(plans, url) {
    const plan = planByKey(plans, 'basic');
    const card = upgradeShell('basic', `Exam prep for ${perDay(plan)} ${plan.currency} a day`, plan.features.slice(0, 3).join(' · '));
    upgradePrice(card, plan);
    upgradeCta(card, `Get ${plan.name} →`, url);
    return card;
}

// ---- Plus only (three models, so Plus is shown three times as often) ----
function plusPopularModel(plans, url) {
    const plan = planByKey(plans, 'plus');
    const card = upgradeShell('plus', 'Most students choose Plus', plan.description, 'Most popular');
    upgradePrice(card, plan);
    upgradeList(card, plan.features);
    upgradeCta(card, `Get ${plan.name} →`, url);
    return card;
}

function plusDayModel(plans, url) {
    const plan = planByKey(plans, 'plus');
    const card = upgradeShell('plus', `${plan.days} days of full access for ${perDay(plan)} ${plan.currency} a day`,
        plan.features.slice(0, 2).join(' · '), 'Most popular');
    upgradePrice(card, plan);
    upgradeList(card, plan.features.slice(2));
    upgradeCta(card, `Get ${plan.name} →`, url);
    return card;
}

function plusVsBasicModel(plans, url) {
    const basic = planByKey(plans, 'basic'), plus = planByKey(plans, 'plus');
    const card = upgradeShell('plus', 'Plus gives you more of everything', null, 'Most popular');
    const table = upgEl('div', 'upg-table');
    [['', basic.name, plus.name],
     ['Access', `${basic.days} days`, `${plus.days} days`],
     ['Tests', `${basic.tests}`, `${plus.tests}`],
     ['Per day', `${perDay(basic)} ${basic.currency}`, `${perDay(plus)} ${plus.currency}`]
    ].forEach((row, i) => row.forEach((cell, c) => table.appendChild(upgEl('div', `upg-cell${i === 0 ? ' upg-head' : ''}${c === 2 ? ' upg-win' : ''}`, cell))));
    card.appendChild(table);
    upgradeCta(card, `Get ${plus.name} →`, url);
    return card;
}

const UPGRADE_MODELS = {
    overview: [overviewModel],
    basic: [basicStartModel, basicDayModel],
    plus: [plusPopularModel, plusDayModel, plusVsBasicModel],
};

function pickUpgradeModel() {
    const groups = Object.keys(UPGRADE_MODELS);
    let r = Math.random() * groups.reduce((sum, g) => sum + UPGRADE_WEIGHTS[g], 0);
    const group = groups.find(g => (r -= UPGRADE_WEIGHTS[g]) < 0) || groups[0];
    const models = UPGRADE_MODELS[group];
    return models[Math.floor(Math.random() * models.length)];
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
    const card = ad ? externalAdCard(ad) : (planByKey(plans, 'basic') && planByKey(plans, 'plus') ? pickUpgradeModel()(plans, upgradeUrl) : null);
    body.replaceChildren(...(card ? [card] : []));
}
