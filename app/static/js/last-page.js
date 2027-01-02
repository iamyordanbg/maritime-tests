// app/static/js/last-page.js - leaving a test, a simulator or a review goes back to the page the user came from (Home, All Mistakes, Library, History).
// The pages with the side menu remember themselves (layouts/user_sidebar.html), the links with data-back lead there. Without a remembered page
// (a new tab) they keep their own address.
(function () {
    const KEY = 'last_page';
    const links = document.querySelectorAll('[data-back]');
    try {
        if (!links.length) {
            window.addEventListener('pageshow', () => sessionStorage.setItem(KEY, window.location.pathname));          // also after the browser's Back
            return;
        }
        const page = sessionStorage.getItem(KEY);
        if (page) links.forEach(a => { a.href = page; });
    } catch (e) { /* no storage in this browser: the links keep their own address */ }
}());
