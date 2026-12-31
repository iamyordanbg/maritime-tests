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

// A translated text with {name} placeholders filled in: upgFmt(t('Get {plan} →'), {plan: 'Plus'}).
function upgFmt(text, vars) { return Object.keys(vars).reduce((s, k) => s.split('{' + k + '}').join(vars[k]), text); }

function perMonth(plan) { return (plan.price / plan.months).toFixed(2); }
function money(plan) { return `${plan.price.toFixed(2)} ${plan.currency}`; }
function planTerm(plan) { return plan.months === 1 ? t('1 month') : upgFmt(t('{n} months'), { n: plan.months }); }
function planSolves(plan) { return plan.tests ? upgFmt(t('{n} solves per test'), { n: plan.tests }) : t('no limit on solving'); }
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
    const price = upgEl('div', 'upg-price', money(plan));
    price.appendChild(upgEl('span', 'upg-price-note', ` / ${planTerm(plan)} · ${planSolves(plan)}`));
    card.appendChild(price);
}

function upgradeList(card, items) {
    const list = upgEl('ul', 'upg-features');
    items.forEach(f => list.appendChild(upgEl('li', '', t(f))));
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
    const card = upgradeShell('overview', t('Pick the plan that fits you'), t('All tests of your department, until you pass.'));
    const grid = upgEl('div', 'upg-grid');
    plans.forEach(plan => {
        const col = upgEl('div', `upg-col upg-col-${plan.key}`);
        if (plan.key === 'plus') col.appendChild(upgEl('span', 'upg-col-badge', t('Most popular')));
        col.appendChild(upgEl('div', 'upg-col-name', plan.name));
        col.appendChild(upgEl('div', 'upg-col-price', money(plan)));
        col.appendChild(upgEl('div', 'upg-col-note', plan.codes ? upgFmt(t('{n} accounts for a class or crew'), { n: plan.codes }) : `${planTerm(plan)} · ${planSolves(plan)}`));
        grid.appendChild(col);
    });
    card.appendChild(grid);
    upgradeCta(card, t('Compare plans →'), url);
    return card;
}

// ---- Basic only ----
function basicStartModel(plans, url) {
    const plan = planByKey(plans, 'basic');
    const card = upgradeShell('basic', t('Start with Basic'), t(plan.description));
    upgradePrice(card, plan);
    upgradeList(card, plan.features);
    upgradeCta(card, upgFmt(t('Get {plan} →'), { plan: plan.name }), url);
    return card;
}

function basicDayModel(plans, url) {
    const plan = planByKey(plans, 'basic');
    const card = upgradeShell('basic', upgFmt(t('Exam prep for {price} {cur} a month'), { price: perMonth(plan), cur: plan.currency }), plan.features.slice(0, 3).map(f => t(f)).join(' · '));
    upgradePrice(card, plan);
    upgradeCta(card, upgFmt(t('Get {plan} →'), { plan: plan.name }), url);
    return card;
}

// ---- Plus only (three models, so Plus is shown three times as often) ----
function plusPopularModel(plans, url) {
    const plan = planByKey(plans, 'plus');
    const card = upgradeShell('plus', t('Most students choose Plus'), t(plan.description), t('Most popular'));
    upgradePrice(card, plan);
    upgradeList(card, plan.features);
    upgradeCta(card, upgFmt(t('Get {plan} →'), { plan: plan.name }), url);
    return card;
}

function plusDayModel(plans, url) {
    const plan = planByKey(plans, 'plus');
    const card = upgradeShell('plus', upgFmt(t('{term} for {price} {cur} a month'), { term: planTerm(plan), price: perMonth(plan), cur: plan.currency }),
        plan.features.slice(0, 2).map(f => t(f)).join(' · '), t('Most popular'));
    upgradePrice(card, plan);
    upgradeList(card, plan.features.slice(2));
    upgradeCta(card, upgFmt(t('Get {plan} →'), { plan: plan.name }), url);
    return card;
}

function plusVsBasicModel(plans, url) {
    const basic = planByKey(plans, 'basic'), plus = planByKey(plans, 'plus');
    const card = upgradeShell('plus', t('Plus gives you more of everything'), null, t('Most popular'));
    const table = upgEl('div', 'upg-table');
    [['', basic.name, plus.name],
     [t('Access'), planTerm(basic), planTerm(plus)],
     [t('Solving'), planSolves(basic), planSolves(plus)],
     [t('Per month'), `${perMonth(basic)} ${basic.currency}`, `${perMonth(plus)} ${plus.currency}`]
    ].forEach((row, i) => row.forEach((cell, c) => table.appendChild(upgEl('div', `upg-cell${i === 0 ? ' upg-head' : ''}${c === 2 ? ' upg-win' : ''}`, cell))));
    card.appendChild(table);
    upgradeCta(card, upgFmt(t('Get {plan} →'), { plan: plus.name }), url);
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
    const link = upgEl('a', 'auth-submit-btn upg-cta', t('Learn more →'));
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
