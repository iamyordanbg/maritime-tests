// app/static/js/news_center.js
// News Center — споделена между user_sidebar.html и layouts/admin_sidebar.html
// (Правило 3 anti-duplication - беше дублирана идентично на 2 места).

// Докато попъп е отворен, фонът зад него не се скролва: колелцето върху затъмнението се блокира,
// а вътрешният скрол не "прелива" във фона (виж и overscroll-behavior в CSS/inline стила).
function lockPopupScroll(overlay, scrollSelector) {
    if (!overlay || overlay.dataset.scrollLocked) return;
    overlay.dataset.scrollLocked = '1';
    ['wheel', 'touchmove'].forEach(function (type) {
        overlay.addEventListener(type, function (e) {
            if (!e.target.closest(scrollSelector)) e.preventDefault();
        }, { passive: false });
    });
}

async function openNewsCenter(scrollToId) {
    if (typeof scrollToId === 'number') window._newsFirstId = scrollToId;   // opened from a tile: that post is the first in the feed
    lockPopupScroll(document.getElementById('newsCenterModal'), '.nc-content');
    document.getElementById('newsCenterModal').style.display = 'flex';
    document.body.style.overflow = 'hidden';
    await showNewsList();
    // Opened from a dashboard tile: bring that post to the top of the feed
    if (typeof scrollToId === 'number') {
        const card = document.getElementById('ns-card-' + scrollToId);
        if (card) card.scrollIntoView({block: 'start'});
    }
}

function closeNewsCenter() {
    document.getElementById('newsCenterModal').style.display = 'none';
    document.body.style.overflow = '';
    if (typeof refreshDashNews === 'function') refreshDashNews();   // dashboard tiles show the fresh views / comments / likes
}

async function showNewsList() {
    document.getElementById('newsCenterTitle').textContent = t('News');
    document.getElementById('newsBackBtn').style.display = 'none';
    document.getElementById('newsListView').style.display = 'block';
    document.getElementById('newsDetailView').style.display = 'none';
    if(document.getElementById('newsAdminForm')) document.getElementById('newsAdminForm').style.display = 'none';
    if(document.getElementById('newsSearchInput')) document.getElementById('newsSearchInput').value = '';

    const res = await fetch('/feed/latest?limit=50');
    window._newsPosts = pinNewsFirst(await res.json(), window._newsFirstId);
    renderNewsFeed(window._newsPosts);
}

function filterNews(q) {
    const posts = (window._newsPosts || []).filter(p => p.title.toLowerCase().includes(q.toLowerCase()));
    renderNewsFeed(posts);
}

// The admin layout marks its News Center with data-admin="1": only there the posts get an Edit button (news_admin.js).
function isNewsAdmin() {
    const m = document.getElementById('newsCenterModal');
    return !!m && m.dataset.admin === '1';
}

// The post that was opened goes to the very top of the news column; the others keep their order below it (all screens).
// Used by the dashboard tiles (dashboard.js) and by the News Center feed.
function pinNewsFirst(posts, id) {
    if (id == null) return posts;
    const i = posts.findIndex(p => p.id === id);
    if (i <= 0) return posts;
    return [posts[i]].concat(posts.slice(0, i), posts.slice(i + 1));
}

function ncEscape(s) {
    return String(s == null ? '' : s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;').replace(/"/g,'&quot;').replace(/'/g,'&#39;');
}

function nsToast(text) {
    const t = document.createElement('div');
    t.className = 'ns-toast';
    t.textContent = text;
    document.body.appendChild(t);
    setTimeout(() => t.remove(), 2200);
}

// Views are an admin-only figure: the API sends `views` only to admins, so nobody else gets an eye counter.
function newsViewsHTML(p, cls) {
    return p.views === undefined ? '' : `<span${cls ? ` class="${cls}"` : ''}><i class="fa-regular fa-eye"></i> ${p.views}</span>`;
}

// Counters row: (admin: views), likes, comments, shares. The date is only shown on desktop (.ns-date).
function nsCountsHTML(p) {
    return `${newsViewsHTML(p, 'ns-count')}
        <span class="ns-count" data-ns-likes><i class="fa-regular fa-thumbs-up"></i> ${countText(p.likes)}</span>
        <span class="ns-count" data-ns-comments><i class="fa-regular fa-comment"></i> ${countText(p.comments)}</span>
        <span class="ns-count" data-ns-shares><i class="fa-solid fa-share"></i> ${countText(p.shares)}</span>`;
}

// ctx: 'c' = comments box under a feed card, 'd' = the opened post view
function nsCommentInput(ctx, postId) {
    return document.getElementById(ctx === 'd' ? 'newsCommentInput' : 'ns-cinput-' + postId);
}

// A commenter's avatar: their current profile photo, or their initial when they have none. Shared by every comment list.
function newsAvatarHTML(c, cls) {
    const initial = ncEscape((c.user || '?').charAt(0).toUpperCase());
    return `<div class="${cls}">${c.avatar ? `<img src="${ncEscape(c.avatar)}" alt="" loading="lazy" data-on-error='[["@style","$this","display","none"]]'>` : ''}<span>${initial}</span></div>`;
}

function nsCommentHTML(c, ctx, postId, replyTo) {
    return `<div class="nc-cm${c.parent_id ? ' nc-cm--reply' : ''}" data-cid="${c.id}">
        ${newsAvatarHTML(c, 'nc-cm-avatar')}
        <div class="nc-cm-main">
            <div class="nc-cm-name">${ncEscape(c.user)} <span class="nc-cm-time">${ncEscape(c.time_ago)}</span></div>
            <div class="nc-cm-body">${replyTo ? `<span class="nc-cm-to">↪ ${ncEscape(replyTo)}</span> ` : ''}${ncEscape(c.body)}</div>
            <button type="button" class="nc-cm-reply" data-ctx="${ctx}" data-pid="${postId}" data-cid="${c.id}" data-name="${ncEscape(c.user)}"
                data-on-click='[["startNsReply","$data:ctx","$num:pid","$num:cid","$data:name"]]'>${t('Reply')}</button>
        </div>
    </div>`;
}

// Top-level comments, each followed by all of its replies (oldest first)
function nsThreadHTML(comments, ctx, postId) {
    if (!comments.length) return '<p class="ns-note' + (ctx === 'd' ? ' ns-note--light' : '') + '">' + t('No comments yet') + '</p>';
    const byId = {}; comments.forEach(c => byId[c.id] = c);
    const rootOf = c => { let r = c; while (r.parent_id && byId[r.parent_id]) r = byId[r.parent_id]; return r.id; };
    const roots = comments.filter(c => !c.parent_id || !byId[c.parent_id]);
    return roots.map(r => nsCommentHTML(r, ctx, postId, '') +
        comments.filter(c => c.id !== r.id && rootOf(c) === r.id)
                .map(c => nsCommentHTML(c, ctx, postId, byId[c.parent_id] ? byId[c.parent_id].user : '')).join('')).join('');
}

function startNsReply(ctx, postId, commentId, name) {
    const inp = nsCommentInput(ctx, postId);
    if (!inp) return;
    cancelNsReply(ctx, postId, true);
    inp.dataset.parent = commentId;
    inp.placeholder = t('Reply to ') + name + '...';
    const row = inp.parentElement;
    row.insertAdjacentHTML('beforebegin', `<div class="nc-replying" data-ctx="${ctx}" data-pid="${postId}">
        <span>${t('Replying to')} <b>${ncEscape(name)}</b></span>
        <button type="button" aria-label="${t('Cancel reply')}" data-ctx="${ctx}" data-pid="${postId}" data-on-click='[["cancelNsReply","$data:ctx","$num:pid"]]'>✕</button></div>`);
    inp.focus();
}

function cancelNsReply(ctx, postId, keepFocus) {
    const inp = nsCommentInput(ctx, postId);
    if (!inp) return;
    delete inp.dataset.parent;
    inp.placeholder = t('Write a comment...');
    const bar = inp.parentElement.previousElementSibling;
    if (bar && bar.classList.contains('nc-replying')) bar.remove();
}

async function nsLoadComments(ctx, postId) {
    const list = document.getElementById(ctx === 'd' ? 'newsCommentsList' : 'ns-comments-list-' + postId);
    const data = await (await fetch('/feed/post/' + postId + '/comments')).json();   // does not count as a view
    list.innerHTML = nsThreadHTML(data.comments, ctx, postId);
    if (ctx === 'c') nsUpdateCount(postId, 'comments', data.comments.length);
}

async function nsPostComment(ctx, postId) {
    const inp = nsCommentInput(ctx, postId);
    const body = inp.value.trim(); if (!body) return;
    const payload = {body};
    if (inp.dataset.parent) payload.parent_id = Number(inp.dataset.parent);
    const res = await fetch('/feed/comment/' + postId, {
        method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify(payload)
    });
    if (res.status === 401) { nsToast(t('Log in to comment')); return; }
    if (!res.ok) return;
    inp.value = '';
    cancelNsReply(ctx, postId);
    await nsLoadComments(ctx, postId);
}

function renderNewsFeed(posts) {
    const el = document.getElementById('newsListItems');
    if (!posts.length) {
        el.innerHTML = '<p class="ns-empty">' + t('No posts found') + '</p>';
        return;
    }
    el.innerHTML = posts.map(p => `
        <div class="ns-card${p.liked ? ' is-liked' : ''}" id="ns-card-${p.id}" data-id="${p.id}">
            <div class="ns-card-open" data-id="${p.id}" data-on-click='[["openNewsPost","$num:id"]]'>
                <div class="ns-card-top">
                    <p class="ns-title${newsTitleClass(p)}">${newsTitleHTML(p)}</p>
                    <div class="ns-text">
                        <span class="ns-short">${ncEscape(p.body)}</span>
                        <span class="ns-full">${ncEscape(p.body)}</span>
                    </div>
                </div>
                ${p.image_url ? `<img class="ns-img" src="${ncEscape(p.image_url)}" alt="" data-on-error='[["@style","$this","display","none"]]'>` : ''}
            </div>
            ${(p.body || '').length > 150 ? `<button type="button" class="ns-more" data-id="${p.id}" data-on-click='[["toggleNsBody","$num:id"]]'>${t('See more')}</button>` : ''}
            <div class="ns-meta">
                <span class="ns-date">${ncEscape(p.time_ago)}</span>
                <span class="ns-counts">${nsCountsHTML(p)}</span>
            </div>
            <div class="ns-actions">
                <button type="button" class="ns-btn ns-like-btn" data-id="${p.id}" data-on-click='[["toggleNsLike","$num:id"]]'>
                    <i class="${p.liked ? 'fa-solid' : 'fa-regular'} fa-thumbs-up"></i> ${t('Like')}
                </button>
                <button type="button" class="ns-btn" data-id="${p.id}" data-on-click='[["toggleNsComments","$num:id"]]'>
                    <i class="fa-regular fa-comment"></i> ${t('Comment')}
                </button>
                <button type="button" class="ns-btn" data-id="${p.id}" data-on-click='[["shareNsPost","$num:id"]]'>
                    <i class="fa-solid fa-share"></i> ${t('Share')}
                </button>
                ${isNewsAdmin() ? `<button type="button" class="ns-btn ns-edit-btn" data-id="${p.id}" data-on-click='[["openNewsEdit","$num:id"]]'>
                    <i class="fa-solid fa-pen"></i> ${t('Edit')}
                </button>` : ''}
            </div>
            <div class="ns-comments-box">
                <div class="ns-comments-list" id="ns-comments-list-${p.id}"><p class="ns-note">${t('Loading...')}</p></div>
                <div class="ns-comment-row">
                    <input type="text" class="ns-comment-input" id="ns-cinput-${p.id}" data-id="${p.id}" maxlength="1000" placeholder="${t('Write a comment...')}"
                        data-on-keydown='[["!ifKey","Enter","submitNsComment","$num:id"]]'>
                    <button type="button" class="ns-comment-send" data-id="${p.id}" aria-label="${t('Send comment')}" data-on-click='[["submitNsComment","$num:id"]]'>→</button>
                </div>
            </div>
        </div>`).join('');
}

function toggleNsBody(id) {
    const card = document.getElementById('ns-card-' + id);
    const expanded = card.classList.toggle('is-expanded');
    card.querySelector('.ns-more').textContent = expanded ? t('Show less') : t('See more');
}

function nsUpdateCount(id, key, value) {
    const el = document.querySelector(`#ns-card-${id} [data-ns-${key}]`);
    if (el) el.lastChild.textContent = ' ' + value;
    const post = (window._newsPosts || []).find(p => p.id === id);
    if (post) post[key] = value;
}

async function toggleNsLike(id) {
    let res;
    try { res = await fetch('/feed/like/' + id, {method: 'POST'}); } catch (e) { return; }
    if (res.status === 401) { nsToast(t('Log in to like')); return; }
    if (!res.ok) return;
    const data = await res.json();
    const card = document.getElementById('ns-card-' + id);
    card.classList.toggle('is-liked', data.liked);
    const icon = card.querySelector('.ns-like-btn i');
    icon.classList.toggle('fa-solid', data.liked);
    icon.classList.toggle('fa-regular', !data.liked);
    nsUpdateCount(id, 'likes', data.likes);
    const post = (window._newsPosts || []).find(p => p.id === id);
    if (post) post.liked = data.liked;
}

// Copy text to the clipboard. Resolves to true when it worked (modern API, or the old textarea trick on plain http).
async function nsCopyText(text) {
    try {
        if (navigator.clipboard && window.isSecureContext) { await navigator.clipboard.writeText(text); return true; }
    } catch (e) { /* fall through to the textarea copy */ }
    const ta = document.createElement('textarea');
    ta.value = text; ta.setAttribute('readonly', '');
    ta.style.cssText = 'position:fixed;top:0;left:0;opacity:0';
    document.body.appendChild(ta); ta.select();
    let ok = false;
    try { ok = document.execCommand('copy'); } catch (e) { ok = false; }
    ta.remove();
    return ok;
}

// A small notice right under the Share button for 2 seconds: the link is copied, and which address was copied.
function nsShowCopied(btn, url) {
    const old = document.querySelector('.ns-copied');
    if (old) old.remove();
    if (!btn) { nsToast(t('✓ Link copied')); return; }
    const tip = document.createElement('div');
    tip.className = 'ns-copied';
    tip.setAttribute('role', 'status');
    tip.innerHTML = `<b>${ncEscape(t('✓ Link copied'))}</b><span>${ncEscape(url.replace(/^https?:\/\//, ''))}</span>`;
    document.body.appendChild(tip);
    const r = btn.getBoundingClientRect();
    const left = Math.max(8, Math.min(r.left + r.width / 2 - tip.offsetWidth / 2, window.innerWidth - tip.offsetWidth - 8));
    tip.style.left = left + 'px';
    tip.style.top = (r.bottom + 8) + 'px';
    setTimeout(() => tip.remove(), 2000);
}

// Shared by the News Center and the reader: Share copies the post link (no system share sheet), shows the notice under the
// button, then counts the share once per user. Resolves to the new share total, or null when nothing was copied.
async function newsSharePost(id, title, btn) {
    const url = window.location.origin + '/dashboard?news=' + id;
    if (!(await nsCopyText(url))) { nsToast(t('The link could not be copied')); return null; }
    nsShowCopied(btn, url);
    try {
        const res = await fetch('/feed/share/' + id, {method: 'POST'});
        return res.ok ? (await res.json()).shares : null;
    } catch (e) { return null; }
}

async function shareNsPost(id) {
    const post = (window._newsPosts || []).find(p => p.id === id);
    const btn = document.querySelector(`#ns-card-${id} .ns-btn[data-on-click*="shareNsPost"]`);
    const shares = await newsSharePost(id, post ? post.title : '', btn);
    if (shares !== null) nsUpdateCount(id, 'shares', shares);
}

async function toggleNsComments(id) {
    const card = document.getElementById('ns-card-' + id);
    if (card.classList.toggle('show-comments')) { try { await nsLoadComments('c', id); } catch (e) {} }
}

function submitNsComment(id) { return nsPostComment('c', id); }


async function openNewsPost(id, scrollToCommentId) {
    // Admin on a laptop / desktop: the post opens in the same reader the users see (dash_news_reader.js)
    if (isNewsAdmin() && typeof openDashNewsPost === 'function' && window.matchMedia('(min-width: 768px)').matches) { openDashNewsPost(id); return; }
    currentNewsPostId = id;
    window._newsFirstId = id;                                       // back in the list the opened post stays on top
    if (typeof pinDashNews === 'function') pinDashNews(id);
    document.getElementById('newsCenterTitle').textContent = t('Post');
    document.getElementById('newsBackBtn').style.display = 'block';
    document.getElementById('newsListView').style.display = 'none';
    document.getElementById('newsAdminForm').style.display = 'none';
    document.getElementById('newsDetailView').style.display = 'block';
    document.getElementById('newsPostTitle').textContent = '...';
    document.getElementById('newsPostBody').textContent = '';
    document.getElementById('newsCommentsList').innerHTML = '';

    const res = await fetch('/feed/post/' + id);
    const data = await res.json();
    setNewsTitle(document.getElementById('newsPostTitle'), data);
    document.getElementById('newsPostMeta').innerHTML = `${newsViewsHTML(data, 'ns-count')} <span class="ns-count"><i class="fa-regular fa-thumbs-up"></i> ${countText(data.likes)}</span> <span class="ns-count"><i class="fa-regular fa-comment"></i> ${data.comments.length}</span> <span class="ns-count"><i class="fa-solid fa-share"></i> ${countText(data.shares)}</span><span class="ns-date"> · ${ncEscape(data.time_ago)}</span>`;
    document.getElementById('newsPostBody').textContent = data.body;
    const imgEl = document.getElementById('newsPostImage');
    imgEl.innerHTML = data.image_url ? `<img class="nc-post-img" src="${ncEscape(data.image_url)}" alt="">` : '';

    cancelNsReply('d', id);
    document.getElementById('newsCommentsList').innerHTML = nsThreadHTML(data.comments, 'd', id);
    if (scrollToCommentId) {
        const el = document.querySelector(`#newsCommentsList [data-cid="${scrollToCommentId}"]`);
        if (el) { el.scrollIntoView({block: 'center'}); el.classList.add('nc-cm--flash'); }
    }
}

function closeNewsPost() { showNewsList(); }

function submitNewsComment() { if (currentNewsPostId) return nsPostComment('d', currentNewsPostId); }

function openNewsAdminForm() {
    const form = document.getElementById('newsAdminForm');
    if (form.classList.contains('is-editing')) {        // coming from the edit mode: start a clean "New Post"
        form.classList.remove('is-editing'); delete form.dataset.postId; delete form.dataset.hadImage;
        document.getElementById('naTitle').value = ''; document.getElementById('naBody').value = ''; clearNewsImage();
        document.getElementById('nc-form-heading').textContent = t('New Post');
    }
    document.getElementById('naStatus').style.display = 'none';
    document.getElementById('newsCenterTitle').textContent = t('New Post');
    document.getElementById('newsBackBtn').style.display = 'block';
    document.getElementById('newsListView').style.display = 'none';
    document.getElementById('newsDetailView').style.display = 'none';
    document.getElementById('newsAdminForm').style.display = 'block';
    loadNaPosts();
}

function closeNewsAdminForm() { showNewsList(); }

function previewNewsImage(input) {
    if (input.files && input.files[0]) {
        const reader = new FileReader();
        reader.onload = e => { document.getElementById('naPreviewImg').src = e.target.result; document.getElementById('naImagePreview').style.display = 'block'; };
        reader.readAsDataURL(input.files[0]);
    }
}
function clearNewsImage() { document.getElementById('naImage').value = ''; document.getElementById('naImagePreview').style.display = 'none'; }

async function submitNewsPost() {
    const title = document.getElementById('naTitle').value.trim();
    const body = document.getElementById('naBody').value.trim();
    const st = document.getElementById('naStatus');
    if (!title || !body) { st.textContent = t('Title and content required.'); st.style.display = 'block'; return; }
    st.style.display = 'none';
    const fd = new FormData(); fd.append('title', title); fd.append('body', body);
    const img = document.getElementById('naImage').files[0]; if (img) fd.append('image', img);
    const res = await fetch('/admin/feed/post', {method: 'POST', body: fd});
    const data = await res.json();
    if (data.ok) {
        document.getElementById('naTitle').value = '';
        document.getElementById('naBody').value = '';
        clearNewsImage();
        loadNaPosts();
        showNewsList();
    }
}

async function loadNaPosts() {
    const res = await fetch('/admin/feed/posts'); const posts = await res.json();
    const el = document.getElementById('naPostsList');
    el.innerHTML = posts.length
        ? '<p class="na-list-head">' + t('Published') + '</p>' +
          posts.map(p => `<div class="na-list-row">
              <span class="na-list-title">${ncEscape(p.title)}</span>
              ${isNewsAdmin()
                  ? `<button type="button" class="na-list-edit" data-id="${p.id}" data-on-click='[["openNewsEdit","$num:id"]]'>${t('Edit')}</button>`
                  : `<button type="button" class="na-list-edit" data-id="${p.id}" data-on-click='[["deleteNewsPost","$num:id"]]'>${t('Delete')}</button>`}
          </div>`).join('')
        : '<p class="na-list-empty">' + t('No posts yet.') + '</p>';
}

// Admin on the user layout (no edit form there): delete straight from the "Published" list. The admin layout deletes from the edit form (news_admin.js).
async function deleteNewsPost(id) {
    if (!confirm(t('Delete this post?'))) return;
    try {
        const res = await fetch('/admin/feed/post/' + id, {method: 'DELETE'});
        const data = await res.json().catch(() => ({}));
        if (!res.ok) { alert(data.error || t('The post could not be deleted.')); return; }
    } catch (e) { alert(t('The post could not be deleted.')); return; }
    loadNaPosts();
}

let currentSignalType = 'question';

