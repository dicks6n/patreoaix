/*
 * PATREOAIX landing hero: a gold particle globe (real land outline, 2-degree cells) that turns slowly,
 * with glowing trading hubs, data packets running along arcs between them, wave ribbons of data
 * flowing in from the left and a drifting node network. Canvas only, no libraries.
 *
 *   pxGlobe(canvas)                     → runs by itself (pauses when hidden, still frame with reduced motion)
 *   pxGlobe(canvas, { manual: true })   → returns { draw(tSeconds) } for frame-by-frame recording
 *   options: side ('right' | 'center'), dpr
 */
(function () {
    'use strict';
    var LAND = 'AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAP4AP/AAAAAAAAAAAAAAAAAAAAAAAAf/////+AAAAACAABAAAAAAAAAAAAAI/+f///wAA/AAAAAA0AAAAAAAAAAAwAj4f///wAAIAAAEAAGAAAAAAAAAAAPivwAf//wAAAAADgAP/4AHAAAAAAAD8338AP//gAAAAAEBD///+DAAAABwAAfw3/gH//gAAAAAEDf//////wAAf////5djwH//AAAP/gB//////////8P//////h+H/gAAAf/7///////////Mf//////n8D8AeAA+/P///////////AP/////4A8B4AAAD9/////////////Af/////gHgA4AAAP5///////////PwAHgH///gH0AAAAAH4/////////+CMAABAD///4D+AAAAGCx/////////8A8AAAAA////n/gAAAODj/////////wA4AAAAAf///v/wAAAbn///////////AwAAAAAP/////wAAAD///////////9AAAAAAAH////8YAAAB///////////9AAAAAAAD////8AAAAB///////////4AAAAAAAD////+AAAAB//5f///////wAAAAAAAD////gAAAAPxvwP///////jAAAAAAAD////AAAAAPib////////+CAAAAAAAD///+AAAAAfADf//////+MCAAAAAAAB///8AAAAAOGAP///////mGAAAAAAAA///8AAAAAH+AA///////E8AAAAAAAAf//wAAAAAP/gB///////hAAAAAAAAAP//gAAAAAf/7////////gAAAAAAAAAH/gwAAAAAf////f/////gAAAAAAAAAF+AQAAAAB///+/v/////AAAAAAAAAAC+AAAAAAD////f0n////AAAAAAAAAAAeAQAAAAD////f/D///8gAAAAAAAAAAeEEAAAAD////v/B/z/QAAAAAAAAAAAPMBgAAAD////v+A/h+gAAAAAAAAAAAD8AAAAAD////34AeB/AgAAAAAAAAAAAPAAAAAH////3wAcAfggAAAAAAAAAAADAAAAAD////+AAcAfgAAAAAAAAAAAABBwAAAD////9wAMATAQAAAAAAAAAAAAz/AAAB/////gAKAQAIAAAAAAAAAAAAH/gAAA/////gACAIAIAAAAAAAAAAAAH/8AAAfH///AAAAsGAAAAAAAAAAAAAH/+AAAAB//+AAAAcOAAAAAAAAAAAAAP/+AAAAB//8AAAAc+AAAAAAAAAAAAAP//gAAAD//4AAAAMeggAAAAAAAAAAAP//8AAAB//wAAAAGdg+AAAAAAAAAAAf///AAAA//wAAAACAAPgAAAAAAAAAAP///gAAA//wAAAABwAHwAAAAAAAAAAH///AAAAf/wAAAAAAIDYAAAAAAAAAAH///AAAAf/wAAAAAAAAAAAAAAAAAAAD//+AAAA//wgAAAAABxAAAAAAAAAAAD//+AAAA//wgAAAAAPxgAAAAAAAAAAA//+AAAA//zgAAAAAf/gAAAAAAAAAAAf/8AAAA//DgAAAAAf/gAAAAAAAAAAAf/8AAAAf/DAAAAAD//4AAAAAAAAAAAf/4AAAAf/DAAAAAH//4AAAAAAAAAAAf/AAAAAf+CAAAAAH//8AAAAAAAAAAA//AAAAAP+AAAAAAH//+AAAAAAAAAAA/+AAAAAP8AAAAAAH//+AAAAAAAAAAA/+AAAAAH4AAAAAAD//+AAAAAAAAAAA/8AAAAAHwAAAAAADwf8AAAAAAAAAAA/4AAAAAAAAAAAAACAH4AAAAAAAAAAB/wAAAAAAAAAAAAAAAD4AEAAAAAAAAB/AAAAAAAAAAAAAAAAAAAGAAAAAAAAB+AAAAAAAAAAAAAAAAAQAIAAAAAAAAB8AAAAAAAAAAAAAAAAAQAYAAAAAAAAB4AAAAAAAAAAAAAAAAAAAwAAAAAAAAB4AAAAAAAAAAAAAAAAAAAAAAAAAAAAD4AAAAAAAAAAAAAAAAAAAAAAAAAAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAABwAAAAAAAAAAAAAAAAAAAAAAAAAAAAAYAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAACAAAAAAAAAAAAAAAAAAAAAAAAAAAAAMAAAAAAAAAeAA/////AAAAAAAAAAAAuAAAAAAAAP/+H//////gAAAAAAAAAA+AAAAIf////+////////AAAAAAAH8K/AAAD///////////////gAAAP/+f//+AAAH//////////////8AABn//////AAAP///////////////8AAAf/////4ABw////////////////8AAAP//////wCD////////////////4AAB///////+f//////////////////A/7////////////////////////////////////////////////////////////////////////////////////////';
    var GOLD = [240, 185, 11], TEAL = [61, 214, 198], WHITE = [255, 244, 214];
    var HUBS = [[40.7, -74.0], [51.5, -0.1], [50.1, 8.7], [35.7, 139.7], [22.3, 114.2], [1.35, 103.8], [-33.9, 151.2],
                [-1.3, 36.8], [6.5, 3.4], [-26.2, 28.0], [25.2, 55.3], [19.0, 72.8], [-23.5, -46.6], [41.9, -87.6]];
    var ROUTES = [[0, 1], [1, 2], [1, 10], [10, 11], [11, 5], [5, 4], [4, 3], [3, 6], [0, 12], [8, 1], [7, 10], [9, 7],
                  [13, 0], [2, 3], [12, 8], [5, 6], [7, 11], [0, 3]];

    var land = (function () {
        var raw = atob(LAND), bits = new Uint8Array(raw.length);
        for (var i = 0; i < raw.length; i++) bits[i] = raw.charCodeAt(i);
        return function (lat, lon) {                       // 180 x 90 cells, row 0 = 90N, col 0 = 180W
            var r = Math.min(89, Math.max(0, Math.floor((90 - lat) / 2))), c = Math.min(179, Math.max(0, Math.floor((lon + 180) / 2)));
            var k = r * 180 + c; return (bits[k >> 3] >> (7 - (k & 7))) & 1;
        };
    })();
    function rnd(seed) { return function () { seed = (seed * 16807) % 2147483647; return (seed - 1) / 2147483646; }; }
    function v3(lat, lon) { var a = lat * Math.PI / 180, b = lon * Math.PI / 180; return [Math.cos(a) * Math.sin(b), -Math.sin(a), Math.cos(a) * Math.cos(b)]; }
    function mix(a, b, t) { return [a[0] + (b[0] - a[0]) * t | 0, a[1] + (b[1] - a[1]) * t | 0, a[2] + (b[2] - a[2]) * t | 0]; }
    function col(c, a) { return 'rgba(' + c[0] + ',' + c[1] + ',' + c[2] + ',' + Math.max(0, Math.min(1, a)).toFixed(3) + ')'; }
    function slerp(a, b, u) {
        var d = Math.max(-1, Math.min(1, a[0] * b[0] + a[1] * b[1] + a[2] * b[2])), w = Math.acos(d), s = Math.sin(w) || 1;
        var p = Math.sin((1 - u) * w) / s, q = Math.sin(u * w) / s;
        return [a[0] * p + b[0] * q, a[1] * p + b[1] * q, a[2] * p + b[2] * q];
    }

    window.pxGlobe = function (cv, opts) {
        opts = opts || {};
        var ctx = cv.getContext('2d'), W = 0, H = 0, dots = [], nodes = [], arcs = [], r = rnd(5);
        var reduced = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;

        function size() {
            var dpr = opts.dpr || Math.min(window.devicePixelRatio || 1, 2);
            W = cv.clientWidth || cv.width; H = cv.clientHeight || cv.height;
            cv.width = Math.round(W * dpr); cv.height = Math.round(H * dpr); ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            var small = W < 640, n = small ? 7000 : 12000, g = Math.PI * (3 - Math.sqrt(5));
            dots = [];
            for (var i = 0; i < n; i++) {                       // even points on the sphere (Fibonacci), keep land, a few sea dots
                var y = 1 - (i / (n - 1)) * 2, rad = Math.sqrt(1 - y * y), th = g * i;
                var lat = Math.asin(y) * 180 / Math.PI, lon = ((Math.atan2(Math.sin(th), Math.cos(th)) * 180 / Math.PI) + 540) % 360 - 180;
                if (lat < -60) continue;
                var isLand = land(lat, lon);
                if (!isLand && i % 7) continue;
                dots.push({ p: v3(lat, lon), land: isLand, tw: r() * 6.28 });
            }
            arcs = ROUTES.map(function (rt, k) {
                var a = v3(HUBS[rt[0]][0], HUBS[rt[0]][1]), b = v3(HUBS[rt[1]][0], HUBS[rt[1]][1]), pts = [];
                for (var u = 0; u <= 1.0001; u += 1 / 48) { var s = slerp(a, b, u), h = 1 + 0.22 * Math.sin(Math.PI * u); pts.push([s[0] * h, s[1] * h, s[2] * h]); }
                return { pts: pts, speed: 0.18 + r() * 0.16, off: r() };
            });
            nodes = [];
            for (var j = 0; j < (small ? 22 : 40); j++) nodes.push({ x: r() * W, y: r() * H, vx: (r() - 0.5) * 12, vy: (r() - 0.5) * 12 });
        }

        function draw(t) {
            ctx.clearRect(0, 0, W, H);
            var center = opts.side === 'center' || (opts.side !== 'right' && W < 760);
            var cx = center ? W * 0.5 : W * 0.68, cy = H * 0.5, R = Math.min(H * 0.40, (center ? W * 0.42 : W * 0.27));
            var rot = t * 0.12 + 0.6, tilt = -0.38, cr = Math.cos(rot), sr = Math.sin(rot), ct = Math.cos(tilt), st = Math.sin(tilt);
            function proj(p) {
                var x = p[0] * cr + p[2] * sr, z = -p[0] * sr + p[2] * cr, y = p[1] * ct - z * st, z2 = p[1] * st + z * ct;
                return [cx + x * R, cy + y * R, z2, Math.hypot(x, y)];
            }

            var gr = ctx.createRadialGradient(cx, cy, R * 0.2, cx, cy, R * 1.7);
            gr.addColorStop(0, 'rgba(240,185,11,0.13)'); gr.addColorStop(1, 'rgba(240,185,11,0)');
            ctx.fillStyle = gr; ctx.fillRect(0, 0, W, H);
            ctx.globalCompositeOperation = 'lighter';

            // data ribbons flowing in from the left edge toward the globe
            var rows = W < 640 ? 12 : 20, endX = cx - R * 0.9, step = 6;
            if (endX > 40) for (var k = 0; k < rows; k++) {
                var base = cy + (k - rows / 2) * (R * 0.06), ph = k * 0.5;
                for (var x = 0; x < endX; x += step) {
                    var q = x / endX, amp = R * (0.34 - 0.26 * q);
                    var y = base * (1 - q * 0.4) + cy * q * 0.4 + Math.sin(x * 0.011 + t * 1.2 + ph) * amp * 0.5 + Math.sin(x * 0.026 - t * 0.8 + ph * 1.7) * amp * 0.22;
                    ctx.fillStyle = col(mix(TEAL, GOLD, q), 0.08 + 0.5 * q * q); ctx.fillRect(x, y, 1.5, 1.5);
                }
            }

            // node network
            for (var i = 0; i < nodes.length; i++) { var nd = nodes[i]; nd.px = ((nd.x + nd.vx * t) % W + W) % W; nd.py = ((nd.y + nd.vy * t) % H + H) % H; }
            ctx.lineWidth = 0.6;
            var lim = W < 640 ? 90 : 120;
            for (i = 0; i < nodes.length; i++) for (var j = i + 1; j < nodes.length; j++) {
                var dx = nodes[i].px - nodes[j].px, dy = nodes[i].py - nodes[j].py, d2 = dx * dx + dy * dy;
                if (d2 < lim * lim) { ctx.strokeStyle = col(TEAL, 0.18 * (1 - Math.sqrt(d2) / lim)); ctx.beginPath(); ctx.moveTo(nodes[i].px, nodes[i].py); ctx.lineTo(nodes[j].px, nodes[j].py); ctx.stroke(); }
            }
            for (i = 0; i < nodes.length; i++) { ctx.fillStyle = col(TEAL, 0.6); ctx.fillRect(nodes[i].px - 1, nodes[i].py - 1, 2, 2); }

            // the globe: land in gold, sea as faint dots, lit from the upper left, a scan band sweeping down
            var scan = ((t * 0.18) % 1.5) - 0.25;
            for (i = 0; i < dots.length; i++) {
                var d = dots[i], s = proj(d.p);
                if (s[2] < 0) continue;
                var lit = 0.35 + 0.65 * s[2], rim = Math.pow(1 - s[2], 3) * 0.6;
                var band = Math.exp(-Math.pow((s[1] - (cy - R)) / (2 * R) - scan, 2) * 120);
                if (d.land) {
                    var a = 0.25 + lit * 0.65 + rim + band * 0.5;
                    ctx.fillStyle = col(mix(GOLD, WHITE, Math.min(1, band * 0.8 + lit * 0.25)), a * (0.85 + 0.15 * Math.sin(t * 2.5 + d.tw)));
                    var sz = 1.1 + lit * 0.9; ctx.fillRect(s[0], s[1], sz, sz);
                } else {
                    ctx.fillStyle = col(TEAL, 0.10 + 0.18 * lit + rim * 0.5); ctx.fillRect(s[0], s[1], 1, 1);
                }
            }
            // thin outline of the globe
            ctx.strokeStyle = 'rgba(240,185,11,0.18)'; ctx.lineWidth = 1; ctx.beginPath(); ctx.arc(cx, cy, R, 0, Math.PI * 2); ctx.stroke();

            // trade routes: dotted arcs with a bright packet travelling along each
            for (i = 0; i < arcs.length; i++) {
                var A = arcs[i], head = (t * A.speed + A.off) % 1.6;     // 0..1 travelling, then a short pause
                for (var m = 0; m < A.pts.length; m++) {
                    var u = m / (A.pts.length - 1), sp = proj(A.pts[m]);
                    if (sp[2] < 0 && sp[3] < 1) continue;                  // behind the globe
                    var near = head <= 1 ? Math.exp(-Math.pow((u - head) * 9, 2)) : 0;
                    var tail = head <= 1 && u < head ? 0.25 * Math.exp(-(head - u) * 5) : 0;
                    ctx.fillStyle = col(mix(TEAL, GOLD, u), 0.22 + tail + near * 0.9);
                    var z = 1.2 + near * 2.2; ctx.fillRect(sp[0] - z / 2, sp[1] - z / 2, z, z);
                }
            }
            // hubs: pulsing rings on the visible side
            for (i = 0; i < HUBS.length; i++) {
                var hp = proj(v3(HUBS[i][0], HUBS[i][1]));
                if (hp[2] < 0.05) continue;
                var pulse = ((t * 0.6 + i * 0.37) % 1);
                ctx.fillStyle = col(WHITE, 0.9 * hp[2] + 0.1); ctx.beginPath(); ctx.arc(hp[0], hp[1], 2.2, 0, 6.283); ctx.fill();
                ctx.strokeStyle = col(GOLD, (1 - pulse) * 0.8 * hp[2]); ctx.lineWidth = 1.2; ctx.beginPath(); ctx.arc(hp[0], hp[1], 3 + pulse * 12, 0, 6.283); ctx.stroke();
            }
            ctx.globalCompositeOperation = 'source-over';
        }

        size();
        if (opts.manual) return { draw: draw };
        var start = performance.now(), lastW = W, live = 0;
        if (reduced) { draw(4); cv.parentNode.classList.add('px-flux-live'); return {}; }
        (function loop(now) {
            if (cv.clientWidth !== lastW) { lastW = cv.clientWidth; if (lastW) size(); }
            if (!document.hidden && lastW) { draw((now - start) / 1000); if (!live) { live = 1; cv.parentNode.classList.add('px-flux-live'); } }
            requestAnimationFrame(loop);
        })(start);
    };

    function auto() { [].forEach.call(document.querySelectorAll('canvas[data-px-globe]'), function (c) { if (!c._pxg) c._pxg = window.pxGlobe(c, { side: c.getAttribute('data-px-globe') || '' }); }); }
    if (document.readyState === 'loading') document.addEventListener('DOMContentLoaded', auto); else auto();
})();
