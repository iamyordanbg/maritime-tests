// app/static/js/unread-kept.js - right under the headers of a page (layouts/_page_header.html): the dots and the number of unread messages as they were last known,
// so they are there with the page and do not blink in on every one. js/notifications.js and js/sidebar.js ask the server after that.
if (window.showNotifUnread && window.showSupportUnread) {
    showNotifUnread(keptUnread('notif'));
    showSupportUnread(keptUnread('support'));
}
