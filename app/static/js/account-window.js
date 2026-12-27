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

function settingsBack() {
    if (!document.getElementById('settingsModal').classList.contains('sm-list')) { showSettingsList(); return; }
    closeSettingsModal();
    showAccountMenu();
}

function supportToMenu() { closeSupportModal(); showAccountMenu(); }
function notificationsToMenu() { closeNotifications(); showAccountMenu(); }
