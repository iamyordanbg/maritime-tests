// app/static/js/dash_news_reader.js
// Desktop news reader popup (dashboard). A tile opens the post: text, the whole picture, views / like / comments,
// the 3 most-liked comments (+ "View more") and a comment box; below it the other posts, scrollable, each opening in place.
// Phones open the News Center instead (news_center.js).
const dnr = { postId: null, offset: 0, pageSize: 3, total: 0, posts: [] };

function dnrEsc(s) { return typeof ncEscape === 'function' ? ncEscape(s) : String(s == null ? '' : s); }

function closeDashNews() {
    const overlay = document.getElementById('dashNewsOverlay');
    if (overlay) overlay.style.display = 'none';
    document.body.style.overflow = '';
    if (typeof refreshDashNews === 'function') refreshDashNews();   // tiles show the fresh views / comments / likes
}

// Phones: a tile opens the full-screen News Center (feed); there the post itself opens on a second tap.
function openDashNews(id) {
    if (typeof pinDashNews === 'function') pinDashNews(id);          // the opened post becomes the first tile
    if (window.matchMedia('(max-width: 767px)').matches) openNewsCenter(id);
    else openDashNewsPost(id);
}

function dnrOverlay() {
    let overlay = document.getElementById('dashNewsOverlay');
    if (overlay) return overlay;
    overlay = document.createElement('div');
    overlay.id = 'dashNewsOverlay';
    overlay.className = 'dash-news-overlay';
    overlay.innerHTML = `<div class="dash-news-modal">
        <div class="dash-news-modal-head">
            <button type="button" class="dash-news-modal-home" aria-label="${t('Back to home')}" data-on-click='[["closeDashNews"]]'><i class="fa-solid fa-house"></i> ${t('Home')}</button>
            <div class="dnr-search">
                <i class="fa-solid fa-magnifying-glass dnr-search-icon"></i>
                <input type="text" id="dnrSearch" class="dnr-search-input" placeholder="${t('Search...')}" autocomplete="off" aria-label="${t('Search news')}"
                    data-on-input='[["dashNewsSearch","$value"]]'>
            </div>
            <button type="button" class="dash-news-modal-close" aria-label="${t('Close')}" data-on-click='[["closeDashNews"]]'>✕</button>
        </div>
        <div id="dashNewsBody"></div>
    </div>`;
    overlay.addEventListener('click', e => { if (e.target === overlay) closeDashNews(); });
    document.body.appendChild(overlay);
    lockPopupScroll(overlay, '#dashNewsBody');
    return overlay;
}

function dnrCommentHTML(c, isReply) {
    const replies = (c.replies || []).map(r => dnrCommentHTML(r, true)).join('');
    const to = isReply && c.reply_to ? `<span class="dnr-to">↪ ${dnrEsc(c.reply_to)}</span> ` : '';
    return `<div class="dnr-comment${isReply ? ' is-reply' : ''}" data-cid="${c.id}">
        <div class="dnr-comment-head">${newsAvatarHTML(c, 'dnr-avatar')}<b>${dnrEsc(c.user)}</b><span>${dnrEsc(c.time_ago)}</span></div>
        <p>${to}${dnrEsc(c.body)}</p>
        <div class="dnr-comment-actions">
            <button type="button" class="dnr-clike${c.liked ? ' is-liked' : ''}" data-id="${c.id}" data-on-click='[["dashNewsCommentLike","$num:id"]]'>
                <i class="${c.liked ? 'fa-solid' : 'fa-regular'} fa-thumbs-up"></i> <span>${countText(c.likes)}</span>
            </button>
            <button type="button" class="dnr-reply-btn" data-id="${c.id}" data-on-click='[["dashNewsReply","$num:id"]]'>${t('Reply')}</button>
        </div>
        <div class="dnr-reply-slot"></div>
        ${isReply ? '' : `<div class="dnr-replies">${replies}</div>`}
    </div>`;
}

function dnrMoreCardHTML(p) {
    return `<div class="dnr-card" data-id="${p.id}" data-on-click='[["openDashNewsPost","$num:id"]]'>
        <p class="dnr-card-title${newsTitleClass(p)}">${newsTitleHTML(p)}</p>
        <div class="dnr-card-body"><p class="dnr-card-text">${dnrEsc(p.body)}</p><span class="dnr-card-more" hidden>${t('See more')}</span></div>
        ${p.image_url ? `<img class="dnr-card-img" src="${dnrEsc(p.image_url)}" alt="" loading="lazy">` : ''}
        <div class="dnr-card-meta">${newsViewsHTML(p)}<span><i class="fa-regular fa-thumbs-up"></i> ${countText(p.likes)}</span><span><i class="fa-regular fa-comment"></i> ${countText(p.comments)}</span><span><i class="fa-solid fa-share"></i> ${countText(p.shares)}</span><span class="dnr-card-date">${dnrEsc(p.time_ago)}</span></div>
        ${(p.top_comments || []).map(c => `<div class="dnr-card-comment"><b>${dnrEsc(c.user)}</b><p>${dnrEsc(c.body)}</p></div>`).join('')}
    </div>`;
}

// "See more" ends a card whose text is cut off by the 3-line clamp (hidden when the whole text fits). The card itself opens the post.
function dnrMarkTruncated() {
    document.querySelectorAll('#dashNewsBody .dnr-card-text').forEach(p => {
        const more = p.nextElementSibling;
        if (more) more.hidden = !(p.scrollHeight > p.clientHeight + 1);
    });
}
window.addEventListener('resize', dnrMarkTruncated);

function dnrSetViewMore(hasMore) {
    const btn = document.getElementById('dnrViewMore');
    if (btn) btn.style.display = hasMore ? 'block' : 'none';
}

async function dnrLoadComments(id) {
    const res = await fetch(`/feed/post/${id}/comments?limit=${dnr.pageSize}&offset=${dnr.offset}`, { cache: 'no-store' });
    const data = await res.json();
    if (dnr.postId !== id) return;                                   // another post was opened meanwhile
    const list = document.getElementById('dnrCommentList');
    // a comment posted by the reader is already on top: do not list it a second time when its page arrives
    const fresh = data.comments.filter(c => !list.querySelector(`.dnr-comment[data-cid="${c.id}"]`));
    list.insertAdjacentHTML('beforeend', fresh.map(c => dnrCommentHTML(c, false)).join(''));
    dnr.offset += data.comments.length;
    dnr.total = data.total;
    dnrSetViewMore(data.has_more);
    const empty = document.getElementById('dnrNoComments');
    if (empty) empty.style.display = dnr.total ? 'none' : 'block';
}

function dashNewsMoreComments(id) { return dnrLoadComments(id); }

// Search (by title, like the News Center on phones): matching posts replace the opened post; clearing the box brings it back.
function dashNewsSearch(q) {
    const wrap = document.getElementById('dnrPostWrap'), results = document.getElementById('dnrResults');
    if (!wrap || !results) return;                                   // the post is still loading
    const needle = (q || '').trim().toLowerCase();
    if (!needle) { results.hidden = true; wrap.hidden = false; return; }
    const hits = dnr.posts.filter(p => p.title.toLowerCase().includes(needle));
    results.innerHTML = hits.length ? hits.map(dnrMoreCardHTML).join('') : '<p class="dnr-empty">' + t('No posts found') + '</p>';
    wrap.hidden = true; results.hidden = false;
    dnrMarkTruncated();
    document.getElementById('dashNewsBody').scrollTop = 0;
}

async function openDashNewsPost(id) {
    if (typeof pinDashNews === 'function') pinDashNews(id);
    const overlay = dnrOverlay();
    overlay.style.display = 'flex';
    document.body.style.overflow = 'hidden';
    dnr.postId = id; dnr.offset = 0; dnr.total = 0;
    const searchBox = document.getElementById('dnrSearch'); if (searchBox) searchBox.value = '';   // opening a post leaves the search
    const body = document.getElementById('dashNewsBody');
    body.innerHTML = '<div class="dash-news-modal-loading">' + t('Loading...') + '</div>';
    body.scrollTop = 0;
    let data, others = [];
    try {
        const [res, resAll] = await Promise.all([fetch('/feed/post/' + id), fetch('/feed/latest?limit=50&top_comments=2', { cache: 'no-store' })]);
        data = await res.json();
        dnr.posts = await resAll.json();
        others = dnr.posts.filter(p => p.id !== id);
    } catch (e) { body.innerHTML = '<div class="dash-news-modal-loading">' + t('Could not load the post.') + '</div>'; return; }
    if (dnr.postId !== id) return;
    const commentCount = (data.comments || []).length;
    body.innerHTML = `<div id="dnrPostWrap"><article class="dnr-post">
        <h2 id="dashNewsTitle"></h2>
        <p class="dash-news-modal-text">${dnrEsc(data.body)}</p>
        ${data.image_url ? `<img class="dash-news-modal-img" src="${dnrEsc(data.image_url)}" alt="">` : ''}
        <div class="dash-news-stats">
            ${newsViewsHTML(data)}
            <button type="button" id="dnrLikeBtn" class="dnr-like${data.liked ? ' is-liked' : ''}" data-id="${id}" data-on-click='[["dashNewsLike","$num:id"]]'>
                <i class="${data.liked ? 'fa-solid' : 'fa-regular'} fa-thumbs-up"></i> <span id="dnrLikeCount">${countText(data.likes)}</span>
            </button>
            <span><i class="fa-regular fa-comment"></i> <span id="dnrCommentCount">${commentCount}</span></span>
            <button type="button" id="dnrShareBtn" class="dnr-like" data-id="${id}" data-on-click='[["dashNewsShare","$num:id"]]'>
                <i class="fa-solid fa-share"></i> <span id="dnrShareCount">${countText(data.shares)}</span>
            </button>
        </div>
        <div class="dnr-comments">
            <h3>${t('Comments')}</h3>
            <div class="dnr-comment-row">
                <input type="text" id="dnrCommentInput" class="dnr-comment-input" data-id="${id}" maxlength="1000" placeholder="${t('Write a comment...')}"
                    data-on-keydown='[["!ifKey","Enter","dashNewsSubmitComment","$num:id"]]'>
                <button type="button" class="dnr-comment-send" data-id="${id}" aria-label="${t('Send comment')}" data-on-click='[["dashNewsSubmitComment","$num:id"]]'>→</button>
            </div>
            <p id="dnrNoComments" class="dnr-empty" style="display:none">${t('No comments yet. Be the first.')}</p>
            <div id="dnrCommentList"></div>
            <button type="button" id="dnrViewMore" class="dnr-view-more" style="display:none" data-id="${id}" data-on-click='[["dashNewsMoreComments","$num:id"]]'>${t('View more comments')}</button>
        </div>
    </article>
    ${others.length ? `<section class="dnr-more"><h3>${t('More news')}</h3>${others.map(dnrMoreCardHTML).join('')}</section>` : ''}</div><div id="dnrResults" hidden></div>`;
    dnrMarkTruncated();
    setNewsTitle(document.getElementById('dashNewsTitle'), data);   // the title scrolls with the post (it is the first thing in the body)
    try { await dnrLoadComments(id); } catch (e) { /* comments stay empty; the post itself is shown */ }
}

async function dashNewsShare(id) {
    const shares = await newsSharePost(id, document.getElementById('dashNewsTitle').textContent, document.getElementById('dnrShareBtn'));
    const el = document.getElementById('dnrShareCount');
    if (shares !== null && el && dnr.postId === id) el.textContent = shares;
}

async function dashNewsLike(id) {
    let res;
    try { res = await fetch('/feed/like/' + id, { method: 'POST' }); } catch (e) { return; }
    if (!res.ok) return;
    const d = await res.json();
    const btn = document.getElementById('dnrLikeBtn');
    if (!btn || dnr.postId !== id) return;
    btn.classList.toggle('is-liked', d.liked);
    const icon = btn.querySelector('i');
    icon.classList.toggle('fa-solid', d.liked); icon.classList.toggle('fa-regular', !d.liked);
    document.getElementById('dnrLikeCount').textContent = d.likes;
}

// Reply box under any comment (a reply to a reply stays in the thread of its top-level comment)
function dashNewsReply(cid) {
    const item = document.querySelector(`.dnr-comment[data-cid="${cid}"]`);
    if (!item) return;
    const slot = item.querySelector(':scope > .dnr-reply-slot');
    if (slot.firstElementChild) { slot.innerHTML = ''; return; }
    slot.innerHTML = `<div class="dnr-comment-row">
        <input type="text" class="dnr-comment-input" data-id="${cid}" maxlength="1000" placeholder="${t('Write a reply...')}"
            data-on-keydown='[["!ifKey","Enter","dashNewsSendReply","$num:id"]]'>
        <button type="button" class="dnr-comment-send" data-id="${cid}" aria-label="${t('Send reply')}" data-on-click='[["dashNewsSendReply","$num:id"]]'>→</button>
    </div>`;
    slot.querySelector('input').focus();
}

async function dashNewsSendReply(cid) {
    const item = document.querySelector(`.dnr-comment[data-cid="${cid}"]`);
    if (!item) return;
    const input = item.querySelector(':scope > .dnr-reply-slot input');
    const text = (input && input.value || '').trim();
    if (!text) return;
    input.disabled = true;
    let ok = false;
    try {
        const res = await fetch('/feed/comment/' + dnr.postId, {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ body: text, parent_id: cid }),
        });
        if (!res.ok) return;
        const c = await res.json();
        const root = item.classList.contains('is-reply') ? item.closest('.dnr-comment:not(.is-reply)') : item;
        root.querySelector(':scope > .dnr-replies').insertAdjacentHTML('beforeend',
            dnrCommentHTML(Object.assign({ likes: 0, liked: false }, c), true));
        item.querySelector(':scope > .dnr-reply-slot').innerHTML = '';
        const counter = document.getElementById('dnrCommentCount');
        incrementCounter(counter);
        ok = true;
    } finally { if (!ok && input.isConnected) { input.disabled = false; input.focus(); } }
}

async function dashNewsCommentLike(cid) {
    let res;
    try { res = await fetch('/feed/comment-like/' + cid, { method: 'POST' }); } catch (e) { return; }
    if (!res.ok) return;
    const d = await res.json();
    const btn = document.querySelector(`.dnr-clike[data-id="${cid}"]`);
    if (!btn) return;
    btn.classList.toggle('is-liked', d.liked);
    const icon = btn.querySelector('i');
    icon.classList.toggle('fa-solid', d.liked); icon.classList.toggle('fa-regular', !d.liked);
    btn.querySelector('span').textContent = d.likes;
}

async function dashNewsSubmitComment(id) {
    const input = document.getElementById('dnrCommentInput');
    const text = (input.value || '').trim();
    if (!text) return;
    input.disabled = true;
    try {
        const res = await fetch('/feed/comment/' + id, {
            method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ body: text }),
        });
        if (!res.ok) return;
        const c = await res.json();
        if (dnr.postId !== id) return;
        input.value = '';
        // the new comment has no likes yet, so it would sort last: show it on top right away
        document.getElementById('dnrCommentList').insertAdjacentHTML('afterbegin', dnrCommentHTML(Object.assign({ likes: 0, liked: false, replies: [] }, c), false));
        const counter = document.getElementById('dnrCommentCount');
        incrementCounter(counter);
        const empty = document.getElementById('dnrNoComments');
        if (empty) empty.style.display = 'none';
    } finally { input.disabled = false; input.focus(); }
}

// A shared link (/dashboard?news=<id>) opens that post straight away
document.addEventListener('DOMContentLoaded', function () {
    const id = parseInt(new URLSearchParams(window.location.search).get('news'), 10);
    if (id) openDashNews(id);
});
