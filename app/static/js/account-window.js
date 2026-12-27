// The account window on computers and tablets (css/account-window.css): the account menu, settings, support and
// notifications are one window. The header arrow goes one step back: settings page -> list of pages -> account menu.
// On phones these elements are hidden and nothing here changes the layout.
function showSettingsList() {
    document.getElementById('settingsModal').classList.add('sm-list');
    const title = document.getElementById('smHeadTitle');
    title.textContent = title.dataset.list;
}

// called by showSTab() (sidebar.js): a page is open, its name goes in the header
function settingsPageShown(tab) {
    document.getElementById('settingsModal').classList.remove('sm-list');
    document.getElementById('smHeadTitle').textContent = document.getElementById('stab-' + tab).title;
}

function showAccountMenu() {
    // after this click is over: a click outside the menu closes it (user_sidebar.js)
    setTimeout(() => document.getElementById('userMenuBtn').click(), 0);
}

// Computers: these two are opened from the account menu, so their arrow goes back there.
const MENU_PAGES = ['billing', 'usage'];
const isAccountWindow = () => window.matchMedia('(min-width: 768px) and (min-height: 501px)').matches;

function openAccountPage(tab) {
    openSettingsModal();
    showSTab(tab);
}

// swiping (settings-swipe.js) on a touch computer / tablet stays among the pages of the settings list
function swipeAllowed(from, to) {
    return !isAccountWindow() || (!MENU_PAGES.includes(from) && !MENU_PAGES.includes(to));
}

function settingsBack() {
    const list = document.getElementById('settingsModal').classList.contains('sm-list');
    const fromMenu = MENU_PAGES.some(t => !document.getElementById('stab-content-' + t).classList.contains('hidden'));
    if (!list && !fromMenu) { showSettingsList(); return; }
    closeSettingsModal();
    showAccountMenu();
}

function supportToMenu() { closeSupportModal(); showAccountMenu(); }
function notificationsToMenu() { closeNotifications(); showAccountMenu(); }

// Computers: without dimming, a click beside support / notifications closes them, as it does the menu and settings.
// A text that is being written is never thrown away by such a click.
document.addEventListener('click', e => {
    const close = { supportModal: 'closeSupportModal', notifModal: 'closeNotifications' }[e.target.id];
    if (!close || !isAccountWindow()) return;
    if ([...e.target.querySelectorAll('input, textarea')].some(f => f.offsetParent && f.value.trim())) return;
    window[close]();
});

// Computers: the mouse wheel over the account windows never moves the page behind them. A list inside a window
// still scrolls; at its end, or over a part that has nothing to scroll, the wheel does nothing.
const ACCOUNT_WINDOWS = '#userMenuPopup, #settingsModal .sm-panel, #supportModal .sup-panel, #notifModal .sup-panel, #plansModal, .dl-pop';

function canScroll(el, dx, dy) {
    const vertical = Math.abs(dy) >= Math.abs(dx);
    const overflow = getComputedStyle(el)[vertical ? 'overflowY' : 'overflowX'];
    if (overflow !== 'auto' && overflow !== 'scroll') return false;
    const pos = vertical ? el.scrollTop : el.scrollLeft;
    const max = vertical ? el.scrollHeight - el.clientHeight : el.scrollWidth - el.clientWidth;
    return (vertical ? dy : dx) < 0 ? pos > 0 : pos < max - 1;
}

document.addEventListener('wheel', e => {
    if (e.ctrlKey || !isAccountWindow()) return;               // Ctrl + wheel is the browser zoom
    const win = e.target.closest(ACCOUNT_WINDOWS);
    if (!win) return;
    for (let el = e.target; el; el = el === win ? null : el.parentElement) {
        if (canScroll(el, e.deltaX, e.deltaY)) return;
    }
    e.preventDefault();
}, { passive: false });
