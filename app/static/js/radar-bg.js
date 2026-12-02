// app/static/js/radar-bg.js
// Landing page: animated marine radar filling the section; the phone preview covers its left half on wide screens (canvas[data-radar]). A sweep rotates around the centre;
// ships are drawn only while the beam passes over them and then fade, their speed vectors differ in length. Decorative only:
// the animation stops while the section is off screen or the tab is hidden, and is a still picture with "reduce motion".

(function () {
    const canvas = document.querySelector('canvas[data-radar]');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const GREEN = '95,217,138';
    const RANGE_NM = 12;                 // видим обхват (морски мили)
    const SHIPS = 22;
    const SWEEP_SPEED = 0.0016;          // rad/ms
    const FADE_MS = 3800;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let W = 0, H = 0, dpr = 1, ang = 0, last = performance.now(), running = false, visible = true;
    const ships = [];

    function makeShip(edge) {
        const a = Math.random() * Math.PI * 2;
        const r = edge ? RANGE_NM : 2 + Math.random() * 10;
        return {
            x: Math.cos(a) * r, y: Math.sin(a) * r,
            hd: edge ? a + Math.PI + (Math.random() - 0.5) : Math.random() * Math.PI * 2,
            sp: 0.00012 + Math.random() * 0.00048,        // NM/ms — slow, different per ship
            vec: 8 + Math.random() * 62,       // vector length (px) — different for every ship
            big: Math.random() < 0.4, seen: -1e9, hist: [],
        };
    }

    function resize() {
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        W = canvas.clientWidth; H = canvas.clientHeight;
        canvas.width = W * dpr; canvas.height = H * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function frame(t, dt) {
        // Радарът запълва екрана (кръгът излиза извън горния и долния ръб); телефонът е върху лявата му половина.
        // Тесен екран: центърът е вдясно и по-високо, телефонът се издава отляво.
        const wide = W >= 900;
        const cx = wide ? W / 2 : W * 0.7, cy = wide ? H / 2 : H * 0.38, R = wide ? Math.max(H * 0.6, W / 2) : H * 0.4;
        ctx.clearRect(0, 0, W, H);
        ctx.fillStyle = '#06110a'; ctx.beginPath(); ctx.arc(cx, cy, R, 0, 7); ctx.fill();
        ctx.strokeStyle = `rgba(${GREEN},0.32)`; ctx.lineWidth = 1;
        for (let k = 1; k <= 6; k++) { ctx.beginPath(); ctx.arc(cx, cy, R * k / 6, 0, 7); ctx.stroke(); }
        ctx.beginPath(); ctx.moveTo(cx - R, cy); ctx.lineTo(cx + R, cy); ctx.moveTo(cx, cy - R); ctx.lineTo(cx, cy + R); ctx.stroke();
        for (let d = 0; d < 360; d += 10) {
            const a = (d - 90) * Math.PI / 180, l = d % 30 === 0 ? 12 : 6;
            ctx.beginPath(); ctx.moveTo(cx + Math.cos(a) * R, cy + Math.sin(a) * R);
            ctx.lineTo(cx + Math.cos(a) * (R - l), cy + Math.sin(a) * (R - l)); ctx.stroke();
        }
        const sw = ang - Math.PI / 2;
        for (let i = 0; i < 60; i++) {
            ctx.fillStyle = `rgba(${GREEN},${(0.22 * (1 - i / 60)).toFixed(3)})`;
            ctx.beginPath(); ctx.moveTo(cx, cy); ctx.arc(cx, cy, R, sw - (i + 1) * 0.016, sw - i * 0.016); ctx.closePath(); ctx.fill();
        }
        ctx.strokeStyle = 'rgba(160,255,190,0.9)'; ctx.lineWidth = 1.5;
        ctx.beginPath(); ctx.moveTo(cx, cy); ctx.lineTo(cx + Math.cos(sw) * R, cy + Math.sin(sw) * R); ctx.stroke();

        ships.forEach((s, idx) => {
            s.x += Math.cos(s.hd) * s.sp * dt; s.y += Math.sin(s.hd) * s.sp * dt;
            if (Math.hypot(s.x, s.y) > RANGE_NM + 0.5) { ships[idx] = makeShip(true); return; }
            const sa = Math.atan2(s.y, s.x);
            const diff = ((sw - sa) % (Math.PI * 2) + Math.PI * 2) % (Math.PI * 2);
            if (diff < 0.045) { s.seen = t; s.hist.push([s.x, s.y, t]); if (s.hist.length > 6) s.hist.shift(); }
            const age = (t - s.seen) / FADE_MS;
            if (age > 1) return;
            const al = 1 - age, px = cx + s.x / RANGE_NM * R, py = cy + s.y / RANGE_NM * R;
            s.hist.forEach(h => {
                ctx.fillStyle = `rgba(${GREEN},${(Math.max(0, 1 - (t - h[2]) / 6000) * 0.5).toFixed(2)})`;
                ctx.beginPath(); ctx.arc(cx + h[0] / RANGE_NM * R, cy + h[1] / RANGE_NM * R, 1.8, 0, 7); ctx.fill();
            });
            ctx.fillStyle = `rgba(190,255,205,${al.toFixed(2)})`;
            ctx.beginPath(); ctx.arc(px, py, s.big ? 4.5 : 3, 0, 7); ctx.fill();
            const vl = s.vec;      // дължината на вектора е различна за всеки кораб
            ctx.strokeStyle = `rgba(${GREEN},${(al * 0.8).toFixed(2)})`; ctx.lineWidth = 1;
            ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(px + Math.cos(s.hd) * vl, py + Math.sin(s.hd) * vl); ctx.stroke();
        });
    }

    function loop(t) {
        if (!running) return;
        const dt = Math.min(t - last, 60); last = t;
        ang = (ang + dt * SWEEP_SPEED) % (Math.PI * 2);
        frame(t, dt);
        requestAnimationFrame(loop);
    }
    function start() { if (running || reduceMotion || !visible || document.hidden) return; running = true; last = performance.now(); requestAnimationFrame(loop); }
    function stop() { running = false; }

    resize();
    for (let i = 0; i < SHIPS; i++) ships.push(makeShip(false));
    window.addEventListener('resize', () => { resize(); if (!running) frame(performance.now(), 0); });
    document.addEventListener('visibilitychange', () => (document.hidden ? stop() : start()));
    if ('IntersectionObserver' in window) {
        new IntersectionObserver(entries => { visible = entries[0].isIntersecting; visible ? start() : stop(); }, { rootMargin: '100px' }).observe(canvas);
    }
    if (reduceMotion) {      // неподвижна картина: няколко кораба, лъчът в едно положение
        ang = Math.PI * 1.2; ships.forEach(s => { s.seen = performance.now(); });
        frame(performance.now(), 0);
    } else {
        start();
    }
})();
