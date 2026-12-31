// app/static/js/sidebar.js
// Support center, news center и sidebar логика (обединен за минимални HTTP заявки).

// ── Support Center ──
function openSupportCenter() {
    document.getElementById('supportModal').style.display = 'block';
    showTicketList();
    loadTickets();
}

function closeSupportModal() {
    document.getElementById('supportModal').style.display = 'none';
}

// one main button in the footer: "+ New ticket" on the list, "Send" on the form, none in an open ticket
function setSupportPage(page, title) {
    document.getElementById('ticketListView').style.display = page === 'list' ? 'flex' : 'none';
    document.getElementById('newTicketView').style.display = page === 'new' ? 'flex' : 'none';
    document.getElementById('ticketDetailView').style.display = page === 'ticket' ? 'flex' : 'none';
    document.getElementById('supportTitle').textContent = title;
    document.getElementById('supportBackBtn').style.display = page === 'list' ? 'none' : 'flex';
    document.getElementById('supportFooter').style.display = page === 'ticket' ? 'none' : 'block';
    document.getElementById('newTicketBtn').style.display = page === 'list' ? 'block' : 'none';
    document.getElementById('sendTicketBtn').style.display = page === 'new' ? 'block' : 'none';
}

function showTicketList() {
    setSupportPage('list', t('Support Center'));
}

function showNewTicket() {
    setSupportPage('new', t('New ticket'));
    document.getElementById('ticketSubject').value = '';
    document.getElementById('ticketBody').value = '';
    document.getElementById('ticketBodyCount').textContent = '0/500';
    document.getElementById('newTicketStatus').style.display = 'none';
}

async function loadTickets() {
    const el = document.getElementById('ticketListContent');
    el.innerHTML = '<p class="sup-empty">' + t('Loading...') + '</p>';
    const tickets = await (await fetch('/support/tickets')).json();
    if (!tickets.length) {
        el.innerHTML = '<p class="sup-empty">' + t('No tickets yet') + '</p>';
        return;
    }
    const statusLabels = {open: t('Opened'), in_progress: t('In progress'), closed: t('Closed')};
    el.innerHTML = tickets.map(item => `
        <button type="button" class="sup-ticket${item.unread > 0 ? ' sup-ticket--unread' : ''}" data-id="${item.id}" data-subject="${escapeHtml(item.subject)}" data-on-click='[["openTicket","$num:id","$data:subject"]]'>
            <span class="sup-ticket-line">
                <span class="sup-ticket-subject">${escapeHtml(item.subject)}</span>
                <span class="sup-ticket-status sup-ticket-status--${item.status}">${statusLabels[item.status]}</span>
            </span>
            <span class="sup-ticket-line">
                <span class="sup-ticket-last">${escapeHtml(item.last_message || '')}</span>
                ${item.unread > 0 ? '<span class="sup-ticket-new">' + item.unread + '</span>' : ''}
                <span class="sup-ticket-date">${item.updated_at}</span>
            </span>
        </button>
    `).join('');
}

async function openTicket(id, subject) {
    currentTicketId = id;
    setSupportPage('ticket', subject);
    document.getElementById('ticketReplyBody').value = '';
    await loadTicketMessages();
    updateSupportBadge();
}

async function loadTicketMessages() {
    const el = document.getElementById('ticketMessages');
    el.innerHTML = '<p class="sup-empty">' + t('Loading...') + '</p>';
    const data = await (await fetch('/support/tickets/' + currentTicketId + '/messages')).json();
    el.innerHTML = data.messages.map(m => `
        <div class="sup-msg${m.sender === 'user' ? ' sup-msg--own' : ''}">
            <p class="sup-msg-body">${escapeHtml(m.body)}</p>
            <p class="sup-msg-time">${m.created_at}</p>
        </div>
    `).join('');
    el.scrollTop = el.scrollHeight;
}

async function submitNewTicket() {
    const subject = document.getElementById('ticketSubject').value.trim();
    const body = document.getElementById('ticketBody').value.trim();
    const status = document.getElementById('newTicketStatus');
    if (!subject || !body) {
        status.textContent = t('Please fill in all fields.');
        status.style.color = '#dc2626';
        status.style.display = 'block';
        return;
    }
    const fd = new FormData();
    fd.append('subject', subject);
    fd.append('body', body);
    const d = await (await fetch('/support/tickets', {method:'POST', body:fd})).json();
    if (d.success) {
        showTicketList();
        loadTickets();
    } else {
        status.textContent = d.message || t('Error.');
        status.style.color = '#dc2626';
        status.style.display = 'block';
    }
}

async function sendTicketReply() {
    const body = document.getElementById('ticketReplyBody').value.trim();
    if (!body) return;
    const fd = new FormData();
    fd.append('body', body);
    const d = await (await fetch('/support/tickets/' + currentTicketId + '/reply', {method:'POST', body:fd})).json();
    if (d.success) {
        document.getElementById('ticketReplyBody').value = '';
        await loadTicketMessages();
    }
}

async function updateSupportBadge() {
    try {
        const d = await (await fetch('/support/unread')).json();
        const badge = document.getElementById('inboxBadge');
        const icon  = document.getElementById('inboxIcon');
        const btn   = document.getElementById('inboxBtn');
        // Phone UI: unread dot on the "Support Center" item; avatar/Account dots also include notifications
        document.querySelectorAll('[data-unread-dot]').forEach(el => el.classList.toggle('has-unread', d.count > 0));
        window._supportUnread = d.count;
        if (window.refreshAnyUnreadDots) refreshAnyUnreadDots();
        if (!badge) return;
        if (d.count > 0) {
            badge.textContent = d.count; badge.style.display = 'flex';
            if (icon) icon.style.color = '#F59E0B';
            if (btn) btn.style.borderColor = 'rgba(245,158,11,0.4)';
        } else {
            badge.style.display = 'none';
            if (icon) icon.style.color = 'rgba(148,163,184,1)';
            if (btn) btn.style.borderColor = '';
        }
    } catch(e) {}
}

// Проверяваме на всеки 60 секунди
updateSupportBadge();
setInterval(updateSupportBadge, 60000);


// ══ NEWS CENTER ══
let currentNewsPostId = null;

// News Center → news_center.js (споделен модул, зареден отделно)

// ── Sidebar ──
// Sidebar / Settings modal логика - извлечена от app/templates/layouts/user_sidebar.html
let sActiveTab = 'general';
const S_TABS = ['general','account','privacy','billing','usage'];

function openSettingsModal() {
    document.getElementById('settingsModal').style.display = 'block';
    showSTab('general');
    showSettingsList();                 // computers: the list of pages first (account-window.js)
    _billingLoaded = false;
    _usageLoaded = false;

    // Current password - динамично (блокира autofill)
    const container = document.getElementById('sm-curPass-container');
    if (container) {
        container.innerHTML = '';
        const inp = document.createElement('input');
        inp.type = 'text'; // НЕ password - браузърът не предлага autofill
        inp.id = 'sm-curPass';
        inp.placeholder = '••••••••';
        inp.autocomplete = 'off';
        inp.setAttribute('data-visible', 'false');
        inp.className = 'sm-pass-input';   // look and masking: css/settings-modal.css
        inp.addEventListener('blur', function() { checkCurPass(this); });
        container.appendChild(inp);
    }

    // Изчистваме new и confirm
    ['sm-newPass','sm-confPass'].forEach(id => {
        const el = document.getElementById(id);
        if (el) { el.value = ''; el.style.webkitTextSecurity = 'disc'; el.setAttribute('data-visible','false'); }
    });

    // Скриваме съобщенията
    ['sm-curMsg','sm-matchMsg'].forEach(id => {
        const el = document.getElementById(id);
        if (el) el.style.visibility = 'hidden';
    });

    checkPassStrength('');
}


let currentTicketId = null;

// Support center → support_center.js
// News center → news.js

function setSignalType(type) {
    currentSignalType = type;
    const styles = {
        bug: {bg:'#fef2f2',color:'#dc2626',border:'#fca5a5'},
        suggestion: {bg:'#eff6ff',color:'#2563eb',border:'#93c5fd'},
        question: {bg:'#f9fafb',color:'#374151',border:'#e5e7eb'}
    };
    ['bug','suggestion','question'].forEach(t => {
        const btn = document.getElementById('stype-' + t);
        if (!btn) return;
        const s = styles[t];
        btn.style.background = s.bg;
        btn.style.color = s.color;
        btn.style.borderColor = s.border;
        btn.style.boxShadow = (t === type) ? '0 0 0 2px ' + s.border : 'none';
        btn.style.transform = (t === type) ? 'scale(1.05)' : 'scale(1)';
    });
}

async function sendContact() {
    const msg = document.getElementById('contactMessage');
    const msgEl = document.getElementById('contactMsg');
    if (!msg || !msg.value.trim()) {
        msgEl.textContent = t('Please write a message.');
        msgEl.style.color = '#dc2626';
        msgEl.style.display = 'block';
        return;
    }
    // Защита - само текст, без HTML/скриптове
    const safeMsg = msg.value.replace(/\x3c[^\x3e]*\x3e/g, '').trim();
    const fd = new FormData();
    fd.append('message', safeMsg);
    fd.append('type', currentSignalType);
    try {
        const d = await (await fetch('/signal', {method:'POST', body:fd})).json();
        if (d.success) {
            msgEl.textContent = t('✓ Message sent!');
            msgEl.style.color = '#059669';
            msg.value = '';
            document.getElementById('contactCount').textContent = '0/500';
        } else {
            msgEl.textContent = t('Something went wrong. Please try again.');
            msgEl.style.color = '#dc2626';
        }
    } catch(e) {
        msgEl.textContent = t('Something went wrong. Please try again.');
        msgEl.style.color = '#dc2626';
    }
    msgEl.style.display = 'block';
    setTimeout(() => msgEl.style.display = 'none', 4000);
}

function closeSettingsModal() {
    document.getElementById('settingsModal').style.display = 'none';
    if (_usageRefreshTimer) { clearInterval(_usageRefreshTimer); _usageRefreshTimer = null; }
}

document.addEventListener('keydown', e => { if(e.key==='Escape') closeSettingsModal(); });

function showSTab(tab) {
    S_TABS.forEach(t => {
        const c = document.getElementById('stab-content-'+t);
        const b = document.getElementById('stab-'+t);
        if (!c||!b) return;
        if (t===tab) {
            c.classList.remove('hidden');
            b.classList.add('active');
        } else {
            c.classList.add('hidden');
            b.classList.remove('active');
        }
    });
    settingsPageShown(tab);
    if (tab === 'billing') loadBillingCodes();
    if (tab === 'usage') loadUsageCards();
}

let _usageLoaded = false;
let _usageRefreshTimer = null;

async function loadUsageCards() {
    const el = document.getElementById('sm-usage-cards');
    if (!el) return;
    if (_usageLoaded) return;
    _usageLoaded = true;
    await _fetchAndRenderUsage();
    _startUsageUtcClock();

    // Опресняваме на всеки 6 часа, докато модалът е отворен — достатъчно
    // гранулярно да се вижда движение дори при 1-дневен тестов план.
    if (_usageRefreshTimer) clearInterval(_usageRefreshTimer);
    _usageRefreshTimer = setInterval(_fetchAndRenderUsage, 60 * 60 * 1000);
}

let _usageClockTimer = null;
function _startUsageUtcClock() {
    const el = document.getElementById('smUsageUtcClock');
    if (!el) return;
    if (_usageClockTimer) clearInterval(_usageClockTimer);
    const months = [t('Jan'),t('Feb'),t('Mar'),t('Apr'),t('May'),t('Jun'),t('Jul'),t('Aug'),t('Sep'),t('Oct'),t('Nov'),t('Dec')];
    const tick = () => {
        const now = new Date();
        const pad = n => String(n).padStart(2, '0');
        const dateStr = `${pad(now.getUTCDate())} ${months[now.getUTCMonth()]} ${now.getUTCFullYear()}`;
        el.textContent = `${dateStr} · UTC ${pad(now.getUTCHours())}:${pad(now.getUTCMinutes())}:${pad(now.getUTCSeconds())}`;
    };
    tick();
    _usageClockTimer = setInterval(tick, 1000);
}

async function _fetchAndRenderUsage() {
    const el = document.getElementById('sm-usage-cards');
    if (!el) return;
    el.innerHTML = '<p style="font-size:16px;color:#9ca3af">' + t('Loading…') + '</p>';
    try {
        const r = await fetch('/api/my-usage');
        const data = await r.json();
        const cards = data.cards || [];

        if (cards.length === 0) {
            el.innerHTML = `<div style="text-align:center;padding:24px 0">
                <p style="font-size:16px;color:#6b7280;margin-bottom:12px">${t('You are on the Free plan.')}</p>
                <a href="#" class="not-in-program" data-on-click='[["closePlansModal"],["openPlansModal"],["!prevent"]]'
                   style="background:#111827;color:#fff;border-radius:8px;padding:8px 20px;font-size:16px;font-weight:600;text-decoration:none">
                    ${t('Upgrade')}
                </a>
            </div>`;
            return;
        }

        let html = '';
        cards.forEach((c, i) => {
            const pctColor = c.pct_remaining > 50 ? '#10b981' : (c.pct_remaining > 20 ? '#f59e0b' : '#ef4444');
            const testLine = c.department ? `<div style="font-size:16px;color:#374151;margin-top:2px"><i class="fa-solid fa-door-open" style="font-size:14px;color:#9ca3af;margin-right:4px"></i>${t(c.department === 'engine' ? 'Engine' : 'Deck')}</div>` : c.test_names.length
                ? `<div style="font-size:16px;color:#374151;margin-top:2px"><i class="fa-solid fa-file-lines" style="font-size:11px;color:#9ca3af;margin-right:4px"></i>${c.test_names.join(', ')}</div>`
                : '';
            html += `<div style="${i > 0 ? 'margin-top:20px;padding-top:20px;border-top:1px solid #f3f4f6' : ''}">`;
            html += `<div style="margin-bottom:8px">
                        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:2px">
                            <span style="font-size:16px;font-weight:600;color:#111827">${t('{plan} Plan').replace('{plan}', c.plan)}
                                <span style="font-size:16px;font-weight:600;color:#9ca3af;margin-left:6px">${c.subscription_code || ''}</span>
                            </span>
                            <span style="font-size:16px;color:#6b7280">${t('{n}% remaining').replace('{n}', c.pct_remaining)}</span>
                        </div>
                        ${testLine}
                     </div>`;
            html += `<div style="height:8px;background:#f3f4f6;border-radius:99px;overflow:hidden;margin-bottom:12px">
                        <div style="height:100%;width:${c.pct_remaining}%;background:${pctColor};border-radius:99px"></div>
                     </div>`;
            html += `<div style="display:flex;flex-direction:column;gap:8px">
                        <div style="display:flex;justify-content:space-between;align-items:center">
                            <span style="font-size:16px;color:#6b7280">${t('Plan activated')}</span>
                            <span style="font-size:16px;font-weight:500;color:#111827">${smDate(c.activated_at)}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;align-items:center">
                            <span style="font-size:16px;color:#6b7280">${t('Plan expires')}</span>
                            <span style="font-size:16px;font-weight:500;color:#111827">${smDate(c.expires_at)}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;align-items:center">
                            <span style="font-size:16px;color:#6b7280">${t('Days remaining')}</span>
                            <span style="font-size:16px;font-weight:700;color:${pctColor}">${c.days_remaining} ${t(c.days_remaining === 1 ? 'day' : 'days')}</span>
                        </div>
                        <div style="display:flex;justify-content:space-between;align-items:center">
                            <span style="font-size:16px;color:#6b7280">${t(c.per_test ? 'Solving' : 'Tests remaining')}</span>
                            <span style="font-size:16px;font-weight:700;color:${pctColor}">${!c.per_test ? `${c.tests_remaining}/${c.quota}` : c.quota ? `${c.quota} ${t('per test')}` : t('No limit')}</span>
                        </div>
                     </div>`;
            html += `</div>`;
        });
        el.innerHTML = html;
    } catch (e) {
        el.innerHTML = '<p style="font-size:16px;color:#ef4444">' + t('Could not load usage data.') + '</p>';
    }
}

// "26 Dec 2026, …" from the server with the month in the interface language
function smDate(text) {
    return String(text).replace(/\b(Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\b/g, m => t(m));
}

// Статус на плана: true -> ACTIVE (зелено), false -> EXPIRED (сиво), null/undefined -> нищо.
function smStatusBadge(isActive) {
    if (isActive === true) return '<span class="sm-status sm-status--active">' + t('Active') + '</span>';
    if (isActive === false) return '<span class="sm-status sm-status--expired">' + t('Expired') + '</span>';
    return '';
}
function smBillCardClass(isActive, extra) {
    return 'sm-bill-card' + (extra ? ' ' + extra : '') +
        (isActive === true ? ' sm-bill-card--active' : isActive === false ? ' sm-bill-card--expired' : '');
}
function smPeriodLabel(isActive) { return isActive === false ? t('Period') : t('Active'); }

let _billingLoaded = false;
async function loadBillingCodes() {
    const el = document.getElementById('sm-billing-codes');
    if (!el) return;
    if (_billingLoaded) return;
    _billingLoaded = true;

    el.innerHTML = '<p style="font-size:16px;color:#9ca3af">' + t('Loading purchases…') + '</p>';
    try {
        const r = await fetch('/api/my-billing');
        const data = await r.json();
        const payments = data.payments || [];
        const activatedCodes = data.activated_codes || [];

        if (payments.length === 0 && activatedCodes.length === 0) {
            el.innerHTML = '';
            return;
        }

        let html = '';

        if (activatedCodes.length > 0) {
            html += '<div style="margin-bottom:18px">' +
                    '<p style="font-size:16px;font-weight:600;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:12px">' + t('Activated codes (paid by someone else)') + '</p>';
            activatedCodes.forEach(a => {
                const isCustom = a.plan === 'Custom';
                html += `<div class="${smBillCardClass(a.is_active, 'sm-bill-card--pad')}">`;
                html += `<div style="font-size:16px;font-weight:700;color:#111827;text-transform:capitalize">${isCustom ? '📋 ' : '🥇 '}${a.plan}${smStatusBadge(a.is_active)}</div>`;
                if (!isCustom) {
                    html += `<div style="font-size:16px;color:#9ca3af;margin-top:2px"><i class="fa-solid fa-envelope" style="font-size:11px;margin-right:4px"></i>${t('Sent from:')} ${a.paid_by_email}</div>`;
                } else {
                    html += `<div style="font-size:16px;color:#9ca3af;margin-top:2px"><i class="fa-solid fa-user-shield" style="font-size:11px;margin-right:4px"></i>${t('Issued by:')} ${a.paid_by_email}</div>`;
                    if (a.quota) html += `<div style="font-size:16px;color:#374151;margin-top:2px"><i class="fa-solid fa-list-check" style="font-size:11px;color:#9ca3af;margin-right:4px"></i>${t('Quota:')} ${a.quota} ${t('tests')}</div>`;
                    if (a.days_remaining !== null && a.days_remaining !== undefined) html += `<div style="font-size:16px;color:#374151;margin-top:2px"><i class="fa-solid fa-calendar-days" style="font-size:11px;color:#9ca3af;margin-right:4px"></i>${t('Days remaining:')} ${a.days_remaining}</div>`;
                    if (a.code) html += `<div style="font-size:16px;color:#9ca3af;margin-top:2px;font-family:monospace">${a.code}</div>`;
                }
                if (a.active_from && a.active_until) {
                    html += `<div style="font-size:16px;color:#6b7280;margin-top:3px"><i class="fa-solid fa-clock" style="font-size:11px;margin-right:4px"></i>${smPeriodLabel(a.is_active)}: ${smDate(a.active_from)} → ${smDate(a.active_until)}</div>`;
                }
                html += `</div>`;
            });
            html += '</div>';
        }

        if (payments.length === 0) {
            el.innerHTML = html;
            return;
        }

        html += '<div style="border-top:1px solid #f3f4f6;margin:18px 0;padding-top:18px">' +
                    '<p style="font-size:16px;font-weight:600;color:#6b7280;text-transform:uppercase;letter-spacing:0.05em;margin-bottom:12px">' + t('Purchase history') + '</p>';

        payments.forEach(p => {
            const goldBadge = p.plan === 'gold'
                ? `<span class="sm-pay-codes"> · ${p.codes.length} ${t('codes')}</span>` : '';
            html += `<div class="${smBillCardClass(p.is_active)}">`;
            html += `<div style="display:flex;align-items:center;justify-content:space-between;padding:12px 14px;background:#fafafa;${p.plan === 'gold' ? 'cursor:pointer' : ''}"` +
                    (p.plan === 'gold' ? ` onclick="toggleSmGold(${p.id})"` : '') + `>`;
            html += `<div><span class="sm-pay-plan">${p.plan === 'gold' ? '🥇 ' : ''}${p.plan}</span>${smStatusBadge(p.is_active)}${goldBadge}` +
                    `<div class="sm-pay-meta">${p.amount} € · ${smDate(p.paid_at)}${p.promo_email_sent ? ' · ' + t('✓ codes emailed') : ''}</div>` +
                    (p.department ? `<div class="sm-pay-test"><i class="fa-solid fa-door-open sm-pay-ico"></i>${t(p.department === 'engine' ? 'Engine' : 'Deck')}</div>` : '') +
                    (p.loaded_test ? `<div class="sm-pay-test"><i class="fa-solid fa-file-lines sm-pay-ico"></i>${p.loaded_test}</div>` : '') +
                    (p.active_from && p.active_until ? `<div class="sm-pay-period"><i class="fa-solid fa-clock sm-pay-ico"></i>${smPeriodLabel(p.is_active)}: ${smDate(p.active_from)} → ${smDate(p.active_until)}</div>` : '') +
                    (p.subscription_code ? `<div class="sm-pay-subcode">${p.subscription_code}</div>` : '') +
                    `</div>`;
            if (p.plan === 'gold') html += `<i class="fa-solid fa-chevron-down" id="sm-chev-${p.id}" style="color:#9ca3af;font-size:16px"></i>`;
            html += `</div>`;

            if (p.plan === 'gold') {
                html += `<div id="sm-goldbox-${p.id}" style="display:none;padding:10px 14px">`;
                p.codes.forEach((c, i) => {
                    let badge, label;
                    if (c.is_used && c.is_active === true) { badge = 'background:#dcfce7;color:#15803d'; label = t('● ACTIVE'); }
                    else if (c.is_used && c.is_active === false) { badge = 'background:#e5e7eb;color:#6b7280'; label = t('EXPIRED'); }
                    else if (c.is_used) { badge = 'background:#e5e7eb;color:#6b7280'; label = t('USED'); }
                    else if (c.is_expired) { badge = 'background:#e5e7eb;color:#6b7280'; label = t('EXPIRED'); }
                    else if (c.shared_to) { badge = 'background:#f0fdf4;color:#16a34a'; label = t('✓ SENT'); }
                    else { badge = 'background:#fffbeb;color:#d97706'; label = t('AVAILABLE'); }
                    const sub = c.is_used ? `${t('Activated by')} ${c.used_by}` : (c.shared_to ? `${t('Sent to')} ${c.shared_to}` : t('Not shared yet'));
                    const activePeriod = (c.is_used && c.active_from && c.active_until)
                        ? `<div class="sm-code-period"><i class="fa-solid fa-clock sm-pay-ico"></i>${smDate(c.active_from)} → ${smDate(c.active_until)}</div>`
                        : (!c.is_used && c.activate_by)
                        ? `<div class="sm-code-hint" title="${c.is_expired ? t('The activation period has ended, this code can no longer be used.') : t('Activate this code by this date, otherwise it expires unused.')}"><i class="fa-solid fa-hourglass-half sm-pay-ico"></i>${c.is_expired ? t('Expired on') : t('Activate by')} ${smDate(c.activate_by)}</div>`
                        : '';
                    html += `<div class="sm-code-row${i < p.codes.length-1 ? ' sm-code-row--sep' : ''}">`;
                    html += `<div><span class="sm-code-id">${c.code}</span>` +
                            `<div class="sm-code-sub">${sub}</div>${activePeriod}</div>`;
                    html += `<div class="sm-code-actions">`;
                    html += `<span class="sm-code-badge" style="${badge}">${label}</span>`;
                    if (!c.is_used && !c.is_expired) html += `<a href="/promo/share?code=${c.code}" class="sm-share-btn${c.shared_to ? ' sm-share-btn--again' : ''}"><i class="fa-solid ${c.shared_to ? 'fa-rotate-right' : 'fa-paper-plane'}"></i>${c.shared_to ? t('Resend') : t('Share')}</a>`;
                    html += `</div></div>`;
                });
                html += `</div>`;
            }
            html += `</div>`;
        });

        html += '</div>';
        el.innerHTML = html;
    } catch (e) {
        el.innerHTML = '<p style="font-size:16px;color:#ef4444">' + t('Could not load purchase history.') + '</p>';
    }
}

function toggleSmGold(id) {
    const box = document.getElementById('sm-goldbox-' + id);
    const chev = document.getElementById('sm-chev-' + id);
    if (!box) return;
    const open = box.style.display === 'block';
    box.style.display = open ? 'none' : 'block';
    if (chev) chev.style.transform = open ? 'rotate(0deg)' : 'rotate(180deg)';
}

async function smSaveProfile() {
    const firstname = document.getElementById('sm-firstnameInput') ? document.getElementById('sm-firstnameInput').value : '';
    const lastname = document.getElementById('sm-lastnameInput') ? document.getElementById('sm-lastnameInput').value : '';
    const fd = new FormData();
    fd.append('firstname', firstname);
    fd.append('lastname', lastname);
    const msg = document.getElementById('sm-profileMsg');
    const d = await (await fetch('/settings/profile',{method:'POST',body:fd})).json();
    msg.textContent = d.message;
    msg.style.color = d.success ? '#059669' : '#dc2626';
    msg.style.display = 'block';
    msg.scrollIntoView({ block: 'nearest' });   // the button can be far from the message (phones: fixed bottom bar)
    setTimeout(()=>msg.style.display='none', 3000);
    // Обновяваме UI
    const sidebarName = document.getElementById('sidebar-fullname');
    if (sidebarName) sidebarName.innerHTML = (firstname||'') + (firstname&&lastname?'<br>':'') + (lastname||'') || USER_FULL_NAME;
}

async function checkCurPass(input) {
    const val = input.value;
    const msg = document.getElementById('sm-curMsg');
    if (!val || !msg) return;
    const fd = new FormData();
    fd.append('current_password', val);
    try {
        const d = await (await fetch('/settings/check-password', {method:'POST', body:fd})).json();
        msg.textContent = d.valid ? t('✓ Correct') : t('✗ Incorrect password');
        msg.style.color = d.valid ? '#22c55e' : '#ef4444';
        msg.style.visibility = 'visible';
    } catch(e) {}
}

function togglePass(inputId, iconId) {
    const input = document.getElementById(inputId);
    const icon = document.getElementById(iconId);
    if (!input || !icon) return;
    const visible = input.getAttribute('data-visible') === 'true';
    input.style.webkitTextSecurity = visible ? 'disc' : 'none';
    input.setAttribute('data-visible', visible ? 'false' : 'true');
    icon.className = visible ? 'fa-regular fa-eye' : 'fa-regular fa-eye-slash';
    icon.style.fontSize = '15px';
}

function checkPassStrength(val) {
    const bars = ['bar1','bar2','bar3'].map(id => document.getElementById(id));
    if (!bars[0]) return;
    let score = 0;
    if (val.length > 0 && typeof zxcvbn !== 'undefined') {
        const z = zxcvbn(val).score;
        score = z < 2 ? 1 : z < 4 ? 2 : 3;
    }
    const colors = ['#EF4444','#F59E0B','#22C55E'];
    bars.forEach((b,i) => { if(b) b.style.background = val.length === 0 ? '#e5e7eb' : i < score ? colors[score-1] : '#e5e7eb'; });
    checkPassMatch();
}

function checkPassMatch() {
    const np = document.getElementById('sm-newPass');
    const cp = document.getElementById('sm-confPass');
    const msg = document.getElementById('sm-matchMsg');
    if (!np || !cp || !msg) return;
    if (cp.value.length === 0) { msg.style.visibility = 'hidden'; return; }
    if (np.value === cp.value) {
        msg.innerHTML = '<i class="fa-solid fa-circle-check" style="color:#22c55e"></i> <span style="color:#22c55e">' + t('Passwords match') + '</span>';
    } else {
        msg.innerHTML = '<i class="fa-solid fa-circle-xmark" style="color:#ef4444"></i> <span style="color:#ef4444">' + t('Passwords do not match') + '</span>';
    }
    msg.style.visibility = 'visible';
}

function openForgotFromSettings() {
    closeSettingsModal();
    const modal = document.getElementById('forgotModal');
    if (modal) { modal.style.display = 'flex'; }
    else { window.location.href = '/forgot-password'; }
}

async function smChangePassword() {
    const cur = document.getElementById('sm-curPass').value;
    const np  = document.getElementById('sm-newPass').value;
    const cp  = document.getElementById('sm-confPass').value;
    const msg = document.getElementById('sm-passMsg');
    if (np !== cp) { msg.textContent=t('Passwords do not match'); msg.style.color='#dc2626'; msg.style.display='block'; msg.scrollIntoView({ block: 'nearest' }); return; }
    if (np.length < 6) { msg.textContent=t('Password too short'); msg.style.color='#dc2626'; msg.style.display='block'; msg.scrollIntoView({ block: 'nearest' }); return; }
    const fd = new FormData();
    fd.append('current_password', cur);
    fd.append('new_password', np);
    const d = await (await fetch('/settings/password',{method:'POST',body:fd})).json();
    msg.textContent = d.message;
    msg.style.color = d.success ? '#059669' : '#dc2626';
    msg.style.display = 'block';
    msg.scrollIntoView({ block: 'nearest' });   // the button can be far from the message (phones: fixed bottom bar)
    if (d.success) {
        ['sm-curPass','sm-newPass','sm-confPass'].forEach(id => {
            const el = document.getElementById(id);
            if (el) el.value = '';
        });
    }
    setTimeout(()=>msg.style.display='none', 3000);
}

function saveTipsToggle(cb) {
    localStorage.setItem('mt_show_messages', cb.checked ? 'true' : 'false');
    document.getElementById('tips-track').style.background = cb.checked ? '#111827' : '#e5e7eb';
    document.getElementById('tips-thumb').style.transform = cb.checked ? 'translateX(18px)' : 'translateX(0)';
}

function smSetTheme(theme) {
    localStorage.setItem('mt_theme', theme);
    ['system','light','dark'].forEach(k => {
        const b = document.getElementById('sm-theme' + k.charAt(0).toUpperCase() + k.slice(1));
        if (!b) return;
        b.classList.toggle('active', k === theme);
    });
}

// Init
(function() {
    const v = localStorage.getItem('mt_show_messages') !== 'false';
    const cb = document.getElementById('tips-toggle');
    if (cb) {
        cb.checked = v;
        document.getElementById('tips-track').style.background = v ? '#111827' : '#e5e7eb';
        document.getElementById('tips-thumb').style.transform = v ? 'translateX(18px)' : 'translateX(0)';
    }
    smSetTheme(localStorage.getItem('mt_theme') || 'system');
})();

// bfcache fix - при връщане назад/напред браузърът може да покаже СТАРА
// "снимка" на цялата страница (вкл. sidebar-а с навигацията), взета от
// паметта, БЕЗ нова заявка към сървъра - затова нови промени (напр. нов
// nav линк) не се виждат, докато клиентът не натисне ръчно refresh.
// event.persisted === true означава точно такова възстановяване от bfcache
// -> насилваме пълен reload, за да е сигурно, че страницата е винаги
// актуална спрямо последния deploy, без клиентът да трябва да го прави сам.
window.addEventListener('pageshow', function(event) {
    closeSettingsModal();
    if (event.persisted) {
        window.location.reload();
    }
});

// trigger railway PR environment
