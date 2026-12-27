// app/static/js/admin-mobile-nav.js
// Admin panel on phones (<768px): the menu is a permanent icon strip (css/admin-mobile.css), nothing to open here.
// Support center on phones: from an open conversation back to the ticket list
function spBackToList() {
    document.getElementById('spChat')?.classList.remove('sp-chat-open');
    document.getElementById('spStartConv')?.classList.remove('sp-startconv-open');
    document.getElementById('spEmpty')?.classList.add('sp-empty-open');
}
