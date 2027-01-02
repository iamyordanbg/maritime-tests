// app/static/js/notifications.js
// In-platform notifications: messages from the administrator and "X replied to your comment". Separate from the Support Center.

function nfEscape(s) {
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

// Dots: [data-notif-dot] = notifications only; [data-unread-any] = notifications or support messages (avatar, Account)
async function updateNotifBadge() {
    try {
        const d = await (await fetch('/notifications/unread')).json();
        keepUnread('notif', d.count);
        showNotifUnread(d.count);
    } catch (e) {}
}

function showNotifUnread(count) {
    window._notifUnread = count;
    document.querySelectorAll('[data-notif-dot]').forEach(el => el.classList.toggle('has-unread', count > 0));
    refreshAnyUnreadDots();
}

// The last known number is shown with the page, so a dot does not blink in on every page; the server is asked after that
function keepUnread(kind, count) { try { sessionStorage.setItem('unread_' + kind, count); } catch (e) { /* no storage: the dot comes a moment later */ } }
function keptUnread(kind) { try { return Number(sessionStorage.getItem('unread_' + kind)); } catch (e) { return 0; } }

function refreshAnyUnreadDots() {
    const any = window._notifUnread > 0 || window._supportUnread > 0;
    document.querySelectorAll('[data-unread-any]').forEach(el => el.classList.toggle('has-unread', any));
}

let notifItems = [];

async function openNotifications() {
    document.getElementById('notifModal').style.display = 'block';
    document.body.style.overflow = 'hidden';
    showNotifPage('list');
    await loadNotifications();
}

function closeNotifications() {
    document.getElementById('notifModal').style.display = 'none';
    document.body.style.overflow = '';
}

// Footer button: "Mark all read" while something is unread; otherwise (and in an opened message) "Home"; none when empty
function showNotifPage(page) {
    const message = page === 'message';
    const unread = notifItems.some(n => !n.is_read);
    document.getElementById('notifListView').style.display = message ? 'none' : 'flex';
    document.getElementById('notifMessage').style.display = message ? 'block' : 'none';
    document.getElementById('nfBackBtn').style.display = message ? 'flex' : 'none';
    document.getElementById('notifTitle').textContent = t(message ? 'Notification' : 'Notifications');
    document.getElementById('nfReadAllBtn').style.display = !message && unread ? 'block' : 'none';
    document.getElementById('nfHomeBtn').style.display = message || (notifItems.length && !unread) ? 'block' : 'none';
    document.getElementById('nfFooter').style.display = message || notifItems.length ? 'block' : 'none';
}

function showNotifList() {
    renderNotifications();
    showNotifPage('list');
}

function notifGoHome() {
    const home = document.getElementById('nfHomeBtn').dataset.home;
    closeNotifications();
    if (location.pathname !== home) location.href = home;
}

function notifDate(iso) {
    return new Date(iso).toLocaleString(document.documentElement.lang || undefined,
        {day: '2-digit', month: '2-digit', year: 'numeric', hour: '2-digit', minute: '2-digit'});
}

const NF_BELL = '<svg class="nf-bell" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M6 8a6 6 0 0 1 12 0c0 7 3 9 3 9H3s3-2 3-9M10.3 21a1.9 1.9 0 0 0 3.4 0"/></svg>';

function renderNotifications() {
    const el = document.getElementById('notifList');
    if (!notifItems.length) { el.innerHTML = '<div class="sup-empty nf-empty">' + NF_BELL + '<p>' + t('No notifications yet') + '</p></div>'; return; }
    el.innerHTML = notifItems.map((n, i) => {
        const head = n.source === 'admin' ? `<b>${nfEscape(n.title)}</b>`
            : `<b>${nfEscape(n.actor)}</b> ${t(n.kind === 'reply' ? 'replied to your comment' : 'commented in a post you commented on')}`;
        const foot = (n.source === 'post' && n.post_title ? nfEscape(n.post_title) + ' · ' : '') + notifDate(n.created_at);
        return `
        <button type="button" class="nf-item${n.is_read ? '' : ' is-unread'}" data-index="${i}" data-on-click='[["openNotification","$num:index"]]'>
            <span class="nf-item-head">${head}</span>
            <span class="nf-item-body">${nfEscape(n.body)}</span>
            <span class="nf-item-date">${foot}</span>
        </button>`;
    }).join('');
}

async function loadNotifications() {
    const el = document.getElementById('notifList');
    el.innerHTML = '<p class="sup-empty">' + t('Loading...') + '</p>';
    notifItems = (await (await fetch('/notifications')).json()).items;
    showNotifList();
}

async function openNotification(index) {
    const n = notifItems[index];
    n.is_read = true;
    if (n.source === 'admin') {
        document.getElementById('notifMessageTitle').textContent = n.title;
        document.getElementById('notifMessageDate').textContent = notifDate(n.created_at);
        document.getElementById('notifMessageBody').textContent = n.body;
        showNotifPage('message');
        await fetch('/notifications/announcements/' + n.id + '/read', {method: 'POST'});
        updateNotifBadge();
        return;
    }
    fetch('/notifications/' + n.id + '/read', {method: 'POST'}).then(updateNotifBadge);
    closeNotifications();
    await openNewsCenter();
    openNewsPost(n.post_id, n.comment_id != null ? n.comment_id : undefined);
}

async function markAllNotificationsRead() {
    await fetch('/notifications/read', {method: 'POST'});
    await loadNotifications();
    updateNotifBadge();
}

updateNotifBadge();
setInterval(updateNotifBadge, 60000);
