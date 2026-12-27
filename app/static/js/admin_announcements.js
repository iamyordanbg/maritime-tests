// Admin → Notifications: send a message to all users / delete a sent one.
(function () {
    const send = document.getElementById('anSend');
    send.addEventListener('click', async () => {
        const fd = new FormData();
        fd.append('title', document.getElementById('anTitle').value);
        fd.append('body', document.getElementById('anBody').value);
        if (!confirm('Send this notification to ALL users?')) return;
        send.disabled = true;                                        // a double click must not send it twice
        const data = await (await fetch('/admin/announcements/create', { method: 'POST', body: fd })).json();
        if (data.success) location.reload();
        else { send.disabled = false; alert(data.message); }
    });
    document.getElementById('anTable').addEventListener('click', async e => {
        const btn = e.target.closest('.an-delete');
        if (!btn || !confirm('Delete this notification for everyone?')) return;
        await fetch('/admin/announcements/' + btn.dataset.id + '/delete', { method: 'POST' });
        location.reload();
    });
})();
