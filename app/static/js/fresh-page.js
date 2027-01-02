// app/static/js/fresh-page.js - Home and All Mistakes (js/test-progress.js changes what their buttons show).
// Back from the test: a page that the browser kept in memory is read again, with the new answers
window.addEventListener('pageshow', (e) => { if (e.persisted && !window.IN_PROGRAM) window.location.reload(); });
