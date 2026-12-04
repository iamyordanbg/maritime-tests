// app/static/js/radar-bg.js
// Landing page: animated marine radar filling the section (its rings and the sweep flow on into the section below on wide screens); the phone preview covers its left half on wide screens (canvas[data-radar]). A sweep rotates around the centre;
// ships are drawn only while the beam passes over them and then fade; their speed and vector length differ per ship; at most 2 temporary info boxes (name, type, route, size, draft, power, speed) appear for random ships. Decorative only:
// the animation stops while the section is off screen or the tab is hidden, and is a still picture with "reduce motion".

(function () {
    const canvas = document.querySelector('canvas[data-radar]');
    if (!canvas) return;
    const ctx = canvas.getContext('2d');
    const GREEN = '95,217,138';
    const RANGE_NM = 12;                 // видим обхват (морски мили)
    const SHIPS = 12;                  // radar blips on screen (fewer = calmer)
    const KN_TO_NM_MS = 0.00003;         // on-screen NM per ms per knot
    const MAX_LABELS = 2, LABEL_MIN_MS = 6500, LABEL_MAX_MS = 9500;
    const SWEEP_SPEED = 0.0016;          // rad/ms
    const FADE_MS = 3800;
    const reduceMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches;

    let W = 0, H = 0, Hp = 0, O = 0, U = 0, dpr = 1, ang = 0, last = performance.now(), running = false, visible = true;
    const ships = [], labels = [];
    let nextLabel = 0;

    function makeShip(edge) {
        const a = Math.random() * Math.PI * 2;
        const r = edge ? RANGE_NM : 2 + Math.random() * 10;
        const info = window.RadarShips.profile();
        return {
            x: Math.cos(a) * r, y: Math.sin(a) * r,
            hd: edge ? a + Math.PI + (Math.random() - 0.5) : Math.random() * Math.PI * 2,
            info, sp: info.kn * KN_TO_NM_MS,                 // speed follows the ship's own knots (slow visual scale)
            vec: info.kn * 3.4 * (0.75 + Math.random() * 0.5),   // vector length differs per ship
            big: Math.random() < 0.4, seen: -1e9, hist: [], label: false, dead: false,
        };
    }

    // Geometry of the disc: it belongs to the radar section (height Hp, below the fixed header). On wide screens its lower rim reaches into the section below,
    // so the canvas is made tall enough for the rings and the sweep to flow on over the lighthouse photo; on a narrow screen it ends with the radar section.
    function geometry() {
        const wide = W >= 900;
        return { wide, cx: wide ? W / 2 : W * 0.7, cy: wide ? Hp / 2 : Hp * 0.38, R: wide ? Math.max(Hp * 0.6, W / 2) : Hp * 0.4 };
    }
    function resize() {
        dpr = Math.min(window.devicePixelRatio || 1, 2);
        const sec = document.getElementById('radar'), flow = canvas.parentElement;
        W = canvas.clientWidth;
        // The canvas starts UP px above the radar section (over the bottom of "How it works"); O = distance from the canvas top to the disc's origin (the radar section below the header)
        U = parseFloat(getComputedStyle(flow).getPropertyValue('--up')) || 0;
        const hdr = parseFloat(getComputedStyle(flow).getPropertyValue('--hdr')) || 0;
        O = hdr + U;
        Hp = sec.offsetHeight - hdr;
        const g = geometry(), maxH = flow.offsetHeight - hdr;
        H = Math.ceil(Math.min(maxH, g.wide ? Math.max(Hp, g.cy + g.R + 2) : Hp));
        canvas.style.height = (O + H) + 'px';
        canvas.width = W * dpr; canvas.height = (O + H) * dpr;
        ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
    }

    function frame(t, dt) {
        // Радарът запълва екрана (кръгът излиза извън горния и долния ръб); телефонът е върху лявата му половина.
        // Тесен екран: центърът е вдясно и по-високо, телефонът се издава отляво.
        const { wide, cx, cy, R } = geometry();
        ctx.clearRect(0, 0, W, O + H);
        ctx.save(); ctx.translate(0, O);
        // the dark disc goes on below the radar section too; the fade at the end of frame() melts it, the rings and the sweep into the photo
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

        ctx.save(); ctx.beginPath(); ctx.rect(0, 0, W, Hp); ctx.clip();      // ships and info boxes stay inside the radar section
        ships.forEach((s, idx) => {
            s.x += Math.cos(s.hd) * s.sp * dt; s.y += Math.sin(s.hd) * s.sp * dt;
            if (Math.hypot(s.x, s.y) > RANGE_NM + 0.5) { s.dead = true; ships[idx] = makeShip(true); return; }
            if (s.label) s.seen = t;                 // a ship with an info box stays lit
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
        updateLabels(t, dt, cx, cy, R, wide);
        ctx.restore();
        if (H > Hp) {      // below the radar section the disc, the rings and the sweep fade out gradually into the photo
            const g = ctx.createLinearGradient(0, Hp, 0, H);
            g.addColorStop(0, 'rgba(0,0,0,0)'); g.addColorStop(0.5, 'rgba(0,0,0,0.45)'); g.addColorStop(1, 'rgba(0,0,0,1)');
            ctx.save(); ctx.globalCompositeOperation = 'destination-out'; ctx.fillStyle = g; ctx.fillRect(0, Hp, W, H - Hp); ctx.restore();
        }
        ctx.restore();
        if (U > 0) {      // above the radar section the rings fade out gradually into "How it works"
            const g2 = ctx.createLinearGradient(0, 0, 0, U);
            g2.addColorStop(0, 'rgba(0,0,0,1)'); g2.addColorStop(1, 'rgba(0,0,0,0)');
            ctx.save(); ctx.globalCompositeOperation = 'destination-out'; ctx.fillStyle = g2; ctx.fillRect(0, 0, W, U); ctx.restore();
            const g3 = ctx.createLinearGradient(0, 0, 0, U);      // the photo above darkens down to the radar section's colour, so there is no hard edge
            g3.addColorStop(0, 'rgba(4,10,20,0)'); g3.addColorStop(0.6, 'rgba(4,10,20,0.5)'); g3.addColorStop(1, 'rgba(4,10,20,1)');
            ctx.save(); ctx.globalCompositeOperation = 'destination-over'; ctx.fillStyle = g3; ctx.fillRect(0, 0, W, U); ctx.restore();
        }
    }

    // Info boxes: at most MAX_LABELS at once, temporary, for randomly chosen ships on the visible part of the radar.
    function shipXY(s, cx, cy, R) { return [cx + s.x / RANGE_NM * R, cy + s.y / RANGE_NM * R]; }
    function updateLabels(t, dt, cx, cy, R, wide) {
        for (let i = labels.length - 1; i >= 0; i--) {
            const l = labels[i];
            if (l.ship.dead || t - l.start > l.life) { l.ship.label = false; labels.splice(i, 1); }
        }
        if (dt > 0 && labels.length < MAX_LABELS && t >= nextLabel) {
            const minX = wide ? W * 0.52 : 40, minY = wide ? 40 : Hp * 0.62, maxY = wide ? Hp - 40 : Hp * 0.8, free = ships.filter(s => {
                const p = shipXY(s, cx, cy, R);
                if (s.label || p[0] <= minX || p[0] >= W - 30 || p[1] <= minY || p[1] >= maxY) return false;
                return labels.every(l => { const q = shipXY(l.ship, cx, cy, R); return Math.hypot(q[0] - p[0], q[1] - p[1]) > 260; });   // keep boxes apart
            });
            if (free.length) {
                const s = free[Math.floor(Math.random() * free.length)];
                s.label = true; s.seen = t;
                labels.push({ ship: s, start: t, life: LABEL_MIN_MS + Math.random() * (LABEL_MAX_MS - LABEL_MIN_MS), ph: Math.random() * 6 });
                nextLabel = t + 1500 + Math.random() * 2500;
            } else nextLabel = t + 800;
        }
        labels.forEach(l => drawLabel(l, t, cx, cy, R));
    }
    function drawLabel(l, t, cx, cy, R) {
        const s = l.ship, i = s.info, age = t - l.start;
        const al = Math.min(1, age / 500, (l.life - age) / 600);
        if (al <= 0) return;
        const kn = (i.kn + 0.25 * Math.sin(t / 900 + l.ph)).toFixed(1);
        const lines = [i.name, i.type, i.from + ' > ' + i.to, 'LOA ' + i.loa + ' m  BEAM ' + i.beam + ' m',
            'DRAFT ' + i.draft + ' m  ' + i.kw.toLocaleString('en-US') + ' kW', 'SOG ' + kn + ' kn  HDG ' + String(Math.round(((s.hd * 180 / Math.PI) + 90 + 360) % 360)).padStart(3, '0')];
        const fs = Math.max(11, Math.min(14, W / 130)), lh = fs * 1.3, pad = fs * 0.7;
        ctx.font = `${fs}px ui-monospace, Menlo, Consolas, monospace`;
        const w = Math.max(...lines.map(x => ctx.measureText(x).width)) + pad * 2, h = lines.length * lh + pad * 2 - lh * 0.2;
        const p = shipXY(s, cx, cy, R), px = p[0], py = p[1];
        let bx = px + 24, by = py - h - 18;
        if (bx + w > W - 8) bx = px - 24 - w;
        if (by < 6) by = py + 18;
        if (by + h > Hp - 6) by = Hp - 6 - h;
        const ex = Math.min(Math.max(px, bx), bx + w), ey = Math.min(Math.max(py, by), by + h);
        ctx.save(); ctx.globalAlpha = al;
        ctx.strokeStyle = `rgba(${GREEN},0.8)`; ctx.lineWidth = 1;
        ctx.beginPath(); ctx.arc(px, py, 9, 0, 7); ctx.moveTo(px, py); ctx.lineTo(ex, ey); ctx.stroke();
        ctx.fillStyle = 'rgba(3,18,9,0.82)'; ctx.fillRect(bx, by, w, h); ctx.strokeRect(bx + 0.5, by + 0.5, w, h);
        ctx.textBaseline = 'top';
        lines.forEach((x, k) => { ctx.fillStyle = k === 0 ? 'rgb(190,255,205)' : `rgba(${GREEN},1)`; ctx.fillText(x, bx + pad, by + pad + k * lh); });
        ctx.restore();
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
        // one still info box for the picture
        const { wide, cx: cx0, cy: cy0, R: R0 } = geometry();
        const c = ships.find(s => { const p = shipXY(s, cx0, cy0, R0); return p[0] > (wide ? W * 0.52 : 40) && p[0] < W - 30 && p[1] > (wide ? 40 : Hp * 0.62) && p[1] < (wide ? Hp - 40 : Hp * 0.8); });
        if (c) { c.label = true; labels.push({ ship: c, start: performance.now() - 1000, life: 1e12, ph: 0 }); frame(performance.now(), 0); }
    } else {
        start();
    }
})();
