// app/static/js/user_sidebar.js
// User Sidebar (менюто на акаунта) — извлечена от app/templates/layouts/user_sidebar.html (Правило 1).

    function toggleUserMenu(e) {
        if (window.IN_PROGRAM) return;          // the Windows program: no menu, the icon only shows the e-mail (js/program.js)
        e.stopPropagation();
        const popup = document.getElementById('userMenuPopup');
        if (popup.classList.contains('hidden')) {
            // Set email in popup header
            const emailEl = document.getElementById('userPopupEmail');
            if (emailEl) {
                const btn = document.getElementById('userMenuBtn');
                const title = btn ? btn.getAttribute('data-email') : '';
                if (title) emailEl.textContent = title;
            }
            popup.classList.remove('hidden');
        } else {
            popup.classList.add('hidden');
        }
    }

    document.addEventListener('click', e => {
        const btn = document.getElementById('userMenuBtn');
        const popup = document.getElementById('userMenuPopup');
        if (popup && btn && !btn.contains(e.target) && !popup.contains(e.target)) {
            popup.classList.add('hidden');
        }
    });

    // Animated lighthouse logo (sidebar + phone header): js/lighthouse-logo.js
    window.addEventListener('pageshow', function() {
        const popup = document.getElementById('userMenuPopup');
        if (popup) popup.classList.add('hidden');
    });


// Support ticket body character counter (data-on-input in user_sidebar.html).
function updateTicketBodyCount(textarea) {
    var counter = document.getElementById('ticketBodyCount');
    if (counter) counter.textContent = textarea.value.length + '/500';
}
