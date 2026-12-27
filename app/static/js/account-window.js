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
