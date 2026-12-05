// app/static/js/admin-mobile-nav.js
// Admin panel on phones (<768px): the side menu is a slide-in drawer (css/admin-mobile.css). Button, overlay, Esc and a tap on a
// menu link control it. On larger screens nothing here does anything (the button and overlay are hidden by the CSS).
function setAdminNav(open) {
    document.documentElement.classList.toggle('admin-nav-open', open);
    var btn = document.getElementById('adminNavBtn');
    if (btn) btn.setAttribute('aria-expanded', open ? 'true' : 'false');
}
function toggleAdminNav() { setAdminNav(!document.documentElement.classList.contains('admin-nav-open')); }
function closeAdminNav() { setAdminNav(false); }

document.addEventListener('keydown', function (e) { if (e.key === 'Escape') closeAdminNav(); });
document.getElementById('adminSidebarNav')?.addEventListener('click', function (e) { if (e.target.closest('a, button')) closeAdminNav(); });
// pages without the admin header (Demo, Sailor, Result) need room at the top for the menu button
document.addEventListener('DOMContentLoaded', function () {
    if (!document.querySelector('.ud-header')) document.documentElement.classList.add('admin-no-header');
});

// Support center on phones: from an open conversation back to the ticket list
function spBackToList() {
    document.getElementById('spChat')?.classList.remove('sp-chat-open');
    document.getElementById('spStartConv')?.classList.remove('sp-startconv-open');
    document.getElementById('spEmpty')?.classList.add('sp-empty-open');
}
