// app/static/js/first-lang.js - first visit, when the address of the visitor does not say "Bulgaria" (services/geo_lang.py: ask_browser).
// The time zone of the browser decides; the page is opened again only when it is in the other language. In <head>, so nothing is seen before that.
(function () {
    let zone = '';
    try { zone = Intl.DateTimeFormat().resolvedOptions().timeZone || ''; } catch (e) { /* an old browser */ }
    if (!zone) return;
    const lang = zone === 'Europe/Sofia' ? 'bg' : 'en';
    document.cookie = `first_lang=${lang}; path=/; SameSite=Lax`;
    const kept = document.cookie.includes(`first_lang=${lang}`);          // without cookies it would open again and again
    if (kept && lang !== document.documentElement.lang) window.location.reload();
}());
