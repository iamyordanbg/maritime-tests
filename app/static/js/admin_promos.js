// app/static/js/admin_promos.js
// Admin Plans & Promo управление — извлечена от app/templates/admin/promos.html (Правило 1).

// "No time limit": the days field is not needed (and not sent as a number) while it is ticked.
document.getElementById('noExpiry').addEventListener('change', function() {
    const days = document.getElementById('activationWindowDays');
    days.disabled = this.checked;
    days.required = !this.checked;
    if (this.checked) days.value = '';
});

document.getElementById('usageLimitType').addEventListener('change', function() {
    document.getElementById('usageLimitCountWrap').classList.toggle('hidden', this.value !== 'custom');
});
document.getElementById('promo-create-btn').addEventListener('click', createPromo);
document.getElementById('promo-copycode-btn').addEventListener('click', copyCode);
document.getElementById('bulkDeleteBtn').addEventListener('click', confirmBulkDelete);
document.getElementById('selectAllPromos').addEventListener('click', function() { toggleSelectAll(this); });
document.getElementById('promo-confirm-cancel-btn').addEventListener('click', closeConfirmModal);
document.getElementById('promo-details-close-btn').addEventListener('click', closePlanDetails);
document.getElementById('planDetailsOverlay').addEventListener('click', function(e) {
    if (e.target === this) closePlanDetails();
});
// One click handler for both tables: Plans & Promo (#promoTable) and the generated Promo codes (#codesTable)
function promoTableClick(e) {
    const checkEl = e.target.closest('.promo-check');
    if (checkEl) { updateBulkBar(); return; }
    const detailsBtn = e.target.closest('.promo-showdetails-btn');
    if (detailsBtn) { showPlanDetails(JSON.parse(detailsBtn.dataset.plan)); return; }
    const copyBtn = e.target.closest('.promo-copytext-btn');
    if (copyBtn) { copyText(copyBtn.dataset.code); return; }
    const delBtn = e.target.closest('.promo-delete-btn');
    if (delBtn) { deletePromo(delBtn.dataset.promoid, delBtn.dataset.keepaccess === '1'); return; }
    const delPayBtn = e.target.closest('.promo-deletepayment-btn');
    if (delPayBtn) { deletePayment(delPayBtn.dataset.paymentid); return; }
    const delGrantBtn = e.target.closest('.promo-deletegrant-btn');
    if (delGrantBtn) { deleteGrant(delGrantBtn.dataset.grantkind, delGrantBtn.dataset.grantid); }
}
document.getElementById('promoTable').addEventListener('click', promoTableClick);
document.getElementById('codesTable').addEventListener('click', promoTableClick);

// A deleted code stays in the Promo codes table: its status becomes Deleted, the row dims and moves to the bottom
function markCodeDeleted(id) {
    const row = document.getElementById(`codes_row_${id}`);
    if (!row) return;
    row.classList.add('opacity-40', 'bg-slate-900/40');
    const st = row.querySelector('.codes-status span');
    if (st) {
        st.className = 'dash-nowrap bg-rose-500/10 text-rose-400 border border-rose-500/20 px-1.5 py-0.5 rounded text-[14px] font-bold uppercase';
        st.textContent = 'Deleted';
    }
    row.querySelectorAll('.promo-copytext-btn, .promo-delete-btn').forEach(b => b.remove());
    row.parentNode.appendChild(row);
}

async function createPromo() {
    const restrictedEmail = document.getElementById('restrictedEmail').value.trim();
    const autoEmail = document.getElementById('autoEmail').checked;
    if (autoEmail && !restrictedEmail) {
        alert("Auto-email is checked, but the 'Restrict to email' field is empty - no recipient. Enter an email address or uncheck the box.");
        return;
    }
    const fd = new FormData();
    fd.append('promo_name', document.getElementById('promoName').value);
    fd.append('client_name', document.getElementById('clientName').value);
    fd.append('access_type', document.getElementById('accessType').value);
    fd.append('price', document.getElementById('promoPrice').value);
    fd.append('department_restriction', document.getElementById('departmentRestriction').value);
    fd.append('duration_days', document.getElementById('durationDays').value);
    fd.append('activation_window_days', document.getElementById('activationWindowDays').value);
    fd.append('no_expiry', document.getElementById('noExpiry').checked ? '1' : '0');
    fd.append('topics_allowed', document.getElementById('topicsAllowed').value);
    fd.append('tests_quota_override', document.getElementById('testsQuotaOverride').value);
    fd.append('restricted_email', document.getElementById('restrictedEmail').value);
    fd.append('usage_limit_type', document.getElementById('usageLimitType').value);
    fd.append('usage_limit_count', document.getElementById('usageLimitCount').value);
    fd.append('internal_note', document.getElementById('internalNote').value);
    fd.append('auto_email', document.getElementById('autoEmail').checked ? '1' : '0');
    fd.append('all_mistakes', document.getElementById('allMistakes').checked ? '1' : '0');
    fd.append('offline', document.getElementById('offlineSolving').checked ? '1' : '0');
    const res = await fetch('/admin/promos/create', { method: 'POST', body: fd });
    const data = await res.json();
    if (!data.success) {
        alert(data.error || 'The code could not be created.');
        return;
    }
    if (data.success) {
        document.getElementById('newCodeText').textContent = data.code;
        document.getElementById('newCodeDisplay').classList.remove('hidden');
        if (data.email_sent) showToast('✓ Code emailed automatically', true);
        setTimeout(() => location.reload(), 3000);
    }
}
function copyCode() { copyText(document.getElementById('newCodeText').textContent); }
function copyText(text) {
    navigator.clipboard.writeText(text).then(() => {
        const t = document.createElement('div');
        t.className = 'fixed bottom-6 right-6 z-[100] px-4 py-3 rounded-xl text-[14px] font-bold shadow-2xl border bg-emerald-500/20 border-emerald-500/40 text-emerald-300';
        t.textContent = '✓ Code copied!';
        document.body.appendChild(t);
        setTimeout(() => t.remove(), 3000);
    });
}

function showToast(text, ok=true) {
    const t = document.createElement('div');
    t.className = 'fixed bottom-6 right-6 z-[210] px-4 py-3 rounded-xl text-[14px] font-bold shadow-2xl border ' +
        (ok ? 'bg-emerald-500/20 border-emerald-500/40 text-emerald-300' : 'bg-rose-500/20 border-rose-500/40 text-rose-300');
    t.textContent = text;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 4000);
}

function openConfirmModal(text, onConfirm) {
    document.getElementById('confirmModalText').textContent = text;
    document.getElementById('confirmModal').classList.remove('hidden');
    const btn = document.getElementById('confirmModalBtn');
    const newBtn = btn.cloneNode(true); // clears old listeners
    btn.parentNode.replaceChild(newBtn, btn);
    newBtn.addEventListener('click', () => { closeConfirmModal(); onConfirm(); });
}
function closeConfirmModal() {
    document.getElementById('confirmModal').classList.add('hidden');
}

async function deletePromo(id, keepAccess) {
    const text = keepAccess ? 'This expired/used code will be deleted. The access of the users who activated it stays. Continue?'
                            : 'This promo code will be permanently deleted. Continue?';
    openConfirmModal(text, async () => {
        try {
            const res = await fetch(`/admin/promos/${id}/delete` + (keepAccess ? '?keep_access=1' : ''), { method: 'POST' });
            if (!res.ok) { showToast('Error: server returned ' + res.status, false); return; }
            const data = await res.json();
            if (data.success) {
                const row = document.getElementById(`promo_row_${id}`);
                if (row) row.remove();
                markCodeDeleted(id);
                showToast('✓ Promo code deleted');
                updateBulkBar();
            } else {
                showToast(data.message || 'Delete failed', false);
            }
        } catch (e) {
            showToast('Server connection error — check console', false);
            console.error('deletePromo failed:', e);
        }
    });
}

async function deletePayment(id) {
    openConfirmModal('This payment/plan will be permanently deleted - the user will lose access. Continue?', async () => {
        try {
            const res = await fetch(`/admin/payments/${id}/delete`, { method: 'POST' });
            if (!res.ok) { showToast('Error: server returned ' + res.status, false); return; }
            const data = await res.json();
            if (data.success) {
                const row = document.getElementById(`payment_row_${id}`);
                if (row) row.remove();
                showToast('✓ Payment deleted');
                updateBulkBar();
            } else {
                showToast(data.message || 'Delete failed', false);
            }
        } catch (e) {
            showToast('Server connection error — check console', false);
            console.error('deletePayment failed:', e);
        }
    });
}

async function deleteGrant(kind, id) {
    openConfirmModal('This activation will be deleted - the user will lose access. The code itself stays. Continue?', async () => {
        try {
            const res = await fetch(`/admin/grants/${kind}/${id}/delete`, { method: 'POST' });
            if (!res.ok) { showToast('Error: server returned ' + res.status, false); return; }
            const data = await res.json();
            if (data.success) {
                const row = document.getElementById(`grant_row_${kind}_${id}`);
                if (row) row.remove();
                showToast('✓ Activation deleted');
            } else {
                showToast(data.message || 'Delete failed', false);
            }
        } catch (e) {
            showToast('Server connection error — check console', false);
            console.error('deleteGrant failed:', e);
        }
    });
}

function toggleSelectAll(checkbox) {
    document.querySelectorAll('.promo-check').forEach(cb => cb.checked = checkbox.checked);
    updateBulkBar();
}

function updateBulkBar() {
    const checked = document.querySelectorAll('.promo-check:checked');
    const btn = document.getElementById('bulkDeleteBtn');
    document.getElementById('selectedCount').textContent = checked.length;
    btn.disabled = checked.length === 0;

    const all = document.querySelectorAll('.promo-check');
    const selectAll = document.getElementById('selectAllPromos');
    if (selectAll) selectAll.checked = all.length > 0 && checked.length === all.length;
}

function confirmBulkDelete() {
    const checked = Array.from(document.querySelectorAll('.promo-check:checked')).map(cb => cb.value);
    if (checked.length === 0) return;

    openConfirmModal(`${checked.length} promo code(s) will be permanently deleted. Continue?`, async () => {
        try {
            const res = await fetch('/admin/promos/bulk-delete', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ ids: checked })
            });
            if (!res.ok) { showToast('Error: server returned ' + res.status, false); return; }
            const data = await res.json();
            if (data.success) {
                checked.forEach(id => {
                    const row = document.getElementById(`promo_row_${id}`);
                    if (row) row.remove();
                    markCodeDeleted(id);
                });
                showToast(`✓ Deleted ${data.deleted} promo code(s)`);
                updateBulkBar();
            } else {
                showToast(data.message || 'Delete failed', false);
            }
        } catch (e) {
            showToast('Server connection error — check console', false);
            console.error('bulkDelete failed:', e);
        }
    });
}

function showPlanDetails(p) {
    const rows = [
        ['Code', p.code || '—'],
        ['Promo name', p.promo_name || '—'],
        ['Holder', p.client_name || '—'],
        ['Type', p.plan_type_label],
        ...(p.test_title ? [['Paid for test', p.test_title]] : []),
        ['Access type', p.access_type || '—'],
        ['Price', p.price != null ? p.price + ' €' : '—'],
        ['Test type (department)', p.department_restriction ? p.department_restriction.charAt(0).toUpperCase()+p.department_restriction.slice(1) : 'All (chosen at activation)'],
        ['Duration after activation', p.duration_days + ' days'],
        // БЪГ ФИКС: тези 4 полета са концепции, приложими САМО за Custom
        // Promo кодове (chakащ период за активиране, email ограничение,
        // брой теми, custom usage limit) - за стандартни планове (Basic/
        // Plus/Gold) преди тук имаше hardcode-нати fallback стойности
        // (|| 30, 'No restriction', || 1, '1 person'), които СЪЗДАВАХА
        // ВПЕЧАТЛЕНИЕ, че тези настройки реално важат за стандартния план,
        // докато той просто няма такава концепция. Никакъв hardcode
        // fallback вече не се прилага без изрично одобрение (виж
        // CLAUDE.md) - показва се честно 'N/A (стандартен план)'.
        ['Active period', p.activation_window_days != null ? (p.activation_window_days + ' days') : (p.is_custom ? 'No time limit' : 'N/A (direct activation)')],
        ['Topics allowed', p.topics_allowed],
        ['Tests quota', p.tests_quota_override],
        ['All Mistakes', p.is_custom ? (p.all_mistakes ? 'Included' : 'Not included') : 'Per plan'],
        ['Offline solving', p.is_custom ? (p.offline ? 'Included' : 'Not included') : 'Per plan'],
        ['Restricted to email', p.is_custom ? (p.restricted_email || 'No restriction') : 'N/A (direct payment)'],
        ['Usage limit', p.is_custom
            ? (p.usage_limit_type === 'custom' ? ('Custom — ' + (p.usage_limit_count != null ? p.usage_limit_count : 'N/A') + ' activations') : (p.usage_limit_type === 'multiple' ? 'Multiple (unlimited)' : '1 person'))
            : '1 person (own account)'],
        ['Used so far', p.used_count != null ? p.used_count : 'N/A'],
        ['Activated department', p.department || '—'],
        ['Activated level', p.level || '—'],
        ['Internal note', p.internal_note || '—'],
    ];
    let html = '';
    rows.forEach(([label, value]) => {
        html += `<div class="promo-details-row">
            <span class="promo-details-label">${label}</span>
            <span class="promo-details-value">${value}</span>
        </div>`;
    });
    document.getElementById('planDetailsBody').innerHTML = html;
    document.getElementById('planDetailsOverlay').classList.add('promo-details-overlay-open');
}

function closePlanDetails() {
    document.getElementById('planDetailsOverlay').classList.remove('promo-details-overlay-open');
}
