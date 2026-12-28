// app/static/js/admin_user_detail.js - Admin > user: one more move of the Windows program to another computer.
async function allowDesktopMove(btn, userId) {
    btn.disabled = true;
    try {
        const r = await fetch(`/admin/users/${userId}/desktop-move`, { method: 'POST' });
        if (!r.ok) throw new Error(String(r.status));
        window.location.reload();
    } catch (e) {
        btn.disabled = false;
        btn.textContent = 'Failed. Try again';
    }
}
