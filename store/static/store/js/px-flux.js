/*
 * PATREOAIX "AI face" animation for the sign-in pages (and the brand GIF).
 * A gold particle face that slowly turns, fed by flowing wave ribbons of data points,
 * with a drifting network of nodes around it. Canvas only, no libraries.
 *
 *   pxFlux(canvas)                         → runs by itself (pauses when hidden, still frame with reduced motion)
 *   pxFlux(canvas, { manual: true })       → returns { draw(tSeconds) } for frame-by-frame recording
 */
(function () {
    'use strict';
    var GOLD = [240, 185, 11], TEAL = [61, 214, 198], WHITE = [255, 244, 214];

    function rnd(seed) {                         // small deterministic PRNG: the same face every load
        return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; };
    }
    function g(x, y, cx, cy, sx, sy) { var dx = (x - cx) / sx, dy = (y - cy) / sy; return Math.exp(-(dx * dx + dy * dy)); }

    // face as a height field: half-width of the head per row, depth bumps for the features,
    // then each point is shaded from its surface normal so the features read in the dots
    function halfW(y) {
        if (y < -0.55) return 0.74 * Math.sqrt(Math.max(0, 1 - Math.pow((y + 0.55) / 0.75, 2)));  // crown
        if (y < 0.25) return 0.74 + 0.04 * Math.sin((y + 0.55) / 0.8 * Math.PI);                    // temples → cheeks
        var k = (y - 0.25) / 0.95; return Math.max(0, 0.76 - 0.50 * k * k - 0.10 * k);              // jaw → chin
    }
    function depth(x, y) {
        var w = halfW(y); if (w <= 0.02 || Math.abs(x) >= w) return null;
        var z = Math.sqrt(1 - Math.pow(x / w, 2)) * 0.62;
        z += 0.20 * g(x, y, 0, 0.14, 0.06, 0.26) * Math.min(1, Math.max(0, (y + 0.15) / 0.35));   // nose bridge → tip
        z += 0.10 * g(x, y, 0, 0.36, 0.09, 0.06);                                                  // nose tip
        z -= 0.03 * g(x, y, -0.07, 0.42, 0.03, 0.02) + 0.03 * g(x, y, 0.07, 0.42, 0.03, 0.02);     // nostrils
        z -= 0.13 * g(x, y, -0.27, -0.03, 0.13, 0.075) + 0.13 * g(x, y, 0.27, -0.03, 0.13, 0.075); // eye sockets
        z += 0.035 * g(x, y, -0.27, -0.02, 0.06, 0.035) + 0.035 * g(x, y, 0.27, -0.02, 0.06, 0.035); // eyeballs
        z += 0.07 * g(x, y, -0.27, -0.17, 0.17, 0.04) + 0.07 * g(x, y, 0.27, -0.17, 0.17, 0.04);   // brow ridge
        z += 0.06 * g(x, y, -0.38, 0.20, 0.12, 0.10) + 0.06 * g(x, y, 0.38, 0.20, 0.12, 0.10);     // cheekbones
        z += 0.06 * g(x, y, 0, 0.55, 0.17, 0.045) + 0.05 * g(x, y, 0, 0.63, 0.13, 0.04);           // lips
        z -= 0.035 * g(x, y, 0, 0.59, 0.16, 0.011);                                                // mouth line
        z -= 0.03 * g(x, y, 0, 0.47, 0.035, 0.04);                                                 // philtrum
        z += 0.07 * g(x, y, 0, 0.88, 0.15, 0.09);                                                  // chin
        return z;
    }
    function buildFace(n) {
        var r = rnd(7), pts = [], L = [-0.45, -0.55, 0.70], e = 0.01;
        var ll = Math.hypot(L[0], L[1], L[2]); L = [L[0] / ll, L[1] / ll, L[2] / ll];
        while (pts.length < n) {
            var x = r() * 1.7 - 0.85, y = r() * 2.4 - 1.3, z = depth(x, y);
            if (z === null) continue;
            var zx = depth(x + e, y), zy = depth(x, y + e);
            var dx = zx === null ? -0.5 : (zx - z) / e, dy = zy === null ? 0 : (zy - z) / e;
            var nl = Math.hypot(dx, dy, 1), sh = (-dx * L[0] - dy * L[1] + L[2]) / nl;   // lambert
            var eye = g(x, y, -0.27, -0.02, 0.045, 0.03) + g(x, y, 0.27, -0.02, 0.045, 0.03);
            pts.push({ x: x, y: y * 0.95, z: z, b: Math.max(0.05, sh) * 1.1 + eye * 0.5, tw: r() * 6.28 });
            if (r() < 0.18) pts.push({ x: x, y: y * 0.95, z: -z * 0.6, b: 0.15, tw: r() * 6.28 });   // back of the head, for the turn
        }
        return pts;
    }

    function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t | 0, a[1] + (b[1] - a[1]) * t | 0, a[2] + (b[2] - a[2]) * t | 0]; }
    function col(c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + a.toFixed(3) + ')'; }

    window.pxFlux = function (cv, opts) {
        opts = opts || {};
        var ctx = cv.getContext('2d'), W = 0, H = 0, dpr = 1, face = null, nodes = [], r = rnd(11);
        var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

        function size() {
            dpr = opts.dpr || Math.min(window.devicePixelRatio || 1, 2);
            W = cv.clientWidth || cv.width; H = cv.clientHeight || cv.height;
            cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr);
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            var small = W < 520;
            face = buildFace(small ? 4500 : 7000);
            nodes = [];
            for (var i = 0; i < (small ? 26 : 42); i++) nodes.push({ x: r() * W, y: r() * H, vx: (r() - 0.5) * 12, vy: (r() - 0.5) * 12 });
        }

        function draw(t) {
            ctx.clearRect(0, 0, W, H);
            var cx = W * (W < 520 ? 0.62 : 0.64), cy = H * 0.5, S = Math.min(H * 0.31, W * 0.26);
            var yaw = -0.50 + Math.sin(t * 0.35) * 0.30, pitch = Math.sin(t * 0.23) * 0.08;
            var cyw = Math.cos(yaw), syw = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);

            // glow behind the face
            var gr = ctx.createRadialGradient(cx, cy, 0, cx, cy, S * 1.6);
            gr.addColorStop(0, 'rgba(240,185,11,0.16)'); gr.addColorStop(1, 'rgba(240,185,11,0)');
            ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);

            // wave ribbons: rows of dots flowing from the left into the head
            ctx.globalCompositeOperation = 'lighter';
            var rows = W < 520 ? 16 : 24, step = W < 520 ? 7 : 6;
            for (var k = 0; k < rows; k++) {
                var base = cy + (k - rows / 2) * (S * 0.055), ph = k * 0.45;
                for (var x = 0; x < cx - S * 0.25; x += step) {
                    var p = x / (cx - S * 0.25);                                // 0 at the edge → 1 at the head
                    var amp = S * (0.30 - 0.22 * p);
                    var y = base * (1 - p * 0.35) + cy * p * 0.35
                        + Math.sin(x * 0.012 + t * 1.3 + ph) * amp * 0.55
                        + Math.sin(x * 0.027 - t * 0.9 + ph * 1.7) * amp * 0.25;
                    var a = 0.10 + 0.55 * p * p;
                    var c = mix(TEAL, GOLD, p);
                    ctx.fillStyle = col(c, a);
                    ctx.fillRect(x, y, 1.6, 1.6);
                }
            }

            // network: drifting nodes, joined when close
            for (var i = 0; i < nodes.length; i++) {
                var n = nodes[i];
                n.px = (n.x + n.vx * t) % W; if (n.px < 0) n.px += W;
                n.py = (n.y + n.vy * t) % H; if (n.py < 0) n.py += H;
            }
            ctx.lineWidth = 0.6;
            for (i = 0; i < nodes.length; i++) for (var j = i + 1; j < nodes.length; j++) {
                var dx = nodes[i].px - nodes[j].px, dy = nodes[i].py - nodes[j].py, d2 = dx * dx + dy * dy, lim = (W < 520 ? 90 : 120);
                if (d2 < lim * lim) {
                    ctx.strokeStyle = col(TEAL, 0.22 * (1 - Math.sqrt(d2) / lim));
                    ctx.beginPath(); ctx.moveTo(nodes[i].px, nodes[i].py); ctx.lineTo(nodes[j].px, nodes[j].py); ctx.stroke();
                }
            }
            for (i = 0; i < nodes.length; i++) { ctx.fillStyle = col(TEAL, 0.7); ctx.fillRect(nodes[i].px - 1, nodes[i].py - 1, 2, 2); }

            // the face: rotate, project, brightness from depth and features; a scan band sweeps across it
            var scan = ((t * 0.25) % 1.4) - 0.2;
            for (i = 0; i < face.length; i++) {
                var q = face[i];
                var x1 = q.x * cyw + q.z * syw, z1 = -q.x * syw + q.z * cyw;
                var y1 = q.y * cp - z1 * sp, z2 = q.y * sp + z1 * cp;
                if (z2 < -0.25) continue;
                var persp = 1 / (1.9 - z2 * 0.35);
                var px = cx + x1 * S * 1.9 * persp, py = cy + y1 * S * 1.9 * persp;
                var lum = q.b * (0.8 + 0.2 * Math.sin(t * 3 + q.tw));
                var band = Math.exp(-Math.pow((q.y + 0.75) / 1.6 - scan, 2) * 90);
                var c2 = mix(GOLD, WHITE, Math.min(1, lum * 0.5 + band * 0.8));
                ctx.fillStyle = col(c2, Math.min(1, 0.04 + lum * lum * 0.85 + band * 0.45));
                var sz = 0.9 + lum * 1.0;
                ctx.fillRect(px, py, sz, sz);
            }
            ctx.globalCompositeOperation = 'source-over';
        }

        size();
        if (opts.manual) return { draw: draw };
        if (reduced) { draw(2); cv.parentNode.classList.add('px-flux-live'); return {}; }
        var start = performance.now(), raf = 0, lastW = W, live = 0;
        function loop(now) {
            if (cv.clientWidth !== lastW) { lastW = cv.clientWidth; if (lastW) size(); }   // shown, hidden or resized
            if (!document.hidden && lastW) { draw((now - start) / 1000); if (!live) { live = 1; cv.parentNode.classList.add('px-flux-live'); } }
            raf = requestAnimationFrame(loop);
        }
        raf = requestAnimationFrame(loop);
        return { stop: function () { cancelAnimationFrame(raf); } };
    };

    function auto() { [].forEach.call(document.querySelectorAll('canvas[data-px-flux]'), function (c) { if (!c._pxf) c._pxf = window.pxFlux(c); }); }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})();
