/* PATREOAIX chart drawing tools (store/static/store/js/px-draw.js)
 *
 * A drawing layer for a lightweight-charts chart: a left tool rail, tool lists grouped like a pro charting app
 * (lines, channels, pitchforks, Fibonacci, Gann, patterns, Elliott waves, cycles, forecasting, brushes, arrows,
 * shapes, text and icons), a ruler, box zoom, magnet, stay-in-drawing mode, lock / hide / delete all, undo / redo,
 * favourites, and a small toolbar to recolour / restyle / lock / copy / delete the selected drawing.
 *
 * Drawings are kept in price + time (so they stay on the candles when you scroll, zoom or change timeframe) and
 * saved per market in this browser (localStorage).
 *
 *   PXDraw.mount({
 *     pane:    element that holds the chart container,
 *     host:    the chart container element (#lightweight-chart-container),
 *     chart:   () => chart,               series: () => main series,
 *     bars:    () => [{time, open, high, low, close}],   tf: () => seconds per bar,
 *     symbol:  () => 'XAUUSD',            dec:    () => price decimals,
 *     quote:   () => ({bid, ask}) | null, onTrade: side => …   (optional on-chart SELL / BUY)
 *   })
 */
(function () {
    'use strict';
    const COLORS = ['#2962ff', '#f0b90b', '#0ecb81', '#f6465d', '#a855f7', '#e2e8f0', '#ff9800', '#22d3ee'];
    const FIB = [0, 0.236, 0.382, 0.5, 0.618, 0.786, 1, 1.618];
    const FIB_C = { 0: '#94a3b8', 0.236: '#f6465d', 0.382: '#ff9800', 0.5: '#0ecb81', 0.618: '#22d3ee', 0.786: '#2962ff', 1: '#94a3b8', 1.618: '#a855f7', 2.618: '#f6465d' };
    const EMOJI = ['🚀', '🔥', '💰', '🎯', '⚠️', '✅', '❌', '⭐', '📈', '📉', '👍', '👎', '🐂', '🐻', '💎', '⏰'];

    // ── emoji picker catalogue (category tabs like a phone keyboard) ──
    const EMO_CATS = [
        ['smile', 'Smileys & people', '😀 😃 😄 😁 😆 😅 😂 🤣 🥲 ☺️ 😊 😇 🙂 🙃 😉 😌 😍 🥰 😘 😗 😙 😚 😋 😛 😝 😜 🤪 🤨 🧐 🤓 😎 🥸 🤩 🥳 😏 😒 😞 😔 😟 😕 🙁 ☹️ 😣 😖 😫 😩 🥺 😢 😭 😤 😠 😡 🤬 🤯 😳 🥵 🥶 😱 😨 😰 😥 😓 🤗 🤔 🫣 🤭 🫢 🤫 🤥 😶 😐 😑 😬 🙄 😯 😦 😧 😮 😲 🥱 😴 🤤 😪 😵 🤐 🥴 🤢 🤮 🤧 😷 🤒 🤕 🤑 🤠 😈 👿 👹 👺 🤡 💩 👻 💀 ☠️ 👽 👾 🤖 🎃 😺 😸 😹 😻 😼 😽 🙀 😿 😾 👋 🤚 🖐️ ✋ 🖖 👌 🤌 🤏 ✌️ 🤞 🫰 🤟 🤘 🤙 👈 👉 👆 🖕 👇 ☝️ 👍 👎 ✊ 👊 🤛 🤜 👏 🙌 🫶 👐 🤲 🤝 🙏 ✍️ 💅 🤳 💪 🦾 🧠 👀 👁️ 👅 👄 🫦 👶 🧒 👦 👧 🧑 👱 👨 🧔 👩 🧓 👴 👵 🙍 🙎 🙅 🙆 💁 🙋 🙇 🤦 🤷 👮 🕵️ 💂 👷 🤴 👸 🧑‍💼 👨‍💻 👩‍💻 🦸 🦹 🧙 🧛 🧟 🏃 💃 🕺 🧘'],
        ['animal', 'Animals & nature', '🐶 🐱 🐭 🐹 🐰 🦊 🐻 🐼 🐨 🐯 🦁 🐮 🐷 🐸 🐵 🙈 🙉 🙊 🐒 🐔 🐧 🐦 🐤 🦆 🦅 🦉 🦇 🐺 🐗 🐴 🦄 🐝 🪱 🐛 🦋 🐌 🐞 🐜 🦂 🐢 🐍 🦎 🦖 🦕 🐙 🦑 🦐 🦞 🦀 🐡 🐠 🐟 🐬 🐳 🐋 🦈 🐊 🐅 🐆 🦓 🦍 🐘 🦛 🦏 🐪 🐫 🦒 🦘 🐃 🐂 🐄 🐎 🐖 🐏 🐑 🦙 🐐 🦌 🐕 🐩 🐈 🐓 🦃 🦚 🦜 🦢 🕊️ 🐇 🦝 🦨 🦡 🦫 🦦 🦥 🐁 🐀 🐿️ 🦔 🐾 🐉 🐲 🌵 🎄 🌲 🌳 🌴 🌱 🌿 ☘️ 🍀 🎍 🍃 🍂 🍁 🍄 🌾 💐 🌷 🌹 🥀 🌺 🌸 🌼 🌻 🌞 🌝 🌛 🌜 🌚 🌕 🌖 🌗 🌘 🌑 🌒 🌓 🌔 🌙 🌎 🌍 🌏 🪐 💫 ⭐ 🌟 ✨ ⚡ ☄️ 💥 🔥 🌪️ 🌈 ☀️ 🌤️ ⛅ 🌥️ ☁️ 🌦️ 🌧️ ⛈️ 🌩️ 🌨️ ❄️ ☃️ ⛄ 🌬️ 💨 💧 💦 ☔ ☂️ 🌊'],
        ['food', 'Food & drink', '🍏 🍎 🍐 🍊 🍋 🍌 🍉 🍇 🍓 🫐 🍈 🍒 🍑 🥭 🍍 🥥 🥝 🍅 🍆 🥑 🥦 🥬 🥒 🌶️ 🫑 🌽 🥕 🧄 🧅 🥔 🍠 🥐 🥯 🍞 🥖 🥨 🧀 🥚 🍳 🧈 🥞 🧇 🥓 🥩 🍗 🍖 🌭 🍔 🍟 🍕 🥪 🥙 🧆 🌮 🌯 🥗 🥘 🥫 🍝 🍜 🍲 🍛 🍣 🍱 🥟 🍤 🍙 🍚 🍘 🍥 🥠 🥮 🍢 🍡 🍧 🍨 🍦 🥧 🧁 🍰 🎂 🍮 🍭 🍬 🍫 🍿 🍩 🍪 🌰 🥜 🍯 🥛 🍼 ☕ 🍵 🧃 🥤 🧋 🍶 🍺 🍻 🥂 🍷 🥃 🍸 🍹 🧉 🍾 🧊 🥄 🍴 🍽️ 🥣 🥡 🥢 🧂'],
        ['ball', 'Activity', '⚽ 🏀 🏈 ⚾ 🥎 🎾 🏐 🏉 🥏 🎱 🪀 🏓 🏸 🏒 🏑 🥍 🏏 🪃 🥅 ⛳ 🪁 🏹 🎣 🤿 🥊 🥋 🎽 🛹 🛼 🛷 ⛸️ 🥌 🎿 ⛷️ 🏂 🪂 🏋️ 🤼 🤸 ⛹️ 🤺 🤾 🏌️ 🏇 🧘 🏄 🏊 🤽 🚣 🧗 🚵 🚴 🏆 🥇 🥈 🥉 🏅 🎖️ 🏵️ 🎗️ 🎫 🎟️ 🎪 🤹 🎭 🩰 🎨 🎬 🎤 🎧 🎼 🎹 🥁 🪘 🎷 🎺 🪗 🎸 🪕 🎻 🎲 ♟️ 🎯 🎳 🎮 🎰 🧩'],
        ['travel', 'Travel & places', '🚗 🚕 🚙 🚌 🚎 🏎️ 🚓 🚑 🚒 🚐 🛻 🚚 🚛 🚜 🦯 🦽 🦼 🛴 🚲 🛵 🏍️ 🛺 🚨 🚔 🚍 🚘 🚖 🚡 🚠 🚟 🚃 🚋 🚞 🚝 🚄 🚅 🚈 🚂 🚆 🚇 🚊 🚉 ✈️ 🛫 🛬 🛩️ 💺 🛰️ 🚀 🛸 🚁 🛶 ⛵ 🚤 🛥️ 🛳️ ⛴️ 🚢 ⚓ 🪝 ⛽ 🚧 🚦 🚥 🚏 🗺️ 🗿 🗽 🗼 🏰 🏯 🏟️ 🎡 🎢 🎠 ⛲ ⛱️ 🏖️ 🏝️ 🏜️ 🌋 ⛰️ 🏔️ 🗻 🏕️ ⛺ 🛖 🏠 🏡 🏘️ 🏚️ 🏗️ 🏭 🏢 🏬 🏣 🏤 🏥 🏦 🏨 🏪 🏫 🏩 💒 🏛️ ⛪ 🕌 🕍 🛕 🕋 ⛩️ 🗾 🎑 🏞️ 🌅 🌄 🌠 🎇 🎆 🌇 🌆 🏙️ 🌃 🌌 🌉 🌁'],
        ['bulb', 'Objects', '⌚ 📱 📲 💻 ⌨️ 🖥️ 🖨️ 🖱️ 🖲️ 🕹️ 🗜️ 💽 💾 💿 📀 📼 📷 📸 📹 🎥 📽️ 🎞️ 📞 ☎️ 📟 📠 📺 📻 🎙️ 🎚️ 🎛️ 🧭 ⏱️ ⏲️ ⏰ 🕰️ ⌛ ⏳ 📡 🔋 🔌 💡 🔦 🕯️ 🪔 🧯 🛢️ 💸 💵 💴 💶 💷 🪙 💰 💳 💎 ⚖️ 🪜 🧰 🪛 🔧 🔨 ⚒️ 🛠️ ⛏️ 🪚 🔩 ⚙️ 🪤 🧱 ⛓️ 🧲 🔫 💣 🧨 🪓 🔪 🗡️ ⚔️ 🛡️ 🚬 ⚰️ 🪦 ⚱️ 🏺 🔮 📿 🧿 💈 ⚗️ 🔭 🔬 🕳️ 🩹 🩺 💊 💉 🩸 🧬 🦠 🧫 🧪 🌡️ 🧹 🧺 🧻 🚽 🚰 🚿 🛁 🧼 🪥 🪒 🧽 🪣 🧴 🛎️ 🔑 🗝️ 🚪 🪑 🛋️ 🛏️ 🧸 🪆 🖼️ 🪞 🪟 🛍️ 🛒 🎁 🎈 🎏 🎀 🪄 🪅 🎊 🎉 🎎 🏮 🎐 🧧 ✉️ 📩 📨 📧 💌 📥 📤 📦 🏷️ 🪧 📪 📫 📬 📭 📮 📯 📜 📃 📄 📑 🧾 📊 📈 📉 🗒️ 🗓️ 📆 📅 🗑️ 📇 🗃️ 🗳️ 🗄️ 📋 📁 📂 🗂️ 🗞️ 📰 📓 📔 📒 📕 📗 📘 📙 📚 📖 🔖 🧷 🔗 📎 🖇️ 📐 📏 🧮 📌 📍 ✂️ 🖊️ 🖋️ ✒️ 🖌️ 🖍️ 📝 ✏️ 🔍 🔎 🔏 🔐 🔒 🔓'],
        ['heart', 'Symbols', '❤️ 🧡 💛 💚 💙 💜 🖤 🤍 🤎 💔 ❣️ 💕 💞 💓 💗 💖 💘 💝 💟 ☮️ ✝️ ☪️ 🕉️ ☸️ ✡️ 🔯 🕎 ☯️ ☦️ 🛐 ⛎ ♈ ♉ ♊ ♋ ♌ ♍ ♎ ♏ ♐ ♑ ♒ ♓ 🆔 ⚛️ 🉑 ☢️ ☣️ 📴 📳 🈶 🈚 🆚 💮 🉐 ㊙️ ㊗️ 🅰️ 🅱️ 🆎 🆑 🅾️ 🆘 ❌ ⭕ 🛑 ⛔ 📛 🚫 💯 💢 ♨️ 🚷 🚯 🚳 🚱 🔞 📵 🚭 ❗ ❕ ❓ ❔ ‼️ ⁉️ 🔅 🔆 〽️ ⚠️ 🚸 🔱 ⚜️ 🔰 ♻️ ✅ 🈯 💹 ❇️ ✳️ ❎ 🌐 💠 Ⓜ️ 🌀 💤 🏧 🚾 ♿ 🅿️ 🛗 🈳 🈂️ 🛂 🛃 🛄 🛅 🚹 🚺 🚼 ⚧️ 🚻 🚮 🎦 📶 🈁 🔣 ℹ️ 🔤 🔡 🔠 🆖 🆗 🆙 🆒 🆕 🆓 0️⃣ 1️⃣ 2️⃣ 3️⃣ 4️⃣ 5️⃣ 6️⃣ 7️⃣ 8️⃣ 9️⃣ 🔟 🔢 #️⃣ *️⃣ ⏏️ ▶️ ⏸️ ⏯️ ⏹️ ⏺️ ⏭️ ⏮️ ⏩ ⏪ ⏫ ⏬ ◀️ 🔼 🔽 ➡️ ⬅️ ⬆️ ⬇️ ↗️ ↘️ ↙️ ↖️ ↕️ ↔️ ↪️ ↩️ ⤴️ ⤵️ 🔀 🔁 🔂 🔄 🔃 🎵 🎶 ➕ ➖ ➗ ✖️ 🟰 ♾️ 💲 💱 ™️ ©️ ®️ 〰️ ➰ ➿ 🔚 🔙 🔛 🔝 🔜 ✔️ ☑️ 🔘 🔴 🟠 🟡 🟢 🔵 🟣 ⚫ ⚪ 🟤 🔺 🔻 🔸 🔹 🔶 🔷 🔳 🔲 ▪️ ▫️ ◾ ◽ ◼️ ◻️ 🟥 🟧 🟨 🟩 🟦 🟪 ⬛ ⬜ 🟫 🔈 🔇 🔉 🔊 🔔 🔕 📣 📢 💬 💭 🗯️ ♠️ ♣️ ♥️ ♦️ 🃏 🎴 🀄 🕐 🕑 🕒 🕓 🕔 🕕 🕖 🕗 🕘 🕙 🕚 🕛'],
        ['flag', 'Flags', '🏁 🚩 🎌 🏴 🏳️ 🏳️‍🌈 🏴‍☠️ 🇺🇳 🇪🇺 🇺🇸 🇬🇧 🇯🇵 🇨🇳 🇨🇭 🇨🇦 🇦🇺 🇳🇿 🇩🇪 🇫🇷 🇮🇹 🇪🇸 🇳🇱 🇸🇪 🇳🇴 🇩🇰 🇷🇺 🇮🇳 🇸🇬 🇭🇰 🇰🇷 🇧🇷 🇲🇽 🇦🇷 🇿🇦 🇳🇬 🇰🇪 🇺🇬 🇹🇿 🇷🇼 🇬🇭 🇪🇹 🇪🇬 🇲🇦 🇿🇲 🇿🇼 🇸🇦 🇦🇪 🇶🇦 🇹🇷 🇮🇱 🇵🇰 🇧🇩 🇮🇩 🇲🇾 🇹🇭 🇵🇭 🇻🇳 🇵🇱 🇵🇹 🇮🇪 🇧🇪 🇦🇹 🇫🇮 🇬🇷 🇺🇦 🇨🇱 🇨🇴 🇵🇪'],
    ].map(([icon, name, list]) => ({ icon, name, list: list.split(' ').filter(Boolean) }));
    const STICKERS = [
        ['buy', 'BUY', '#0ecb81', '#fff'], ['sell', 'SELL', '#f6465d', '#fff'], ['tp', 'TP ✓', '#0ecb81', '#fff'], ['sl', 'SL ✕', '#f6465d', '#fff'],
        ['entry', 'Entry', '#2962ff', '#fff'], ['exit', 'Exit', '#a855f7', '#fff'], ['bull', 'Bullish 🐂', '#0ecb81', '#fff'], ['bear', 'Bearish 🐻', '#f6465d', '#fff'],
        ['breakout', 'Breakout 💥', '#f0b90b', '#1a1300'], ['support', 'Support', '#22d3ee', '#04232a'], ['resist', 'Resistance', '#ff9800', '#1f1200'], ['liq', 'Liquidity 💧', '#2962ff', '#fff'],
        ['moon', 'To the moon 🚀', '#a855f7', '#fff'], ['hodl', 'HODL 💎', '#22d3ee', '#04232a'], ['news', 'News ⚠️', '#f0b90b', '#1a1300'], ['trap', 'Trap 🪤', '#f6465d', '#fff'],
        ['fomo', 'FOMO 😱', '#ff9800', '#1f1200'], ['target', 'Target 🎯', '#0ecb81', '#fff'], ['wait', 'Wait ⏳', '#64748b', '#fff'], ['gold', 'GOLD 🥇', '#f0b90b', '#1a1300'],
    ].map(([id, text, bg, fg]) => ({ id, text, bg, fg }));
    const ICONS = ['aup', 'adown', 'aleft', 'aright', 'check', 'xmark', 'star', 'bell', 'flag', 'pin', 'lock', 'unlock', 'eye', 'info', 'warn', 'dollar', 'clock', 'fire', 'bolt', 'heart', 'thumb', 'thumbdn', 'target', 'trend', 'long', 'short', 'note', 'comment', 'zoom', 'magnet'];

    // ── tiny SVG icons (stroke = currentColor) ──
    const I = {
        cursor: 'M12 3v6M12 15v6M3 12h6M15 12h6',
        arrowcur: 'M5 3l12 8-6 1.5L8 19z',
        eraser: 'M4 16l8-8 6 6-6 6H8zM12 20h8',
        trend: 'M5 19L19 5M5 19a1.5 1.5 0 1 0 0 .01M19 5a1.5 1.5 0 1 0 0 .01',
        ray: 'M5 19L20 4M5 19a1.5 1.5 0 1 0 0 .01M11 13a1.5 1.5 0 1 0 0 .01',
        info: 'M4 18L14 8M4 18a1.5 1.5 0 1 0 0 .01M15 15h5v4h-5z',
        extended: 'M3 21L21 3M9 15a1.5 1.5 0 1 0 0 .01M15 9a1.5 1.5 0 1 0 0 .01',
        angle: 'M4 19h16M4 19L16 7M9 19a5 5 0 0 0-1.5-3.5',
        hline: 'M3 12h18M12 12a1.5 1.5 0 1 0 0 .01',
        hray: 'M6 12h15M6 12a1.5 1.5 0 1 0 0 .01',
        vline: 'M12 3v18M12 12a1.5 1.5 0 1 0 0 .01',
        cross: 'M12 3v18M3 12h18',
        parallel: 'M4 14L14 4M10 20L20 10M7 17l6-6',
        regression: 'M4 16L20 6M4 20L20 10M4 12L20 2',
        flat: 'M4 18L18 8M4 20h16',
        disjoint: 'M4 6l14 4M4 18l14-4',
        pitchfork: 'M4 20l6-6M10 14l10-4M10 14l4 6M10 14l-2-10M14 20l6-6',
        schiff: 'M4 18l8-4M12 14l8-6M12 14l8 2M12 14l8 8',
        fibret: 'M3 5h18M3 9h18M3 12h18M3 15h18M3 19h18',
        fibext: 'M4 18l6-10 4 6M14 6h7M14 10h7M14 14h7',
        fibchan: 'M3 17L17 3M5 21L21 5M3 21l4-4',
        fibtime: 'M5 3v18M8 3v18M12 3v18M19 3v18',
        fibfan: 'M4 20L20 4M4 20l16-8M4 20l16-3M4 20l8-16',
        fibtt: 'M5 3v18M9 3v18M15 3v18M21 3v18M5 19l4-10 6 6',
        fibcircle: 'M12 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0M12 12m-7 0a7 7 0 1 0 14 0a7 7 0 1 0-14 0',
        fibarc: 'M4 20a16 16 0 0 1 16-16M8 20a12 12 0 0 1 12-12M12 20a8 8 0 0 1 8-8',
        gannbox: 'M4 4h16v16H4zM4 12h16M12 4v16M4 4l16 16',
        gannsq: 'M4 4h16v16H4zM4 4l16 16M20 4L4 20M4 12h16M12 4v16',
        gannfan: 'M4 20L20 4M4 20L20 12M4 20L12 4M4 20l16 0M4 20V4',
        xabcd: 'M3 18l4-12 5 9 4-7 5 10M3 18l9-3M7 6l9 2',
        hs: 'M2 18l3-6 3 3 4-11 4 11 3-3 3 6M4 15h16',
        abcd: 'M4 18L9 6l5 8 6-10',
        tripat: 'M3 6l18 6L3 18M6 7l4 9 4-7 4 4',
        drives: 'M3 20l3-8 3 4 4-10 3 5 5-9',
        ew: 'M3 18l4-8 3 4 5-10 3 6 3-4',
        ewabc: 'M4 6l6 10 4-6 6 10',
        cyclic: 'M4 4v16M10 4v16M16 4v16M22 4v16',
        tcycle: 'M2 18a5 5 0 0 1 10 0a5 5 0 0 1 10 0',
        sine: 'M2 12c3-8 6-8 7 0s5 8 7 0 5-8 6 0',
        long: 'M4 4h16v9H4zM4 13h16v7H4z',
        short: 'M4 4h16v7H4zM4 11h16v9H4z',
        prange: 'M4 6h16M4 18h16M12 6v12M9 9l3-3 3 3M9 15l3 3 3-3',
        drange: 'M6 4v16M18 4v16M6 12h12M9 9l-3 3 3 3M15 9l3 3-3 3',
        dprange: 'M4 4h16v16H4zM12 4v16M4 12h16',
        brush: 'M4 20c2 0 4-1 4-3s2-3 3-3l9-9-2-2-9 9c0 1-1 3-3 3s-2 2-2 5z',
        highlighter: 'M5 19l4-1 10-10-3-3L6 15zM3 21h18',
        amarker: 'M5 19L17 7M11 7h6v6',
        arrow: 'M4 20L20 4M12 4h8v8',
        aup: 'M12 4l7 8h-4v8H9v-8H5z',
        adown: 'M12 20l7-8h-4V4H9v8H5z',
        aleft: 'M4 12l8-7v4h8v6h-8v4z',
        aright: 'M20 12l-8-7v4H4v6h8v4z',
        rect: 'M4 6h16v12H4z',
        rrect: 'M7 3l14 7-4 9L3 12z',
        path: 'M3 17l5-6 4 4 8-9M16 6h4v4',
        circle: 'M12 12m-8 0a8 8 0 1 0 16 0a8 8 0 1 0-16 0',
        ellipse: 'M12 12m-9 0a9 6 0 1 0 18 0a9 6 0 1 0-18 0',
        polyline: 'M3 17l5-9 5 6 4-9 4 4',
        triangle: 'M4 20L12 4l8 16z',
        text: 'M5 5h14M12 5v15M9 20h6',
        atext: 'M5 5h14M12 5v11M16 19l2 2 2-2M18 13v8',
        note: 'M5 4h14v11H5zM12 15v5M9 8h6M9 11h4',
        pnote: 'M5 4h14v11H5zM12 15v5M12 6v7M10 8h3a1 1 0 0 1 0 2h-2a1 1 0 0 0 0 2h3',
        pin: 'M12 21s-6-6-6-11a6 6 0 0 1 12 0c0 5-6 11-6 11zM12 10m-2 0a2 2 0 1 0 4 0a2 2 0 1 0-4 0',
        callout: 'M4 4h16v11h-9l-5 5v-5H4z',
        comment: 'M4 8a5 5 0 0 1 5-4h6a5 5 0 0 1 0 10h-4l-5 4v-4a5 5 0 0 1-2-6z',
        plabel: 'M4 6h14l3 6-3 6H4z',
        signpost: 'M12 21V10M12 9a4 4 0 1 0 0-.01',
        flag: 'M5 21V4M5 4h12l-3 4 3 4H5',
        emoji: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M8 14c1 2 7 2 8 0M9 9h.01M15 9h.01',
        ruler: 'M3 17L17 3l4 4L7 21zM7 13l2 2M10 10l2 2M13 7l2 2',
        zoom: 'M10 10m-6 0a6 6 0 1 0 12 0a6 6 0 1 0-12 0M15 15l6 6M10 7v6M7 10h6',
        magnet: 'M6 4v8a6 6 0 0 0 12 0V4h-4v8a2 2 0 0 1-4 0V4zM6 8h4M14 8h4',
        staydraw: 'M4 20l4-1 10-10-3-3L5 16zM14 7l3 3M16 18h5v4h-5zM17 18v-2a1.5 1.5 0 0 1 3 0v2',
        lock: 'M6 11h12v10H6zM8 11V7a4 4 0 0 1 8 0v4M12 15v2',
        unlock: 'M6 11h12v10H6zM8 11V7a4 4 0 0 1 7.5-2M12 15v2',
        eye: 'M2 12s4-7 10-7 10 7 10 7-4 7-10 7S2 12 2 12zM12 12m-3 0a3 3 0 1 0 6 0a3 3 0 1 0-6 0',
        eyeoff: 'M3 3l18 18M10.5 6.2A10 10 0 0 1 12 6c6 0 10 6 10 6a18 18 0 0 1-3 3.5M6.5 7.5C4 9.5 2 12 2 12s4 7 10 7a9 9 0 0 0 4-1',
        trash: 'M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13M10 11v6M14 11v6',
        undo: 'M9 14L4 9l5-5M4 9h11a5 5 0 0 1 0 10h-3',
        redo: 'M15 14l5-5-5-5M20 9H9a5 5 0 0 0 0 10h3',
        star: 'M12 3l2.7 5.6 6.1.9-4.4 4.3 1 6.1L12 17l-5.4 2.9 1-6.1L3.2 9.5l6.1-.9z',
        copy: 'M8 8h12v12H8zM4 16V4h12',
        width: 'M4 6h16M4 12h16M4 18h16',
        textedit: 'M5 5h14M12 5v15',
        smile: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M8 14c1 2 7 2 8 0M9 9h.01M15 9h.01',
        animal: 'M7 14c0-3 2-5 5-5s5 2 5 5-2 5-5 5-5-2-5-5zM5 9a1.5 2 0 1 0 .01 0M19 9a1.5 2 0 1 0 .01 0M9 5a1.5 2 0 1 0 .01 0M15 5a1.5 2 0 1 0 .01 0',
        food: 'M4 10h16a8 8 0 0 1-16 0zM4 18h16M8 6c0-2 2-2 2-4M13 6c0-2 2-2 2-4',
        ball: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M3 12h18M12 3v18M5.6 5.6c3 3 3 9.8 0 12.8M18.4 5.6c-3 3-3 9.8 0 12.8',
        travel: 'M5 19l3-6 6-6c2-2 5-3 6-3 0 1-1 4-3 6l-6 6zM9 13l-4-1 3-3 3 .5M11 15l1 4 3-3-.5-3',
        bulb: 'M9 18h6M10 21h4M12 3a6 6 0 0 0-4 10.5c.8.8 1 1.5 1 2.5h6c0-1 .2-1.7 1-2.5A6 6 0 0 0 12 3z',
        heart: 'M12 20s-8-5-8-11a4.5 4.5 0 0 1 8-2.5A4.5 4.5 0 0 1 20 9c0 6-8 11-8 11z',
        check: 'M5 12l5 5 9-10', xmark: 'M6 6l12 12M18 6L6 18',
        bell: 'M6 17h12l-1.5-2V11a4.5 4.5 0 0 0-9 0v4zM10 20a2 2 0 0 0 4 0',
        info: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 11v6M12 7.5v.01',
        warn: 'M12 3l10 18H2zM12 10v5M12 18v.01',
        dollar: 'M12 3v18M16 7a4 3 0 0 0-4-2c-2.5 0-4 1.3-4 3s1.5 2.5 4 3 4 1.5 4 3-1.5 3-4 3a4 3 0 0 1-4-2',
        clock: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 7v5l3 2',
        fire: 'M12 21c-4 0-6-3-6-6 0-4 4-6 4-10 3 2 4 4 4 6 1-1 1.5-2 1.5-3 2 2 2.5 4 2.5 7 0 3-2 6-6 6z',
        bolt: 'M13 2L4 14h7l-1 8 9-12h-7z',
        thumb: 'M7 10v10H4V10zM7 10l4-7c1.5 0 2.5 1 2 3l-1 4h6a2 2 0 0 1 2 2l-2 6a2 2 0 0 1-2 2H7',
        thumbdn: 'M7 14V4H4v10zM7 14l4 7c1.5 0 2.5-1 2-3l-1-4h6a2 2 0 0 0 2-2l-2-6a2 2 0 0 0-2-2H7',
        target: 'M12 12m-9 0a9 9 0 1 0 18 0a9 9 0 1 0-18 0M12 12m-5 0a5 5 0 1 0 10 0a5 5 0 1 0-10 0M12 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0-2 0',
        chevl: 'M15 6l-6 6 6 6', chevr: 'M9 6l6 6-6 6', close: 'M6 6l12 12M18 6L6 18',
    };
    const svg = (k, s = 20) => `<svg viewBox="0 0 24 24" width="${s}" height="${s}" fill="none" stroke="currentColor" stroke-width="1.5" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${I[k] || I.trend}"/></svg>`;

    // ── tools ── n: points to place (0 = free brush, -1 = click until double-tap)
    const T = {};
    const tool = (id, name, icon, n, draw, extra) => { T[id] = Object.assign({ id, name, icon, n, draw }, extra || {}); };
    const GROUPS = [
        { id: 'lines', icon: 'trend', title: 'Lines', cats: [
            ['Lines', ['trend', 'ray', 'info', 'extended', 'angle', 'hline', 'hray', 'vline', 'cross']],
            ['Channels', ['parallel', 'regression', 'flat', 'disjoint']],
            ['Pitchforks', ['pitchfork', 'schiff']]] },
        { id: 'fib', icon: 'fibret', title: 'Fibonacci & Gann', cats: [
            ['Fibonacci', ['fibret', 'fibext', 'fibchan', 'fibtime', 'fibfan', 'fibtt', 'fibcircle', 'fibarc']],
            ['Gann', ['gannbox', 'gannsq', 'gannfan']]] },
        { id: 'pat', icon: 'xabcd', title: 'Patterns', cats: [
            ['Patterns', ['xabcd', 'cypher', 'hs', 'abcd', 'tripat', 'drives']],
            ['Elliott waves', ['ew5', 'ewabc', 'ewtri', 'ewwxy', 'ewwxyxz']],
            ['Cycles', ['cyclic', 'tcycle', 'sine']]] },
        { id: 'fc', icon: 'long', title: 'Forecasting & measure', cats: [
            ['Forecasting', ['long', 'short']],
            ['Measure', ['prange', 'drange', 'dprange']]] },
        { id: 'shp', icon: 'brush', title: 'Brushes, arrows & shapes', cats: [
            ['Brushes', ['brush', 'highlighter']],
            ['Arrows', ['amarker', 'arrow', 'aup', 'adown', 'aleft', 'aright']],
            ['Shapes', ['rect', 'rrect', 'path', 'circle', 'ellipse', 'polyline', 'triangle']]] },
        { id: 'txt', icon: 'text', title: 'Text & notes', cats: [
            ['Text & notes', ['text', 'atext', 'note', 'pnote', 'pin', 'callout', 'comment', 'plabel', 'signpost', 'flag']]] },
        { id: 'emo', icon: 'emoji', title: 'Emojis, stickers & icons', cats: [['Icons', ['emoji', 'sticker', 'icon']]] },
    ];

    // geometry helpers
    const mid = (a, b) => ({ x: (a.x + b.x) / 2, y: (a.y + b.y) / 2 });
    const dist = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
    function segDist(p, a, b) {
        const dx = b.x - a.x, dy = b.y - a.y, L = dx * dx + dy * dy;
        let t = L ? ((p.x - a.x) * dx + (p.y - a.y) * dy) / L : 0;
        t = Math.max(0, Math.min(1, t));
        return Math.hypot(p.x - (a.x + t * dx), p.y - (a.y + t * dy));
    }
    function inPoly(p, poly) {
        let c = false;
        for (let i = 0, j = poly.length - 1; i < poly.length; j = i++) {
            const a = poly[i], b = poly[j];
            if ((a.y > p.y) !== (b.y > p.y) && p.x < (b.x - a.x) * (p.y - a.y) / (b.y - a.y || 1e-9) + a.x) c = !c;
        }
        return c;
    }
    const alpha = (hex, a) => {
        const h = hex.replace('#', ''), n = parseInt(h.length === 3 ? h.split('').map(x => x + x).join('') : h, 16);
        return `rgba(${n >> 16 & 255},${n >> 8 & 255},${n & 255},${a})`;
    };

    // ── line family ──
    tool('trend', 'Trend Line', 'trend', 2, (E, P) => E.line(P[0], P[1]));
    tool('ray', 'Ray', 'ray', 2, (E, P) => E.ray(P[0], P[1]));
    tool('info', 'Info Line', 'info', 2, (E, P, d) => {
        E.line(P[0], P[1]);
        const dp = d[1].p - d[0].p, bars = Math.round(E.bars(d[0].t, d[1].t));
        const ang = Math.atan2(P[0].y - P[1].y, P[1].x - P[0].x) * 180 / Math.PI;
        E.box([`${E.fmt(dp, true)} (${E.pct(dp, d[0].p)})`, `${bars} bars · ${E.span(d[0].t, d[1].t)}`, `${ang.toFixed(1)}°`], P[1].x + 8, P[1].y, 'l');
    });
    tool('extended', 'Extended Line', 'extended', 2, (E, P) => E.xline(P[0], P[1]));
    tool('angle', 'Trend Angle', 'angle', 2, (E, P) => {
        E.line(P[0], P[1]);
        const r = Math.min(60, dist(P[0], P[1]));
        E.line(P[0], { x: P[0].x + r + 20, y: P[0].y }, { dash: [4, 4], hit: false });
        const a = Math.atan2(P[1].y - P[0].y, P[1].x - P[0].x);
        E.c.beginPath(); E.c.arc(P[0].x, P[0].y, r * 0.6, Math.min(0, a), Math.max(0, a)); E.c.stroke();
        E.text(`${(-a * 180 / Math.PI).toFixed(1)}°`, P[0].x + r * 0.7 + 6, P[0].y + (a < 0 ? -8 : 14));
    });
    tool('hline', 'Horizontal Line', 'hline', 1, (E, P, d) => { E.line({ x: 0, y: P[0].y }, { x: E.w, y: P[0].y }); E.tag(E.fmt(d[0].p), E.w - 4, P[0].y, 'r'); });
    tool('hray', 'Horizontal Ray', 'hray', 1, (E, P, d) => { E.line(P[0], { x: E.w, y: P[0].y }); E.tag(E.fmt(d[0].p), E.w - 4, P[0].y, 'r'); });
    tool('vline', 'Vertical Line', 'vline', 1, (E, P, d) => { E.line({ x: P[0].x, y: 0 }, { x: P[0].x, y: E.h }); E.tag(E.date(d[0].t), P[0].x, E.h - 12, 'c'); });
    tool('cross', 'Cross Line', 'cross', 1, (E, P, d) => {
        E.line({ x: 0, y: P[0].y }, { x: E.w, y: P[0].y }); E.line({ x: P[0].x, y: 0 }, { x: P[0].x, y: E.h });
        E.tag(E.fmt(d[0].p), E.w - 4, P[0].y, 'r');
    });

    // ── channels ──
    const offAt = (a, b, c) => c.y - (a.y + (b.y - a.y) * ((c.x - a.x) / ((b.x - a.x) || 1e-9)));
    tool('parallel', 'Parallel Channel', 'parallel', 3, (E, P) => {
        const [a, b] = P, o = P[2] ? offAt(a, b, P[2]) : 0;
        const a2 = { x: a.x, y: a.y + o }, b2 = { x: b.x, y: b.y + o };
        E.fillPoly([a, b, b2, a2], 0.1); E.line(a, b); E.line(a2, b2); E.line(mid(a, a2), mid(b, b2), { dash: [5, 5] });
    });
    tool('regression', 'Regression Trend', 'regression', 2, (E, P, d) => {
        const r = E.regress(d[0].t, d[1].t);
        if (!r) { E.line(P[0], P[1]); return; }
        const Y0 = r.at(0), Y1 = r.at(r.n - 1), x0 = E.X(r.t0), x1 = E.X(r.t1);
        const pts = k => [{ x: x0, y: E.Y(Y0 + k * r.sd) }, { x: x1, y: E.Y(Y1 + k * r.sd) }];
        const up = pts(2), dn = pts(-2), m = pts(0);
        E.fillPoly([up[0], up[1], dn[1], dn[0]], 0.08);
        E.line(m[0], m[1]); E.line(up[0], up[1], { dash: [5, 4] }); E.line(dn[0], dn[1], { dash: [5, 4] });
    });
    tool('flat', 'Flat Top/Bottom', 'flat', 3, (E, P) => {
        const [a, b] = P, y = P[2] ? P[2].y : a.y;
        E.fillPoly([a, b, { x: b.x, y }, { x: a.x, y }], 0.1); E.line(a, b); E.line({ x: a.x, y }, { x: b.x, y });
    });
    tool('disjoint', 'Disjoint Channel', 'disjoint', 3, (E, P) => {
        const [a, b] = P, c = P[2] || a, d2 = { x: b.x, y: c.y - (b.y - a.y) };
        E.fillPoly([a, b, d2, c], 0.1); E.line(a, b); E.line(c, d2);
    });
    function fork(E, s, b, c) {
        const m = mid(b, c), dx = m.x - s.x, dy = m.y - s.y;
        E.ray(s, m); E.line(b, c);
        E.ray(b, { x: b.x + dx, y: b.y + dy }); E.ray(c, { x: c.x + dx, y: c.y + dy });
    }
    tool('pitchfork', 'Pitchfork', 'pitchfork', 3, (E, P) => P[2] ? fork(E, P[0], P[1], P[2]) : E.line(P[0], P[1]));
    tool('schiff', 'Schiff Pitchfork', 'schiff', 3, (E, P) => P[2] ? fork(E, { x: P[0].x, y: (P[0].y + P[1].y) / 2 }, P[1], P[2]) : E.line(P[0], P[1]));

    // ── Fibonacci ──
    tool('fibret', 'Fib Retracement', 'fibret', 2, (E, P, d) => {
        const x0 = Math.min(P[0].x, P[1].x), x1 = Math.max(P[0].x, P[1].x);
        FIB.forEach((L, i) => {
            const p = d[1].p - (d[1].p - d[0].p) * L, y = E.Y(p);
            if (i < FIB.length - 1) {
                const p2 = d[1].p - (d[1].p - d[0].p) * FIB[i + 1];
                E.fillRect(x0, y, x1 - x0, E.Y(p2) - y, FIB_C[L], 0.07);
            }
            E.line({ x: x0, y }, { x: x1, y }, { color: FIB_C[L] });
            E.text(`${L} (${E.fmt(p)})`, x0 - 4, y - 3, { align: 'right', color: FIB_C[L] });
        });
        E.line(P[0], P[1], { dash: [4, 4], hit: false });
    });
    tool('fibext', 'Trend-Based Fib Extension', 'fibext', 3, (E, P, d) => {
        E.line(P[0], P[1], { dash: [4, 4] });
        if (!P[2]) return;
        E.line(P[1], P[2], { dash: [4, 4] });
        const x0 = P[2].x, x1 = Math.max(P[2].x + 80, P[1].x + (P[1].x - P[0].x));
        [0, 0.382, 0.618, 1, 1.272, 1.618, 2.618].forEach(L => {
            const p = d[2].p + (d[1].p - d[0].p) * L, y = E.Y(p), col = FIB_C[L] || '#94a3b8';
            E.line({ x: x0, y }, { x: x1, y }, { color: col });
            E.text(`${L} (${E.fmt(p)})`, x1 + 4, y + 3, { color: col });
        });
    });
    tool('fibchan', 'Fib Channel', 'fibchan', 3, (E, P) => {
        const [a, b] = P, o = P[2] ? offAt(a, b, P[2]) : 0;
        [0, 0.382, 0.618, 1, 1.618].forEach(L => {
            const k = o * L;
            E.xline({ x: a.x, y: a.y + k }, { x: b.x, y: b.y + k }, { color: FIB_C[L] });
        });
    });
    tool('fibtime', 'Fib Time Zone', 'fibtime', 2, (E, P) => {
        const u = P[1].x - P[0].x;
        [0, 1, 2, 3, 5, 8, 13, 21, 34, 55].forEach((F, i) => {
            const x = P[0].x + u * F;
            if (x < -5 || x > E.w + 5) return;
            E.line({ x, y: 0 }, { x, y: E.h }, { color: i % 2 ? '#2962ff' : '#a855f7', hit: i < 2 });
            E.text(String(F), x + 3, 12);
        });
    });
    tool('fibfan', 'Fib Speed Resistance Fan', 'fibfan', 2, (E, P) => {
        const [a, b] = P;
        E.rectStroke(a, b, { dash: [3, 4], hit: false });
        [0.25, 0.382, 0.5, 0.618, 0.75, 1].forEach(L => {
            E.ray(a, { x: b.x, y: a.y + (b.y - a.y) * L }, { color: FIB_C[L] || '#94a3b8' });
            if (L < 1) E.ray(a, { x: a.x + (b.x - a.x) * L, y: b.y }, { color: FIB_C[L] || '#94a3b8', hit: false });
        });
    });
    tool('fibtt', 'Trend-Based Fib Time', 'fibtt', 3, (E, P) => {
        E.line(P[0], P[1], { dash: [4, 4] });
        if (!P[2]) return;
        E.line(P[1], P[2], { dash: [4, 4] });
        const u = P[1].x - P[0].x;
        [0, 0.382, 0.5, 0.618, 1, 1.382, 1.618, 2, 2.618].forEach(L => {
            const x = P[2].x + u * L;
            E.line({ x, y: 0 }, { x, y: E.h }, { color: FIB_C[L] || '#94a3b8', hit: false });
            E.text(String(L), x + 3, 12, { color: FIB_C[L] || '#94a3b8' });
        });
    });
    tool('fibcircle', 'Fib Circles', 'fibcircle', 2, (E, P) => {
        const R = dist(P[0], P[1]);
        E.line(P[0], P[1], { dash: [4, 4] });
        [0.382, 0.5, 0.618, 1, 1.618].forEach(L => E.circle(P[0].x, P[0].y, R * L, { color: FIB_C[L] }));
    });
    tool('fibarc', 'Fib Speed Resistance Arcs', 'fibarc', 2, (E, P) => {
        const R = dist(P[0], P[1]), up = P[0].y > P[1].y;
        E.line(P[0], P[1], { dash: [4, 4] });
        [0.382, 0.5, 0.618, 1].forEach(L => {
            E.c.strokeStyle = FIB_C[L]; E.c.beginPath();
            E.c.arc(P[1].x, P[1].y, R * L, up ? 0 : Math.PI, up ? Math.PI : 2 * Math.PI); E.c.stroke();
            E.hitCircle(P[1].x, P[1].y, R * L);
        });
    });

    // ── Gann ──
    tool('gannbox', 'Gann Box', 'gannbox', 2, (E, P) => {
        const [a, b] = P, L = [0, 0.25, 0.382, 0.5, 0.618, 0.75, 1];
        E.fillRect(a.x, a.y, b.x - a.x, b.y - a.y, E.color, 0.06);
        L.forEach(k => {
            const x = a.x + (b.x - a.x) * k, y = a.y + (b.y - a.y) * k;
            E.line({ x, y: a.y }, { x, y: b.y }, { hit: k === 0 || k === 1, width: 1 });
            E.line({ x: a.x, y }, { x: b.x, y }, { hit: k === 0 || k === 1, width: 1 });
        });
        E.line(a, b, { dash: [4, 4], hit: false }); E.line({ x: a.x, y: b.y }, { x: b.x, y: a.y }, { dash: [4, 4], hit: false });
    });
    tool('gannsq', 'Gann Square', 'gannsq', 2, (E, P) => {
        const [a, b] = P;
        E.rectStroke(a, b);
        [1 / 3, 2 / 3].forEach(k => {
            E.line({ x: a.x + (b.x - a.x) * k, y: a.y }, { x: a.x + (b.x - a.x) * k, y: b.y }, { hit: false, width: 1 });
            E.line({ x: a.x, y: a.y + (b.y - a.y) * k }, { x: b.x, y: a.y + (b.y - a.y) * k }, { hit: false, width: 1 });
        });
        E.line(a, b, { hit: false }); E.line({ x: a.x, y: b.y }, { x: b.x, y: a.y }, { hit: false });
        const m = mid(a, b);
        [[a.x, a.y], [b.x, a.y], [a.x, b.y], [b.x, b.y]].forEach(([x, y]) => {
            E.line({ x, y }, { x: m.x, y: y === a.y ? b.y : a.y }, { dash: [3, 3], hit: false, width: 1 });
        });
    });
    tool('gannfan', 'Gann Fan', 'gannfan', 2, (E, P) => {
        const [a, b] = P, dx = b.x - a.x, dy = b.y - a.y;
        [[1, 8], [1, 4], [1, 3], [1, 2], [1, 1], [2, 1], [3, 1], [4, 1], [8, 1]].forEach(([p, t], i) => {
            const end = { x: a.x + dx * (t >= p ? 1 : p / t) / 1, y: a.y + dy * (t >= p ? p / t : 1) };
            E.ray(a, end, { color: COLORS[i % COLORS.length], hit: p === 1 && t === 1 });
            if (i % 2 === 0) E.text(`${p}x${t}`, end.x + 3, end.y, { color: COLORS[i % COLORS.length] });
        });
    });

    // ── patterns ──
    const ratio = (a, b, c) => { const r = Math.abs((c.p - b.p) / ((b.p - a.p) || 1e-9)); return r.toFixed(3); };
    function harmonic(E, P, d, labels) {
        if (P.length >= 3) E.fillPoly([P[0], P[1], P[2]], 0.12);
        if (P.length >= 5) E.fillPoly([P[2], P[3], P[4]], 0.12);
        E.path(P);
        if (P.length >= 3) { E.line(P[0], P[2], { dash: [4, 4], hit: false }); E.text(ratio(d[0], d[1], d[2]), (P[0].x + P[2].x) / 2, (P[0].y + P[2].y) / 2, { align: 'center', box: true }); }
        if (P.length >= 4) { E.line(P[1], P[3], { dash: [4, 4], hit: false }); E.text(ratio(d[1], d[2], d[3]), (P[1].x + P[3].x) / 2, (P[1].y + P[3].y) / 2, { align: 'center', box: true }); }
        if (P.length >= 5) {
            E.line(P[2], P[4], { dash: [4, 4], hit: false }); E.text(ratio(d[2], d[3], d[4]), (P[2].x + P[4].x) / 2, (P[2].y + P[4].y) / 2, { align: 'center', box: true });
            E.line(P[0], P[4], { dash: [4, 4], hit: false });
            E.text(Math.abs((d[4].p - d[1].p) / ((d[1].p - d[0].p) || 1e-9)).toFixed(3), (P[0].x + P[4].x) / 2, (P[0].y + P[4].y) / 2, { align: 'center', box: true });
        }
        E.pointLabels(P, labels);
    }
    tool('xabcd', 'XABCD Pattern', 'xabcd', 5, (E, P, d) => harmonic(E, P, d, ['X', 'A', 'B', 'C', 'D']));
    tool('cypher', 'Cypher Pattern', 'xabcd', 5, (E, P, d) => harmonic(E, P, d, ['X', 'A', 'B', 'C', 'D']));
    tool('abcd', 'ABCD Pattern', 'abcd', 4, (E, P, d) => {
        E.path(P);
        if (P.length >= 3) { E.line(P[0], P[2], { dash: [4, 4], hit: false }); E.text(ratio(d[0], d[1], d[2]), (P[0].x + P[2].x) / 2, (P[0].y + P[2].y) / 2, { align: 'center', box: true }); }
        if (P.length >= 4) { E.line(P[1], P[3], { dash: [4, 4], hit: false }); E.text(ratio(d[1], d[2], d[3]), (P[1].x + P[3].x) / 2, (P[1].y + P[3].y) / 2, { align: 'center', box: true }); }
        E.pointLabels(P, ['A', 'B', 'C', 'D']);
    });
    tool('hs', 'Head and Shoulders', 'hs', 7, (E, P) => {
        E.path(P);
        if (P.length >= 5) E.xline(P[2], P[4], { dash: [5, 4], color: '#f0b90b' });
        if (P.length >= 3) E.fillPoly(P.slice(0, 3), 0.1);
        if (P.length >= 5) E.fillPoly(P.slice(2, 5), 0.1);
        if (P.length >= 7) E.fillPoly(P.slice(4, 7), 0.1);
        E.pointLabels(P, ['', 'Left shoulder', '', 'Head', '', 'Right shoulder', '']);
    });
    tool('tripat', 'Triangle Pattern', 'tripat', 4, (E, P) => {
        E.path(P);
        if (P.length >= 3) E.ray(P[0], P[2], { dash: [5, 4] });
        if (P.length >= 4) { E.ray(P[1], P[3], { dash: [5, 4] }); E.fillPoly(P, 0.08); }
        E.pointLabels(P, ['A', 'B', 'C', 'D']);
    });
    tool('drives', 'Three Drives Pattern', 'drives', 7, (E, P, d) => {
        E.path(P);
        for (let i = 2; i < P.length; i += 2) E.text(ratio(d[i - 2], d[i - 1], d[i]), P[i].x, P[i].y + (P[i].y > P[i - 1].y ? 16 : -10), { align: 'center', box: true });
        E.pointLabels(P, ['', '1', '', '2', '', '3', '']);
    });
    const wave = (labels, color) => (E, P) => { E.path(P, { color: E.color }); E.pointLabels(P, labels, true); };
    tool('ew5', 'Elliott Impulse Wave (12345)', 'ew', 6, wave(['0', '1', '2', '3', '4', '5']));
    tool('ewabc', 'Elliott Correction Wave (ABC)', 'ewabc', 4, wave(['0', 'A', 'B', 'C']));
    tool('ewtri', 'Elliott Triangle Wave (ABCDE)', 'ew', 6, wave(['0', 'A', 'B', 'C', 'D', 'E']));
    tool('ewwxy', 'Elliott Double Combo Wave (WXY)', 'ewabc', 4, wave(['0', 'W', 'X', 'Y']));
    tool('ewwxyxz', 'Elliott Triple Combo Wave (WXYXZ)', 'ew', 6, wave(['0', 'W', 'X', 'Y', 'X', 'Z']));

    // ── cycles ──
    tool('cyclic', 'Cyclic Lines', 'cyclic', 2, (E, P) => {
        const u = P[1].x - P[0].x;
        if (Math.abs(u) < 2) { E.line({ x: P[0].x, y: 0 }, { x: P[0].x, y: E.h }); return; }
        for (let k = 0; k < 200; k++) {
            const x = P[0].x + u * k;
            if ((u > 0 && x > E.w) || (u < 0 && x < 0)) break;
            E.line({ x, y: 0 }, { x, y: E.h }, { hit: k < 2, width: k < 2 ? 2 : 1 });
        }
    });
    tool('tcycle', 'Time Cycles', 'tcycle', 2, (E, P) => {
        const u = P[1].x - P[0].x, y = P[0].y;
        if (Math.abs(u) < 2) return;
        for (let k = 0; k < 100; k++) {
            const x0 = P[0].x + u * k, x1 = x0 + u;
            if ((u > 0 && x0 > E.w) || (u < 0 && x0 < 0)) break;
            const cx = (x0 + x1) / 2, r = Math.abs(u) / 2;
            E.c.beginPath(); E.c.ellipse(cx, y, r, Math.min(r, Math.abs(P[1].y - y) || r), 0, Math.PI, 2 * Math.PI); E.c.stroke();
            if (k < 1) E.hitCircle(cx, y, r);
        }
    });
    tool('sine', 'Sine Line', 'sine', 2, (E, P) => {
        const half = P[1].x - P[0].x, A = (P[1].y - P[0].y) / 2, cy = (P[0].y + P[1].y) / 2;
        if (Math.abs(half) < 2) return;
        const pts = [];
        for (let x = 0; x <= E.w; x += 3) pts.push({ x, y: cy - A * Math.cos(Math.PI * (x - P[0].x) / half) });
        E.path(pts, { hitEvery: 4 });
    });

    // ── forecasting & measure ──
    function position(E, P, d, long) {
        const [e, t] = P, s = P[2] || { x: t.x, y: e.y + (e.y - t.y) / 2 };
        const ds = d[2] || { p: d[0].p - (d[1].p - d[0].p) / 2 };
        const x0 = Math.min(e.x, t.x), x1 = Math.max(e.x, t.x, x0 + 40), w = x1 - x0;
        E.fillRect(x0, e.y, w, t.y - e.y, '#0ecb81', 0.18); E.fillRect(x0, e.y, w, s.y - e.y, '#f6465d', 0.18);
        E.line({ x: x0, y: e.y }, { x: x1, y: e.y }, { color: '#94a3b8' });
        E.line({ x: x0, y: t.y }, { x: x1, y: t.y }, { color: '#0ecb81', width: 1 });
        E.line({ x: x0, y: s.y }, { x: x1, y: s.y }, { color: '#f6465d', width: 1 });
        E.hitPoly([{ x: x0, y: Math.min(t.y, s.y) }, { x: x1, y: Math.min(t.y, s.y) }, { x: x1, y: Math.max(t.y, s.y) }, { x: x0, y: Math.max(t.y, s.y) }]);
        const tp = d[1].p - d[0].p, sl = ds.p - d[0].p, rr = Math.abs(sl) ? Math.abs(tp / sl) : 0;
        E.text(`Target ${E.fmt(d[1].p)} (${E.pct(tp, d[0].p)})`, x0 + w / 2, t.y + (long ? -6 : 14), { align: 'center', box: true, color: '#0ecb81' });
        E.text(`Stop ${E.fmt(ds.p)} (${E.pct(sl, d[0].p)})`, x0 + w / 2, s.y + (long ? 14 : -6), { align: 'center', box: true, color: '#f6465d' });
        E.text(`${long ? 'Long' : 'Short'} · R:R ${rr.toFixed(2)}`, x0 + w / 2, e.y - 4, { align: 'center', box: true });
    }
    const posInit = long => (pts) => {
        if (pts.length === 2) { const e = pts[0], t = pts[1]; pts.push({ t: t.t, p: e.p - (t.p - e.p) / 2 }); }
        return pts;
    };
    tool('long', 'Long Position', 'long', 2, (E, P, d) => position(E, P, d, true), { finish: posInit(true), color: '#0ecb81' });
    tool('short', 'Short Position', 'short', 2, (E, P, d) => position(E, P, d, false), { finish: posInit(false), color: '#f6465d' });
    function measure(E, P, d, price, date) {
        const [a, b] = P, up = d[1].p >= d[0].p, col = up ? '#2962ff' : '#f6465d';
        E.fillRect(a.x, a.y, b.x - a.x, b.y - a.y, col, 0.15);
        E.hitPoly([a, { x: b.x, y: a.y }, b, { x: a.x, y: b.y }]);
        if (price) E.arrowLine({ x: (a.x + b.x) / 2, y: a.y }, { x: (a.x + b.x) / 2, y: b.y }, col);
        if (date) E.arrowLine({ x: a.x, y: (a.y + b.y) / 2 }, { x: b.x, y: (a.y + b.y) / 2 }, col);
        const dp = d[1].p - d[0].p, lines = [];
        if (price) lines.push(`${E.fmt(dp, true)} (${E.pct(dp, d[0].p)})`);
        if (date) lines.push(`${Math.round(E.bars(d[0].t, d[1].t))} bars, ${E.span(d[0].t, d[1].t)}`);
        E.box(lines, (a.x + b.x) / 2, Math.max(a.y, b.y) + 8, 'c', col);
    }
    tool('prange', 'Price Range', 'prange', 2, (E, P, d) => measure(E, P, d, true, false));
    tool('drange', 'Date Range', 'drange', 2, (E, P, d) => measure(E, P, d, false, true));
    tool('dprange', 'Date and Price Range', 'dprange', 2, (E, P, d) => measure(E, P, d, true, true));
    tool('ruler', 'Ruler', 'ruler', 2, (E, P, d) => measure(E, P, d, true, true), { temp: true });
    tool('zoom', 'Zoom In', 'zoom', 2, (E, P) => { E.fillRect(P[0].x, 0, P[1].x - P[0].x, E.h, '#2962ff', 0.12); }, { temp: true });

    // ── brushes, arrows, shapes ──
    tool('brush', 'Brush', 'brush', 0, (E, P) => E.path(P, { smooth: true, hitEvery: 2 }));
    tool('highlighter', 'Highlighter', 'highlighter', 0, (E, P) => E.path(P, { smooth: true, width: 14, alpha: 0.35, hitEvery: 2, cap: 'butt' }), { color: '#f0b90b' });
    tool('amarker', 'Arrow Marker', 'amarker', 2, (E, P) => {
        const [a, b] = P, ang = Math.atan2(b.y - a.y, b.x - a.x), L = dist(a, b), W = Math.max(6, Math.min(16, L / 6));
        const rot = (x, y) => ({ x: a.x + x * Math.cos(ang) - y * Math.sin(ang), y: a.y + x * Math.sin(ang) + y * Math.cos(ang) });
        const poly = [rot(0, -W / 3), rot(L - W * 1.6, -W / 3), rot(L - W * 1.6, -W), rot(L, 0), rot(L - W * 1.6, W), rot(L - W * 1.6, W / 3), rot(0, W / 3)];
        E.fillPoly(poly, 0.9); E.hitPoly(poly);
    });
    tool('arrow', 'Arrow', 'arrow', 2, (E, P) => E.arrowLine(P[0], P[1], E.color, true));
    const glyph = (dir, col) => (E, P) => {
        const { x, y } = P[0], s = 11, poly = {
            up: [[0, 0], [s, s], [s / 2.4, s], [s / 2.4, 2.2 * s], [-s / 2.4, 2.2 * s], [-s / 2.4, s], [-s, s]],
            down: [[0, 0], [s, -s], [s / 2.4, -s], [s / 2.4, -2.2 * s], [-s / 2.4, -2.2 * s], [-s / 2.4, -s], [-s, -s]],
            left: [[0, 0], [s, -s], [s, -s / 2.4], [2.2 * s, -s / 2.4], [2.2 * s, s / 2.4], [s, s / 2.4], [s, s]],
            right: [[0, 0], [-s, -s], [-s, -s / 2.4], [-2.2 * s, -s / 2.4], [-2.2 * s, s / 2.4], [-s, s / 2.4], [-s, s]],
        }[dir].map(([dx, dy]) => ({ x: x + dx, y: y + dy }));
        E.fillPoly(poly, 1, E.colorSet ? E.color : col); E.hitPoly(poly);
    };
    tool('aup', 'Arrow Mark Up', 'aup', 1, glyph('up', '#0ecb81'), { color: '#0ecb81' });
    tool('adown', 'Arrow Mark Down', 'adown', 1, glyph('down', '#f6465d'), { color: '#f6465d' });
    tool('aleft', 'Arrow Mark Left', 'aleft', 1, glyph('left', '#2962ff'));
    tool('aright', 'Arrow Mark Right', 'aright', 1, glyph('right', '#2962ff'));
    tool('rect', 'Rectangle', 'rect', 2, (E, P) => { E.fillRect(P[0].x, P[0].y, P[1].x - P[0].x, P[1].y - P[0].y, E.color, 0.15); E.rectStroke(P[0], P[1]); E.hitPoly([P[0], { x: P[1].x, y: P[0].y }, P[1], { x: P[0].x, y: P[1].y }]); });
    tool('rrect', 'Rotated Rectangle', 'rrect', 3, (E, P) => {
        const [a, b] = P, c = P[2] || b, dx = b.x - a.x, dy = b.y - a.y, L = Math.hypot(dx, dy) || 1;
        const nx = -dy / L, ny = dx / L, h = (c.x - a.x) * nx + (c.y - a.y) * ny;
        const poly = [a, b, { x: b.x + nx * h, y: b.y + ny * h }, { x: a.x + nx * h, y: a.y + ny * h }];
        E.fillPoly(poly, 0.15); E.path(poly.concat([a])); E.hitPoly(poly);
    });
    tool('path', 'Path', 'path', -1, (E, P) => { E.path(P); if (P.length > 1) E.arrowHead(P[P.length - 2], P[P.length - 1], E.color); });
    tool('circle', 'Circle', 'circle', 2, (E, P) => { const r = dist(P[0], P[1]); E.c.fillStyle = alpha(E.color, 0.15); E.c.beginPath(); E.c.arc(P[0].x, P[0].y, r, 0, 2 * Math.PI); E.c.fill(); E.circle(P[0].x, P[0].y, r, { fillHit: true }); });
    tool('ellipse', 'Ellipse', 'ellipse', 2, (E, P) => {
        const c = mid(P[0], P[1]), rx = Math.abs(P[1].x - P[0].x) / 2, ry = Math.abs(P[1].y - P[0].y) / 2;
        E.c.fillStyle = alpha(E.color, 0.15); E.c.beginPath(); E.c.ellipse(c.x, c.y, rx || 1, ry || 1, 0, 0, 2 * Math.PI); E.c.fill(); E.c.stroke();
        E.hitPoly([{ x: c.x - rx, y: c.y }, { x: c.x, y: c.y - ry }, { x: c.x + rx, y: c.y }, { x: c.x, y: c.y + ry }]);
    });
    tool('polyline', 'Polyline', 'polyline', -1, (E, P) => E.path(P));
    tool('triangle', 'Triangle', 'triangle', 3, (E, P) => { E.fillPoly(P, 0.15); E.path(P.concat(P.length === 3 ? [P[0]] : [])); if (P.length === 3) E.hitPoly(P); });

    // ── text & notes ──
    tool('text', 'Text', 'text', 1, (E, P, d, D) => E.text(D.text || 'Text', P[0].x, P[0].y, { size: 14, color: E.color, hitBox: true }), { text: true });
    tool('atext', 'Anchored Text', 'atext', 1, (E, P, d, D) => E.text(D.text || 'Text', P[0].x, P[0].y, { size: 14, color: E.color, hitBox: true }), { text: true, anchored: true });
    tool('note', 'Note', 'note', 1, (E, P, d, D) => { E.line(P[0], { x: P[0].x, y: P[0].y - 18 }, { hit: false }); E.dot(P[0]); E.text(D.text || 'Note', P[0].x, P[0].y - 24, { align: 'center', box: true, size: 12, hitBox: true, fill: alpha(E.color, 0.9), color: '#fff' }); }, { text: true });
    tool('pnote', 'Price Note', 'pnote', 2, (E, P, d) => { E.line(P[0], P[1]); E.dot(P[0]); E.text(E.fmt(d[0].p), P[1].x, P[1].y, { align: 'center', box: true, size: 12, hitBox: true, fill: alpha(E.color, 0.9), color: '#fff' }); });
    tool('pin', 'Pin', 'pin', 1, (E, P, d, D) => {
        const { x, y } = P[0], c = E.c;
        c.fillStyle = E.color; c.beginPath(); c.moveTo(x, y); c.bezierCurveTo(x - 12, y - 14, x - 10, y - 30, x, y - 30); c.bezierCurveTo(x + 10, y - 30, x + 12, y - 14, x, y); c.fill();
        c.fillStyle = '#fff'; c.beginPath(); c.arc(x, y - 20, 4, 0, 7); c.fill();
        E.hitRect(x - 11, y - 31, 22, 31);
        if (D.text && (E.selected || E.hover)) E.text(D.text, x, y - 38, { align: 'center', box: true });
    }, { text: true });
    tool('callout', 'Callout', 'callout', 2, (E, P, d, D) => { E.line(P[0], P[1], { hit: false }); E.text(D.text || 'Callout', P[1].x, P[1].y, { align: 'center', box: true, size: 12, hitBox: true, fill: alpha(E.color, 0.9), color: '#fff' }); }, { text: true });
    tool('comment', 'Comment', 'comment', 1, (E, P, d, D) => {
        const r = E.text(D.text || 'Comment', P[0].x + 6, P[0].y - 18, { box: true, size: 12, hitBox: true, fill: alpha(E.color, 0.9), color: '#fff', radius: 10 });
        E.fillPoly([{ x: P[0].x, y: P[0].y }, { x: P[0].x + 8, y: P[0].y - 12 }, { x: P[0].x + 16, y: P[0].y - 12 }], 0.9);
        return r;
    }, { text: true });
    tool('plabel', 'Price Label', 'plabel', 1, (E, P, d) => {
        const { x, y } = P[0];
        E.fillPoly([{ x, y }, { x: x + 8, y: y - 12 }, { x: x + 8, y: y - 28 }, { x: x - 8, y: y - 28 }, { x: x - 8, y: y - 12 }], 0.95);
        E.text(E.fmt(d[0].p), x + 12, y - 16, { size: 12, box: true, fill: alpha(E.color, 0.95), color: '#fff', hitBox: true });
    });
    tool('signpost', 'Signpost', 'signpost', 1, (E, P, d, D) => {
        const { x, y } = P[0];
        E.line({ x, y }, { x, y: y - 40 });
        E.text(D.text || '★', x, y - 46, { align: 'center', box: true, size: 12, hitBox: true, fill: alpha(E.color, 0.9), color: '#fff', radius: 12 });
    }, { text: true });
    tool('flag', 'Flag Mark', 'flag', 1, (E, P) => {
        const { x, y } = P[0];
        E.line({ x, y }, { x, y: y - 28 });
        E.fillPoly([{ x, y: y - 28 }, { x: x + 18, y: y - 28 }, { x: x + 13, y: y - 22 }, { x: x + 18, y: y - 16 }, { x, y: y - 16 }], 0.95);
        E.hitRect(x - 4, y - 30, 24, 30);
    });
    const EMO_FONT = '"Apple Color Emoji", "Segoe UI Emoji", "Noto Color Emoji", system-ui, sans-serif';
    const emoSize = D => 16 + (D.w || 2) * 6;
    tool('emoji', 'Emoji', 'smile', 1, (E, P, d, D) => {
        const z = emoSize(D);
        E.c.font = `${z}px ${EMO_FONT}`; E.c.textAlign = 'center'; E.c.textBaseline = 'middle';
        E.c.fillText(D.glyph || '🙂', P[0].x, P[0].y); E.hitRect(P[0].x - z / 2 - 2, P[0].y - z / 2 - 2, z + 4, z + 4);
    }, { pick: true });
    tool('sticker', 'Sticker', 'comment', 1, (E, P, d, D) => {
        const S = STICKERS.find(x => x.id === D.sticker) || STICKERS[0], z = 8 + (D.w || 2) * 3;
        E.c.save(); E.c.shadowColor = 'rgba(0,0,0,.35)'; E.c.shadowBlur = 8; E.c.shadowOffsetY = 2;
        E.text(S.text, P[0].x, P[0].y, { align: 'center', box: true, size: z, fill: D.color || S.bg, color: S.fg, radius: z, hitBox: true });
        E.c.restore();
    }, { pick: true });
    tool('icon', 'Icon', 'star', 1, (E, P, d, D) => {
        const z = 14 + (D.w || 2) * 6, k = z / 24, c = E.c;
        c.save(); c.translate(P[0].x - z / 2, P[0].y - z / 2); c.scale(k, k);
        c.strokeStyle = E.color; c.lineWidth = 2; c.lineCap = 'round'; c.lineJoin = 'round';
        try { c.stroke(new Path2D(I[D.icon] || I.star)); } catch (e) {}
        c.restore(); E.hitRect(P[0].x - z / 2, P[0].y - z / 2, z, z);
    }, { pick: true });
    EMOJI.forEach(em => tool('emo:' + em, em, 'emoji', 1, (E, P) => {
        E.c.font = '26px system-ui, "Apple Color Emoji", "Segoe UI Emoji", sans-serif'; E.c.textAlign = 'center'; E.c.textBaseline = 'middle';
        E.c.fillText(em, P[0].x, P[0].y); E.hitRect(P[0].x - 15, P[0].y - 15, 30, 30);
    }, { glyph: em }));

    const STYLE_ID = 'px-draw-style';
    const CSS = `
    .pxd-rail{position:absolute;left:0;top:0;bottom:0;width:46px;z-index:20;display:flex;flex-direction:column;align-items:center;gap:2px;padding:6px 0 30px;overflow-y:auto;scrollbar-width:none;background:var(--px-panel,#15191e);border-right:1px solid var(--px-line,#262c34);transition:transform .2s}
    .pxd-rail::-webkit-scrollbar{display:none}
    .pxd-rail.off{transform:translateX(-46px)}
    .pxd-b{position:relative;flex:none;width:38px;height:38px;border-radius:9px;display:grid;place-items:center;color:var(--px-text,#eaecef);background:none;border:0;cursor:pointer}
    .pxd-b:hover{background:var(--px-hover,rgba(255,255,255,.06))}
    .pxd-b.on{color:#2962ff}.pxd-b.tog.on{background:#2962ff;color:#fff}
    .pxd-b.grp::after{content:'';position:absolute;right:3px;bottom:3px;border:3px solid transparent;border-right-color:currentColor;border-bottom-color:currentColor;opacity:.45}
    .pxd-sep{flex:none;width:30px;height:1px;background:var(--px-line,#262c34);margin:4px 0}
    .pxd-handle{position:absolute;left:46px;bottom:34px;z-index:21;width:16px;height:34px;border-radius:0 8px 8px 0;display:grid;place-items:center;background:var(--px-panel,#15191e);border:1px solid var(--px-line,#262c34);border-left:0;color:var(--px-dim,#929aa5);cursor:pointer;padding:0;transition:left .2s}
    .pxd-handle.off{left:0}
    .pxd-cv{position:absolute;left:46px;top:0;width:calc(100% - 46px);height:calc(100% - 28px);display:block;z-index:8;pointer-events:none}
    .pxd-cv.off{left:0;width:100%}
    .pxd-cv.act{pointer-events:auto;touch-action:none;cursor:crosshair}
    .pxd-cv.erase{cursor:not-allowed}
    .pxd-menu{position:absolute;left:50px;top:6px;z-index:40;width:290px;max-height:calc(100% - 12px);overflow-y:auto;border-radius:12px;background:var(--px-panel,#1c2127);border:1px solid var(--px-line,#262c34);box-shadow:0 18px 40px rgba(0,0,0,.45);padding:6px 0}
    .pxd-menu h6{margin:8px 14px 4px;font-size:11px;font-weight:600;letter-spacing:.08em;text-transform:uppercase;color:var(--px-mute,#6b7280)}
    .pxd-menu hr{border:0;border-top:1px solid var(--px-line,#262c34);margin:6px 0}
    .pxd-it{display:flex;align-items:center;gap:12px;width:100%;padding:8px 12px 8px 14px;font-size:14px;color:var(--px-text,#eaecef);background:none;border:0;cursor:pointer;text-align:left}
    .pxd-it:hover{background:var(--px-hover,rgba(255,255,255,.06))}
    .pxd-it.on{color:#2962ff}
    .pxd-it .nm{flex:1}.pxd-it .em{font-size:20px;width:22px;text-align:center}
    .pxd-it .st{color:var(--px-mute,#6b7280);padding:4px;border-radius:6px}.pxd-it .st.on{color:#f0b90b}.pxd-it .st.on svg{fill:#f0b90b}
    .pxd-emo{display:grid;grid-template-columns:repeat(6,1fr);gap:4px;padding:4px 10px 8px}
    .pxd-emo button{font-size:24px;height:44px;border-radius:9px;background:none;border:0;cursor:pointer}.pxd-emo button:hover{background:var(--px-hover,rgba(255,255,255,.06))}
    .pxd-scrim{display:none}
    .pxd-menu.emo{display:flex;flex-direction:column;width:360px;height:440px;padding:0;overflow:hidden}
    .pxd-pk-cats{flex:none;display:flex;justify-content:space-around;gap:2px;padding:6px 6px 0;border-bottom:1px solid var(--px-line,#262c34);overflow-x:auto;scrollbar-width:none}
    .pxd-pk-cats button{flex:1 0 34px;height:42px;display:grid;place-items:center;color:var(--px-dim,#929aa5);background:none;border:0;border-bottom:3px solid transparent;cursor:pointer}
    .pxd-pk-cats button.on{color:var(--px-text,#eaecef);border-bottom-color:#2962ff}
    .pxd-pk-body{flex:1;overflow-y:auto;overscroll-behavior:contain;padding:0 8px 8px}
    .pxd-pk-body h6{margin:12px 6px 6px}
    .pxd-pk-grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(40px,1fr));gap:2px}
    .pxd-pk-grid button{height:42px;font-size:27px;line-height:1;font-family:"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif;background:none;border:0;border-radius:10px;cursor:pointer;color:var(--px-text,#eaecef);display:grid;place-items:center}
    .pxd-pk-grid button:hover{background:var(--px-hover,rgba(255,255,255,.06))}.pxd-pk-grid button:active{transform:scale(.9)}
    .pxd-pk-grid.ic{grid-template-columns:repeat(auto-fill,minmax(48px,1fr))}.pxd-pk-grid.ic button{height:48px}
    .pxd-pk-stk{display:flex;flex-wrap:wrap;gap:8px;padding:2px 4px}
    .pxd-pk-stk button{background:none;border:0;padding:2px;cursor:pointer}.pxd-pk-stk button:active{transform:scale(.95)}
    .pxd-stk{display:inline-block;padding:7px 14px;border-radius:999px;font:700 13px/1.2 'PX Sans',system-ui,sans-serif;box-shadow:0 3px 10px rgba(0,0,0,.25);white-space:nowrap}
    .pxd-stk.mini{padding:2px 4px;font-size:8px;border-radius:5px;box-shadow:none}
    .pxd-em{font-family:"Apple Color Emoji","Segoe UI Emoji","Noto Color Emoji",sans-serif;line-height:1}
    .pxd-pk-tabs{flex:none;display:flex;justify-content:center;gap:26px;border-top:1px solid var(--px-line,#262c34);padding:0 0 env(safe-area-inset-bottom)}
    .pxd-pk-tabs button{height:46px;padding:0 4px;font-size:15px;font-weight:500;color:var(--px-text,#eaecef);background:none;border:0;border-bottom:3px solid transparent;cursor:pointer}
    .pxd-pk-tabs button.on{color:#2962ff;border-bottom-color:#2962ff}
    @media (max-width:767px){
      .pxd-scrim{display:block;position:fixed;inset:0;z-index:139;background:rgba(0,0,0,.5)}
      .pxd-menu{position:fixed;left:0;right:0;top:auto;bottom:0;width:auto;max-height:72vh;z-index:140;border-radius:18px 18px 0 0;padding:4px 0 calc(10px + env(safe-area-inset-bottom));animation:pxdUp .2s ease-out}
      .pxd-it{padding:11px 18px;font-size:16px}
      .pxd-menu.emo{width:auto;height:74vh;max-height:74vh;padding:0}
      .pxd-pk-grid{grid-template-columns:repeat(auto-fill,minmax(38px,1fr))}
    }
    .pxd-fav[hidden],.pxd-sel[hidden],.pxd-hint[hidden],.pxd-q[hidden]{display:none!important}
    .pxd-sel .sw{flex:none}
    @media (max-width:520px){.pxd-sel .sw{width:18px;height:18px;margin:0 1px}.pxd-sel .sw:nth-child(n+6){display:none}.pxd-sel .pxd-b{width:30px}}
    @keyframes pxdUp{from{transform:translateY(30px);opacity:.5}}
    .pxd-fav{position:absolute;bottom:36px;left:calc(50% + 23px);transform:translateX(-50%);z-index:22;display:flex;gap:2px;padding:3px;border-radius:10px;background:var(--px-panel,#15191e);border:1px solid var(--px-line,#262c34);box-shadow:0 6px 18px rgba(0,0,0,.25)}
    .pxd-fav .pxd-b{width:32px;height:32px}
    .pxd-bar{position:absolute;left:46px;right:0;bottom:0;height:28px;z-index:9;display:flex;align-items:center;gap:6px;padding:0 8px;font-size:12px;color:var(--px-dim,#929aa5);background:var(--px-panel,#15191e);border-top:1px solid var(--px-line,#262c34);transition:left .2s}
    .pxd-bar.off{left:0}
    .pxd-bar button,.pxd-bar select{background:none;border:0;color:inherit;font:inherit;cursor:pointer;padding:2px 6px;border-radius:6px}
    .pxd-bar button:hover{color:var(--px-text,#eaecef)}.pxd-bar button.on{color:#2962ff}
    .pxd-bar .clk{margin-left:auto;font-variant-numeric:tabular-nums;white-space:nowrap}
    .pxd-bar .sp{width:1px;height:14px;background:var(--px-line,#262c34)}
    .pxd-bar select option{background:#15191e;color:#eaecef}
    .pxd-q{position:absolute;left:56px;top:30px;z-index:7;display:flex;align-items:center;gap:6px;transition:left .2s}
    .pxd-q.off{left:10px}
    .pxd-q button{display:flex;flex-direction:column;align-items:center;min-width:88px;padding:5px 10px;border-radius:7px;border:0;color:#fff;cursor:pointer;font:600 14px/1.15 'PX Mono','JetBrains Mono',monospace}
    .pxd-q button small{font:600 10px/1 'PX Sans',system-ui;letter-spacing:.06em;margin-top:2px}
    .pxd-q .s{background:#f6465d}.pxd-q .b{background:#0ecb81}.pxd-q .sp{font:500 12px 'PX Mono',monospace;color:var(--px-dim,#929aa5);min-width:30px;text-align:center}
    @media (max-width:420px){.pxd-q button{min-width:76px;font-size:12.5px;padding:4px 8px}}
    .pxd-sel{position:absolute;bottom:36px;left:calc(50% + 23px);max-width:calc(100% - 56px);overflow-x:auto;scrollbar-width:none;transform:translateX(-50%);z-index:30;display:flex;align-items:center;gap:2px;padding:4px;border-radius:12px;background:var(--px-panel,#1c2127);border:1px solid var(--px-line,#262c34);box-shadow:0 10px 28px rgba(0,0,0,.4)}
    .pxd-sel .sw{width:22px;height:22px;border-radius:50%;border:2px solid transparent;cursor:pointer;margin:0 2px}
    .pxd-sel .sw.on{border-color:var(--px-text,#fff)}
    .pxd-sel .pxd-b{width:32px;height:32px}
    .pxd-sel .wd{font:600 11px 'PX Mono',monospace;width:32px}
    .pxd-hint{position:absolute;top:58px;left:50%;transform:translateX(-50%);z-index:25;padding:6px 12px;border-radius:999px;font-size:12px;font-weight:600;background:rgba(41,98,255,.95);color:#fff;white-space:nowrap;display:flex;gap:10px;align-items:center}
    .pxd-hint{pointer-events:none;max-width:calc(100% - 56px);overflow:hidden;text-overflow:ellipsis}.pxd-hint span{overflow:hidden;text-overflow:ellipsis}.pxd-hint button{pointer-events:auto;background:rgba(255,255,255,.2);border:0;color:#fff;border-radius:999px;padding:2px 10px;font:inherit;cursor:pointer}
    `;

    function mount(o) {
        if (!document.getElementById(STYLE_ID)) { const s = document.createElement('style'); s.id = STYLE_ID; s.textContent = CSS; document.head.appendChild(s); }
        const pane = o.pane, host = o.host;
        const LS = (k, v) => { try { if (v === undefined) return JSON.parse(localStorage.getItem('pxd:' + k) || 'null'); localStorage.setItem('pxd:' + k, JSON.stringify(v)); } catch (e) { return null; } };
        const st = {
            tool: null, cursor: 'cross', draft: null, sel: null, hover: null, drag: null,
            magnet: !!LS('magnet'), stay: !!LS('stay'), lockAll: false, hidden: false,
            favs: LS('favs') || ['trend', 'hline', 'fibret', 'rect'], last: LS('last') || {}, rail: LS('rail') !== false,
            list: [], sym: null, lastPick: LS('lastPick') || { k: 'emoji', v: '😀' }, recent: LS('recentEmo') || [], pickTab: 'emoji', pending: null, undo: [], redo: [], dirty: true, sig: '', temp: null,
        };

        // ── DOM ──
        const rail = document.createElement('div'); rail.className = 'pxd-rail';
        const handle = document.createElement('button'); handle.type = 'button'; handle.className = 'pxd-handle'; handle.setAttribute('aria-label', 'Show or hide drawing tools');
        const cv = document.createElement('canvas'); cv.className = 'pxd-cv';
        const bar = document.createElement('div'); bar.className = 'pxd-bar';
        const quote = document.createElement('div'); quote.className = 'pxd-q';
        const fav = document.createElement('div'); fav.className = 'pxd-fav';
        const selbar = document.createElement('div'); selbar.className = 'pxd-sel'; selbar.hidden = true;
        const hint = document.createElement('div'); hint.className = 'pxd-hint'; hint.hidden = true;
        pane.append(rail, handle, cv, bar, quote, fav, selbar, hint);
        pane.classList.add('pxd-on');
        const ctx = cv.getContext('2d');

        // chart sits right of the rail and above the bottom bar
        const hostCss = () => { host.style.position = 'absolute'; host.style.left = st.rail ? '46px' : '0'; host.style.right = '0'; host.style.top = '0'; host.style.bottom = '28px'; host.style.width = 'auto'; host.style.height = 'auto'; };
        hostCss();

        const btn = (k, title, cls = '') => `<button type="button" class="pxd-b ${cls}" data-k="${k}" title="${title}" aria-label="${title}">${svg(T[k] ? T[k].icon : k)}</button>`;
        function renderRail() {
            const g = GROUPS.map(G => {
                const lastId = st.last[G.id] || G.cats[0][1][0], t = T[lastId];
                const on = st.tool && G.cats.some(c => c[1].includes(st.tool));
                const pk = G.id === 'emo' ? st.lastPick : null;
                const ic = pk ? pickIcon(pk, 19) : t && t.glyph ? `<span style="font-size:19px">${t.glyph}</span>` : svg(t ? t.icon : G.icon);
                const on2 = G.id === 'emo' ? ['emoji', 'sticker', 'icon'].includes(st.tool) || (st.tool || '').startsWith('emo:') : on;
                return `<button type="button" class="pxd-b grp${on2 ? ' on' : ''}" data-g="${G.id}" title="${G.title}" aria-label="${G.title}">${ic}</button>`;
            }).join('');
            rail.innerHTML =
                `<button type="button" class="pxd-b${!st.tool ? ' on' : ''}" data-cur="1" title="Cursor: ${st.cursor === 'erase' ? 'eraser' : st.cursor === 'arrow' ? 'arrow' : 'cross'}" aria-label="Cursor">${svg(st.cursor === 'erase' ? 'eraser' : st.cursor === 'arrow' ? 'arrowcur' : 'cursor')}</button>` + g +
                '<span class="pxd-sep"></span>' + btn('ruler', 'Measure', st.tool === 'ruler' ? 'on' : '') + btn('zoom', 'Zoom in', st.tool === 'zoom' ? 'on' : '') +
                '<span class="pxd-sep"></span>' +
                `<button type="button" class="pxd-b tog${st.magnet ? ' on' : ''}" data-x="magnet" title="Magnet: snap to open / high / low / close" aria-label="Magnet">${svg('magnet')}</button>` +
                `<button type="button" class="pxd-b tog${st.stay ? ' on' : ''}" data-x="stay" title="Stay in drawing mode" aria-label="Stay in drawing mode">${svg('staydraw')}</button>` +
                `<button type="button" class="pxd-b tog${st.lockAll ? ' on' : ''}" data-x="lock" title="Lock all drawings" aria-label="Lock all drawings">${svg(st.lockAll ? 'lock' : 'unlock')}</button>` +
                `<button type="button" class="pxd-b tog${st.hidden ? ' on' : ''}" data-x="hide" title="Hide all drawings" aria-label="Hide all drawings">${svg(st.hidden ? 'eyeoff' : 'eye')}</button>` +
                '<span class="pxd-sep"></span>' +
                `<button type="button" class="pxd-b" data-x="undo" title="Undo" aria-label="Undo"${st.undo.length ? '' : ' style="opacity:.35"'}>${svg('undo')}</button>` +
                `<button type="button" class="pxd-b" data-x="redo" title="Redo" aria-label="Redo"${st.redo.length ? '' : ' style="opacity:.35"'}>${svg('redo')}</button>` +
                `<button type="button" class="pxd-b" data-x="clear" title="Remove all drawings" aria-label="Remove all drawings">${svg('trash')}</button>`;
            const off = !st.rail;
            [rail, cv, bar, quote].forEach(el => el.classList.toggle('off', off));
            handle.classList.toggle('off', off);
            handle.innerHTML = svg(off ? 'chevr' : 'chevl', 14);
            hostCss();
            renderFav();
        }
        function renderFav() {
            const f = st.favs.filter(k => T[k]);
            fav.hidden = !f.length || !!st.sel || window.innerWidth < 380;
            fav.innerHTML = f.map(k => T[k].glyph ? `<button type="button" class="pxd-b${st.tool === k ? ' on' : ''}" data-k="${k}" title="${T[k].name}"><span style="font-size:17px">${T[k].glyph}</span></button>` : btn(k, T[k].name, st.tool === k ? 'on' : '')).join('');
        }

        // ── tool lists ──
        let menu = null, scrim = null;
        function closeMenu() { if (menu) menu.remove(); if (scrim) scrim.remove(); menu = scrim = null; }
        function openMenu(gid, anchor) {
            closeMenu();
            menu = document.createElement('div'); menu.className = 'pxd-menu'; menu.setAttribute('role', 'menu');
            if (gid === 'cur') {
                menu.innerHTML = '<h6>Cursors</h6>' + [['cross', 'Cross', 'cursor'], ['arrow', 'Arrow', 'arrowcur'], ['erase', 'Eraser', 'eraser']].map(([k, n, ic]) =>
                    `<button type="button" class="pxd-it${st.cursor === k ? ' on' : ''}" data-cur="${k}">${svg(ic, 22)}<span class="nm">${n}</span></button>`).join('');
            } else if (gid === 'emo') {
                menu.classList.add('emo'); renderPicker();
            } else {
                const G = GROUPS.find(x => x.id === gid);
                menu.innerHTML = G.cats.map(([cat, ids], i) => (i ? '<hr>' : '') + `<h6>${cat}</h6>` + (gid === 'emo'
                    ? '<div class="pxd-emo">' + ids.map(k => `<button type="button" data-t="${k}" title="${T[k].name}">${T[k].glyph}</button>`).join('') + '</div>'
                    : ids.map(k => `<button type="button" class="pxd-it${st.tool === k ? ' on' : ''}" data-t="${k}">${svg(T[k].icon, 22)}<span class="nm">${T[k].name}</span><span class="st${st.favs.includes(k) ? ' on' : ''}" data-fav="${k}" role="button" aria-label="Favourite">${svg('star', 18)}</span></button>`).join(''))).join('');
            }
            if (window.innerWidth < 768) { scrim = document.createElement('div'); scrim.className = 'pxd-scrim'; scrim.onclick = closeMenu; document.body.append(scrim, menu); }
            else { pane.appendChild(menu); const r = anchor.getBoundingClientRect(), pr = pane.getBoundingClientRect(); menu.style.top = Math.max(6, Math.min(r.top - pr.top, pr.height - menu.offsetHeight - 6)) + 'px'; }
            menu.addEventListener('click', e => {
                const f = e.target.closest('[data-fav]');
                if (f) {
                    e.stopPropagation();
                    const k = f.dataset.fav;
                    st.favs = st.favs.includes(k) ? st.favs.filter(x => x !== k) : st.favs.concat(k);
                    LS('favs', st.favs); f.classList.toggle('on', st.favs.includes(k)); renderFav();
                    return;
                }
                const c = e.target.closest('[data-cur]');
                if (c) { st.cursor = c.dataset.cur; setTool(null); closeMenu(); return; }
                const tab = e.target.closest('[data-ptab]');
                if (tab) { e.stopPropagation(); st.pickTab = tab.dataset.ptab; renderPicker(); return; }
                const cat = e.target.closest('[data-pcat]');
                if (cat) {
                    e.stopPropagation();
                    const body = menu.querySelector('.pxd-pk-body'), sec = menu.querySelector(`[data-sec="${cat.dataset.pcat}"]`);
                    if (body && sec) body.scrollTo({ top: sec.offsetTop - body.offsetTop, behavior: 'smooth' });
                    return;
                }
                const pk = e.target.closest('[data-pk]');
                if (pk) {
                    const [k, ...rest] = pk.dataset.pk.split(':'), v = rest.join(':');
                    st.lastPick = { k, v }; LS('lastPick', st.lastPick);
                    if (k === 'emoji') { st.recent = [v].concat(st.recent.filter(x => x !== v)).slice(0, 22); LS('recentEmo', st.recent); }
                    setTool(k, k === 'emoji' ? { glyph: v } : k === 'sticker' ? { sticker: v } : { icon: v });
                    closeMenu(); return;
                }
                const t = e.target.closest('[data-t]');
                if (t) { st.last[gid] = t.dataset.t; LS('last', st.last); setTool(t.dataset.t); closeMenu(); }
            });
        }
        function pickIcon(pk, z) {
            if (pk.k === 'emoji') return `<span class="pxd-em" style="font-size:${z}px">${pk.v}</span>`;
            if (pk.k === 'sticker') { const S = STICKERS.find(x => x.id === pk.v) || STICKERS[0]; return `<span class="pxd-stk mini" style="background:${S.bg};color:${S.fg}">${S.text.split(' ')[0]}</span>`; }
            return svg(pk.v, z);
        }
        function renderPicker() {
            if (!menu) return;
            const tab = st.pickTab, cats = EMO_CATS;
            let head = '', body = '';
            if (tab === 'emoji') {
                head = '<div class="pxd-pk-cats">' + (st.recent.length ? `<button type="button" data-pcat="recent" title="Recently used">${svg('clock', 22)}</button>` : '') +
                    cats.map((c, i) => `<button type="button" data-pcat="${i}" title="${c.name}">${svg(c.icon, 22)}</button>`).join('') + '</div>';
                const sec = (id, name, list) => `<section data-sec="${id}"><h6>${name}</h6><div class="pxd-pk-grid">` +
                    list.map(g => `<button type="button" data-pk="emoji:${g}" aria-label="${g}">${g}</button>`).join('') + '</div></section>';
                body = (st.recent.length ? sec('recent', 'Recently used', st.recent) : '') + cats.map((c, i) => sec(i, c.name, c.list)).join('');
            } else if (tab === 'sticker') {
                body = '<section><h6>Trading stickers</h6><div class="pxd-pk-stk">' +
                    STICKERS.map(S => `<button type="button" data-pk="sticker:${S.id}"><span class="pxd-stk" style="background:${S.bg};color:${S.fg}">${S.text}</span></button>`).join('') + '</div></section>';
            } else {
                body = '<section><h6>Icons</h6><div class="pxd-pk-grid ic">' +
                    ICONS.map(k => `<button type="button" data-pk="icon:${k}" aria-label="${k}">${svg(k, 26)}</button>`).join('') + '</div></section>';
            }
            menu.innerHTML = head + `<div class="pxd-pk-body">${body}</div>` +
                '<div class="pxd-pk-tabs">' + [['emoji', 'Emojis'], ['sticker', 'Stickers'], ['icon', 'Icons']].map(([k, n]) =>
                    `<button type="button" data-ptab="${k}" class="${k === tab ? 'on' : ''}">${n}</button>`).join('') + '</div>';
            const b = menu.querySelector('.pxd-pk-body'), tabs = [...menu.querySelectorAll('[data-pcat]')];
            const mark = () => {
                const secs = [...b.querySelectorAll('[data-sec]')]; let on = secs[0];
                secs.forEach(s => { if (s.offsetTop - b.offsetTop <= b.scrollTop + 8) on = s; });
                tabs.forEach(t => t.classList.toggle('on', on && t.dataset.pcat === on.dataset.sec));
            };
            if (tabs.length) { b.addEventListener('scroll', () => requestAnimationFrame(mark), { passive: true }); requestAnimationFrame(mark); }
        }
        let pressT = 0;
        rail.addEventListener('pointerdown', () => { pressT = Date.now(); });
        rail.addEventListener('click', e => {
            const b = e.target.closest('button'); if (!b) return;
            if (b.dataset.cur) { if (st.tool) { setTool(null); } else openMenu('cur', b); return; }
            if (b.dataset.g) {
                const G = GROUPS.find(x => x.id === b.dataset.g), lastId = st.last[G.id];
                // tap: open the list (phones) or pick the last tool if it is already shown; long-press / second tap: the list
                if (menu && menu.dataset.g === G.id) { closeMenu(); return; }
                openMenu(G.id, b); if (menu) menu.dataset.g = G.id;
                return;
            }
            if (b.dataset.k) { setTool(st.tool === b.dataset.k ? null : b.dataset.k); return; }
            const x = b.dataset.x;
            if (x === 'magnet') { st.magnet = !st.magnet; LS('magnet', st.magnet); }
            else if (x === 'stay') { st.stay = !st.stay; LS('stay', st.stay); }
            else if (x === 'lock') { st.lockAll = !st.lockAll; select(null); }
            else if (x === 'hide') { st.hidden = !st.hidden; select(null); }
            else if (x === 'undo') undo();
            else if (x === 'redo') redo();
            else if (x === 'clear') { if (st.list.length && confirm(`Remove all ${st.list.length} drawings on ${st.sym}?`)) { snap(); st.list = []; select(null); save(); } }
            renderRail(); st.dirty = true;
        });
        fav.addEventListener('click', e => { const b = e.target.closest('[data-k]'); if (b) setTool(st.tool === b.dataset.k ? null : b.dataset.k); });
        handle.addEventListener('click', () => { st.rail = !st.rail; LS('rail', st.rail); closeMenu(); renderRail(); st.dirty = true; });

        function setTool(k, payload) {
            st.tool = k; st.draft = null; st.pending = k && payload ? payload : (k && T[k] && T[k].pick ? st.pending : null); showHint();
            if (k) select(null);
            cv.classList.toggle('act', !!k || st.cursor === 'erase');
            cv.classList.toggle('erase', !k && st.cursor === 'erase');
            renderRail(); st.dirty = true;
        }
        function showHint() {
            const t = st.tool && T[st.tool];
            if (!t) { hint.hidden = true; return; }
            const left = t.n > 0 ? t.n - (st.draft ? st.draft.pts.length - 1 : 0) : 0;
            const msg = t.n === 0 ? 'Draw with your finger or mouse' : t.n === -1 ? (st.draft ? 'Tap to add points · double-tap to finish' : 'Tap to start') :
                t.n === 1 ? 'Tap the chart to place it' : (st.draft ? `Tap ${left} more point${left === 1 ? '' : 's'}` : `Tap ${t.n} points, or drag`);
            hint.innerHTML = `<span>${t.name}: ${msg}</span>` + (t.n === -1 && st.draft ? '<button type="button" data-h="done">Done</button>' : '') + '<button type="button" data-h="x">Cancel</button>';
            hint.hidden = false;
        }
        hint.addEventListener('click', e => {
            const b = e.target.closest('[data-h]'); if (!b) return;
            if (b.dataset.h === 'done' && st.draft) { st.draft.pts.pop(); finish(); }
            else setTool(null);
        });

        // ── coordinates ──
        const chart = () => o.chart(), series = () => o.series();
        function t2l(t) {
            const b = o.bars() || [], n = b.length, tf = o.tf() || 60;
            if (!n) return null;
            if (t <= b[0].time) return (t - b[0].time) / tf;
            if (t >= b[n - 1].time) return n - 1 + (t - b[n - 1].time) / tf;
            let lo = 0, hi = n - 1;
            while (hi - lo > 1) { const m = (lo + hi) >> 1; if (b[m].time <= t) lo = m; else hi = m; }
            return lo + (t - b[lo].time) / ((b[hi].time - b[lo].time) || tf);
        }
        function l2t(l) {
            const b = o.bars() || [], n = b.length, tf = o.tf() || 60;
            if (!n) return null;
            if (l <= 0) return b[0].time + l * tf;
            if (l >= n - 1) return b[n - 1].time + (l - (n - 1)) * tf;
            const i = Math.floor(l);
            return b[i].time + (l - i) * (b[i + 1].time - b[i].time);
        }
        const X = t => { const l = t2l(t); if (l == null) return null; const x = chart().timeScale().logicalToCoordinate(l); return x == null ? null : x; };
        const Y = p => { const y = series().priceToCoordinate(p); return y == null ? null : y; };
        function toData(x, y, snapIt) {
            const ts = chart().timeScale();
            let l = ts.coordinateToLogical(x), p = series().coordinateToPrice(y);
            if (l == null || p == null) return null;
            if (snapIt && st.magnet) {
                const b = o.bars() || [], i = Math.max(0, Math.min(b.length - 1, Math.round(l)));
                if (b[i]) {
                    l = i;
                    let best = p, bd = 1e18;
                    ['open', 'high', 'low', 'close'].forEach(k => { const v = b[i][k], dd = Math.abs((Y(v) ?? 1e9) - y); if (dd < bd) { bd = dd; best = v; } });
                    p = best;
                }
            }
            return { t: l2t(l), p };
        }
        const size = () => ({ w: cv.clientWidth, h: cv.clientHeight });
        function plotW() { try { return chart().timeScale().width(); } catch (e) { return cv.clientWidth - 60; } }
        function plotH() { try { return cv.clientHeight - chart().timeScale().height(); } catch (e) { return cv.clientHeight - 26; } }
        function toScreen(D) {
            if (T[D.type] && T[D.type].anchored) return D.pts.map(q => ({ x: q.fx * plotW(), y: q.fy * plotH() }));
            return D.pts.map(q => ({ x: X(q.t), y: Y(q.p) }));
        }
        function fromScreen(D, P) {
            if (T[D.type] && T[D.type].anchored) return P.map(q => ({ fx: q.x / plotW(), fy: q.y / plotH() }));
            return P.map(q => toData(q.x, q.y, false));
        }

        // ── formatting ──
        const fmt = (p, signed) => (signed && p > 0 ? '+' : '') + Number(p).toLocaleString('en-US', { minimumFractionDigits: o.dec(), maximumFractionDigits: o.dec() });
        const pct = (dp, base) => (dp >= 0 ? '+' : '') + (base ? (dp / base * 100) : 0).toFixed(2) + '%';
        function span(t0, t1) {
            let s = Math.abs(t1 - t0); const d = Math.floor(s / 86400); s -= d * 86400; const h = Math.floor(s / 3600); const m = Math.round((s - h * 3600) / 60);
            return d ? `${d}d ${h}h` : h ? `${h}h ${m}m` : `${m}m`;
        }
        const date = t => { const d = new Date(t * 1000); return d.toLocaleString(undefined, { day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit' }); };
        function regress(t0, t1) {
            const b = o.bars() || []; if (b.length < 3) return null;
            const a = Math.min(t0, t1), z = Math.max(t0, t1), rows = b.filter(x => x.time >= a && x.time <= z);
            const n = rows.length; if (n < 3) return null;
            let sx = 0, sy = 0, sxy = 0, sxx = 0;
            rows.forEach((r, i) => { sx += i; sy += r.close; sxy += i * r.close; sxx += i * i; });
            const k = (n * sxy - sx * sy) / ((n * sxx - sx * sx) || 1), c0 = (sy - k * sx) / n;
            const sd = Math.sqrt(rows.reduce((s, r, i) => s + (r.close - (c0 + k * i)) ** 2, 0) / n);
            return { n, sd, t0: rows[0].time, t1: rows[n - 1].time, at: i => c0 + k * i };
        }

        // ── painting ──
        let hits = {};
        function env(D, color, width, sel) {
            const c = ctx, H = [];
            hits[D.id] = H;
            const E = {
                c, w: plotW(), h: plotH(), color, colorSet: !!D.color, selected: sel, hover: st.hover === D.id, X, Y, fmt, pct, span, date,
                bars: (t0, t1) => { const a = t2l(t0), b = t2l(t1); return a == null || b == null ? 0 : b - a; },
                regress,
                line(a, b, op = {}) {
                    if (!a || !b || a.x == null || b.x == null || a.y == null || b.y == null) return;
                    c.save(); c.strokeStyle = op.color || color; c.lineWidth = op.width || width; c.setLineDash(op.dash || []);
                    c.beginPath(); c.moveTo(a.x, a.y); c.lineTo(b.x, b.y); c.stroke(); c.restore();
                    if (op.hit !== false) H.push({ k: 's', a, b });
                },
                extendTo(a, b) {
                    const dx = b.x - a.x, dy = b.y - a.y; if (!dx && !dy) return b;
                    const k = 4 * Math.max(E.w, E.h) / Math.hypot(dx, dy);
                    return { x: a.x + dx * k, y: a.y + dy * k };
                },
                ray(a, b, op) { E.line(a, E.extendTo(a, b), op); },
                xline(a, b, op) { E.line(E.extendTo(b, a), E.extendTo(a, b), op); },
                path(P, op = {}) {
                    if (P.length < 2) { if (P[0]) E.dot(P[0]); return; }
                    c.save(); c.strokeStyle = op.color || color; c.lineWidth = op.width || width; c.lineCap = op.cap || 'round'; c.lineJoin = 'round';
                    if (op.alpha) c.globalAlpha = op.alpha;
                    c.beginPath(); c.moveTo(P[0].x, P[0].y);
                    if (op.smooth && P.length > 2) { for (let i = 1; i < P.length - 1; i++) { const m = mid(P[i], P[i + 1]); c.quadraticCurveTo(P[i].x, P[i].y, m.x, m.y); } c.lineTo(P[P.length - 1].x, P[P.length - 1].y); }
                    else P.slice(1).forEach(q => c.lineTo(q.x, q.y));
                    c.stroke(); c.restore();
                    const ev = op.hitEvery || 1;
                    for (let i = 1; i < P.length; i += ev) H.push({ k: 's', a: P[Math.max(0, i - ev)], b: P[i], r: op.width ? op.width / 2 : 0 });
                },
                fillPoly(P, a = 0.12, col) {
                    if (P.length < 3 || P.some(q => q.x == null || q.y == null)) return;
                    c.save(); c.fillStyle = alpha(col || color, a); c.beginPath(); c.moveTo(P[0].x, P[0].y); P.slice(1).forEach(q => c.lineTo(q.x, q.y)); c.closePath(); c.fill(); c.restore();
                },
                fillRect(x, y, w, h, col, a) { c.save(); c.fillStyle = alpha(col || color, a); c.fillRect(x, y, w, h); c.restore(); },
                rectStroke(a, b, op = {}) {
                    c.save(); c.strokeStyle = op.color || color; c.lineWidth = width; c.setLineDash(op.dash || []); c.strokeRect(a.x, a.y, b.x - a.x, b.y - a.y); c.restore();
                    if (op.hit !== false) [[a, { x: b.x, y: a.y }], [{ x: b.x, y: a.y }, b], [b, { x: a.x, y: b.y }], [{ x: a.x, y: b.y }, a]].forEach(([p, q]) => H.push({ k: 's', a: p, b: q }));
                },
                circle(x, y, r, op = {}) {
                    c.save(); c.strokeStyle = op.color || color; c.lineWidth = width; c.beginPath(); c.arc(x, y, Math.max(0.5, r), 0, 2 * Math.PI); c.stroke(); c.restore();
                    H.push({ k: op.fillHit ? 'cf' : 'c', x, y, r });
                },
                hitCircle(x, y, r) { H.push({ k: 'c', x, y, r }); },
                hitPoly(P) { if (P.every(q => q.x != null && q.y != null)) H.push({ k: 'a', P }); },
                hitRect(x, y, w, h) { H.push({ k: 'a', P: [{ x, y }, { x: x + w, y }, { x: x + w, y: y + h }, { x, y: y + h }] }); },
                dot(p) { c.save(); c.fillStyle = color; c.beginPath(); c.arc(p.x, p.y, 3, 0, 7); c.fill(); c.restore(); H.push({ k: 'c', x: p.x, y: p.y, r: 0 }); },
                text(s, x, y, op = {}) {
                    const size = op.size || 11;
                    c.save(); c.font = `600 ${size}px 'PX Sans', Inter, system-ui, sans-serif`; c.textBaseline = 'middle';
                    const lines = String(s).split('\n'), tw = Math.max(...lines.map(l => c.measureText(l).width)), lh = size + 4;
                    let x0 = op.align === 'center' ? x - tw / 2 : op.align === 'right' ? x - tw : x;
                    const y0 = y - (lines.length - 1) * lh / 2;
                    if (op.box || op.fill) {
                        const px = 6, py = 4, bx = x0 - px, by = y0 - lh / 2 - py + 2, bw = tw + px * 2, bh = lines.length * lh + py * 2 - 4;
                        c.fillStyle = op.fill || 'rgba(15,18,24,.88)'; c.beginPath();
                        if (c.roundRect) c.roundRect(bx, by, bw, bh, op.radius || 5); else c.rect(bx, by, bw, bh);
                        c.fill();
                        if (op.hitBox) H.push({ k: 'a', P: [{ x: bx, y: by }, { x: bx + bw, y: by }, { x: bx + bw, y: by + bh }, { x: bx, y: by + bh }] });
                    } else if (op.hitBox) H.push({ k: 'a', P: [{ x: x0 - 2, y: y0 - lh / 2 }, { x: x0 + tw + 2, y: y0 - lh / 2 }, { x: x0 + tw + 2, y: y0 + lh * (lines.length - .5) }, { x: x0 - 2, y: y0 + lh * (lines.length - .5) }] });
                    c.fillStyle = op.color || (op.box ? '#eaecef' : color);
                    c.textAlign = 'left';
                    lines.forEach((l, i) => c.fillText(l, x0, y0 + i * lh));
                    c.restore();
                },
                box(lines, x, y, align, col) {
                    E.text(lines.join('\n'), x, y + (lines.length * 15) / 2, { align: align === 'c' ? 'center' : align === 'r' ? 'right' : 'left', box: true, fill: alpha(col || color, 0.92), color: '#fff' });
                },
                tag(s, x, y, align) { E.text(s, x, y, { align: align === 'r' ? 'right' : align === 'c' ? 'center' : 'left', box: true, fill: color, color: '#fff' }); },
                pointLabels(P, labels, round) {
                    P.forEach((p, i) => {
                        if (!labels[i]) return;
                        const up = i > 0 ? p.y <= P[i - 1].y : (P[1] ? p.y <= P[1].y : true);
                        E.text(labels[i], p.x, p.y + (up ? -14 : 14), { align: 'center', box: true, fill: round ? alpha(color, 0.9) : 'rgba(15,18,24,.88)', color: '#fff', radius: round ? 9 : 5 });
                    });
                },
                arrowHead(a, b, col) {
                    const ang = Math.atan2(b.y - a.y, b.x - a.x), s = 9 + width;
                    c.save(); c.fillStyle = col || color; c.beginPath(); c.moveTo(b.x, b.y);
                    c.lineTo(b.x - s * Math.cos(ang - 0.45), b.y - s * Math.sin(ang - 0.45)); c.lineTo(b.x - s * Math.cos(ang + 0.45), b.y - s * Math.sin(ang + 0.45)); c.closePath(); c.fill(); c.restore();
                },
                arrowLine(a, b, col, hit) { E.line(a, b, { color: col, hit: !!hit }); E.arrowHead(a, b, col); },
            };
            return E;
        }
        function paint() {
            const dpr = window.devicePixelRatio || 1, { w, h } = size();
            if (cv.width !== Math.round(w * dpr) || cv.height !== Math.round(h * dpr)) { cv.width = Math.round(w * dpr); cv.height = Math.round(h * dpr); }
            ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
            ctx.clearRect(0, 0, w, h);
            hits = {};
            if (!chart() || !series() || !(o.bars() || []).length) return;
            ctx.save(); ctx.beginPath(); ctx.rect(0, 0, plotW(), plotH()); ctx.clip();
            const all = (st.hidden ? [] : st.list).concat(st.draft ? [st.draft] : []).concat(st.temp ? [st.temp] : []);
            all.forEach(D => {
                const t = T[D.type]; if (!t) return;
                const P = toScreen(D);
                if (P.some(q => q.x == null || q.y == null)) return;
                const color = D.color || t.color || '#2962ff', sel = st.sel === D.id;
                ctx.lineWidth = D.w || 2; ctx.strokeStyle = color; ctx.fillStyle = color; ctx.setLineDash(D.dash ? [6, 4] : []);
                try { t.draw(env(D, color, D.w || 2, sel), P, D.pts, D); } catch (e) { /* a half-placed drawing can be incomplete */ }
                if (sel || D === st.draft) {
                    P.forEach(p => { ctx.save(); ctx.setLineDash([]); ctx.fillStyle = '#0b0e11'; ctx.strokeStyle = color; ctx.lineWidth = 2; ctx.beginPath(); ctx.arc(p.x, p.y, D === st.draft ? 4 : 7, 0, 7); ctx.fill(); ctx.stroke(); ctx.restore(); });
                }
            });
            ctx.restore();
        }
        function sigNow() {
            try {
                const r = chart().timeScale().getVisibleLogicalRange(), b = o.bars() || [], last = b[b.length - 1];
                const p0 = last ? last.close : 1;
                return [r && r.from.toFixed(3), r && r.to.toFixed(3), Y(p0), Y(p0 * 1.01), cv.clientWidth, cv.clientHeight, b.length, last && last.time, st.rail].join('|');
            } catch (e) { return ''; }
        }
        let qT = 0;
        (function loop() {
            requestAnimationFrame(loop);
            if (document.hidden || !chart()) return;
            const sym = o.symbol();
            if (sym !== st.sym) { st.sym = sym; st.list = LS('d:' + sym) || []; st.undo = []; st.redo = []; st.sel = null; st.dirty = true; renderSel(); renderRail(); }
            const s = sigNow();
            if (s !== st.sig || st.dirty) { st.sig = s; st.dirty = false; paint(); }
            const now = Date.now();
            if (now - qT > 250) { qT = now; tickQuote(); }
        })();

        // ── on-chart SELL / BUY and bottom bar ──
        function tickQuote() {
            const q = o.quote && o.quote();
            if (!o.onTrade) { quote.hidden = true; } else {
                quote.hidden = false;
                const d = o.dec(), f = v => v == null ? '—' : Number(v).toLocaleString('en-US', { minimumFractionDigits: d, maximumFractionDigits: d });
                const sp = q && q.bid != null && q.ask != null ? (q.ask - q.bid).toFixed(Math.min(d, 2)) : '';
                quote.innerHTML = `<button type="button" class="s" data-side="SELL">${f(q && q.bid)}<small>SELL</small></button><span class="sp">${sp}</span><button type="button" class="b" data-side="BUY">${f(q && q.ask)}<small>BUY</small></button>`;
            }
            const clk = bar.querySelector('.clk');
            if (clk) {
                const d = new Date(), off = -d.getTimezoneOffset() / 60;
                clk.textContent = d.toLocaleTimeString('en-GB') + ` UTC${off >= 0 ? '+' : ''}${off}`;
            }
        }
        quote.addEventListener('click', e => { const b = e.target.closest('[data-side]'); if (b && o.onTrade) o.onTrade(b.dataset.side); });
        bar.innerHTML = `<select aria-label="Date range"><option value="">Date range</option><option value="1">1D</option><option value="5">5D</option><option value="30">1M</option><option value="90">3M</option><option value="180">6M</option><option value="ytd">YTD</option><option value="365">1Y</option><option value="all">All</option></select>
            <span class="clk"></span><span class="sp"></span><button type="button" data-m="pct" title="Percent scale">%</button><button type="button" data-m="log" title="Log scale">log</button><button type="button" data-m="auto" class="on" title="Auto scale">auto</button>`;
        bar.querySelector('select').addEventListener('change', e => {
            const v = e.target.value, b = o.bars() || []; e.target.value = '';
            if (!v || !b.length) return;
            const last = b[b.length - 1].time;
            const from = v === 'all' ? b[0].time : v === 'ytd' ? Date.UTC(new Date().getUTCFullYear(), 0, 1) / 1000 : last - Number(v) * 86400;
            try { chart().timeScale().setVisibleLogicalRange({ from: Math.max(0, t2l(from)), to: b.length + 3 }); } catch (err) {}
        });
        const scale = { pct: false, log: false, auto: true };
        bar.addEventListener('click', e => {
            const b = e.target.closest('[data-m]'); if (!b) return;
            const m = b.dataset.m;
            scale[m] = !scale[m];
            if (m === 'pct' && scale.pct) scale.log = false;
            if (m === 'log' && scale.log) scale.pct = false;
            const mode = scale.pct ? 2 : scale.log ? 1 : 0;
            try { chart().priceScale('right').applyOptions({ mode, autoScale: scale.auto }); } catch (err) {}
            bar.querySelectorAll('[data-m]').forEach(x => x.classList.toggle('on', !!scale[x.dataset.m]));
            st.dirty = true;
        });
        o.reapply = () => { try { chart().priceScale('right').applyOptions({ mode: scale.pct ? 2 : scale.log ? 1 : 0, autoScale: scale.auto }); } catch (err) {} };

        // ── selection toolbar ──
        function renderSel() {
            const D = st.list.find(x => x.id === st.sel);
            selbar.hidden = !D;
            renderFav();
            if (!D) return;
            const t = T[D.type], col = D.color || t.color || '#2962ff';
            selbar.innerHTML = COLORS.map(c => `<button type="button" class="sw${c === col ? ' on' : ''}" style="background:${c}" data-c="${c}" aria-label="Colour ${c}"></button>`).join('') +
                `<button type="button" class="pxd-b wd" data-a="w" title="Line width">${D.w || 2}px</button>` +
                (t.text ? `<button type="button" class="pxd-b" data-a="txt" title="Edit text">${svg('textedit')}</button>` : '') +
                `<button type="button" class="pxd-b" data-a="lock" title="${D.locked ? 'Unlock' : 'Lock'}">${svg(D.locked ? 'lock' : 'unlock')}</button>` +
                `<button type="button" class="pxd-b" data-a="copy" title="Copy">${svg('copy')}</button>` +
                `<button type="button" class="pxd-b" data-a="del" title="Delete" style="color:#f6465d">${svg('trash')}</button>`;
        }
        selbar.addEventListener('click', e => {
            const D = st.list.find(x => x.id === st.sel); if (!D) return;
            const c = e.target.closest('[data-c]'), a = e.target.closest('[data-a]');
            snap();
            if (c) D.color = c.dataset.c;
            else if (a) {
                const k = a.dataset.a;
                if (k === 'w') D.w = (D.w || 2) % 4 + 1;
                else if (k === 'txt') { const s = prompt('Text', D.text || ''); if (s != null) D.text = s.slice(0, 300); }
                else if (k === 'lock') D.locked = !D.locked;
                else if (k === 'copy') {
                    const cp = JSON.parse(JSON.stringify(D)); cp.id = uid(); cp.locked = false;
                    const P = toScreen(cp).map(p => ({ x: p.x + 24, y: p.y + 24 }));
                    cp.pts = fromScreen(cp, P); st.list.push(cp); st.sel = cp.id;
                } else if (k === 'del') { st.list = st.list.filter(x => x.id !== D.id); st.sel = null; }
            }
            save(); renderSel(); st.dirty = true;
        });

        // ── history ──
        const uid = () => Math.random().toString(36).slice(2, 10);
        function snap() { st.undo.push(JSON.stringify(st.list)); if (st.undo.length > 60) st.undo.shift(); st.redo = []; }
        function save() { LS('d:' + st.sym, st.list); renderRail(); }
        function undo() { if (!st.undo.length) return; st.redo.push(JSON.stringify(st.list)); st.list = JSON.parse(st.undo.pop()); st.sel = null; save(); renderSel(); st.dirty = true; }
        function redo() { if (!st.redo.length) return; st.undo.push(JSON.stringify(st.list)); st.list = JSON.parse(st.redo.pop()); st.sel = null; save(); renderSel(); st.dirty = true; }
        function select(id) { st.sel = id; renderSel(); st.dirty = true; }

        // ── hit testing ──
        function hitTest(x, y, touch) {
            const tol = touch ? 14 : 7, p = { x, y };
            if (st.hidden) return null;
            const sel = st.list.find(d => d.id === st.sel);
            if (sel && !sel.locked && !st.lockAll) {
                const P = toScreen(sel);
                for (let i = 0; i < P.length; i++) if (P[i].x != null && dist(P[i], p) <= tol + 4) return { id: sel.id, handle: i };
            }
            for (let k = st.list.length - 1; k >= 0; k--) {
                const D = st.list[k], H = hits[D.id] || [];
                for (const h of H) {
                    const ok = h.k === 's' ? segDist(p, h.a, h.b) <= tol + (h.r || 0)
                        : h.k === 'c' ? Math.abs(Math.hypot(x - h.x, y - h.y) - h.r) <= tol
                        : h.k === 'cf' ? Math.hypot(x - h.x, y - h.y) <= h.r + tol
                        : h.k === 'a' ? inPoly(p, h.P) : false;
                    if (ok) return { id: D.id, handle: -1 };
                }
            }
            return null;
        }
        const local = e => { const r = cv.getBoundingClientRect(); return { x: e.clientX - r.left, y: e.clientY - r.top }; };

        // ── drawing on the canvas (a tool is active, or the eraser) ──
        let down = null, lastTap = 0;
        cv.addEventListener('pointerdown', e => {
            if (e.button > 0) return;
            const q = local(e);
            e.preventDefault();
            try { cv.setPointerCapture(e.pointerId); } catch (err) {}
            if (!st.tool && st.cursor === 'erase') {
                const h = hitTest(q.x, q.y, e.pointerType === 'touch');
                if (h) { const D = st.list.find(d => d.id === h.id); if (D && !D.locked && !st.lockAll) { snap(); st.list = st.list.filter(d => d !== D); save(); st.dirty = true; } }
                return;
            }
            const t = T[st.tool]; if (!t) return;
            const dpt = toData(q.x, q.y, true); if (!dpt && !t.anchored) return;
            const pt = t.anchored ? { fx: q.x / plotW(), fy: q.y / plotH() } : dpt;
            down = { x: q.x, y: q.y, moved: false, first: !st.draft };
            if (t.n === 0) { st.draft = { id: uid(), type: st.tool, pts: [pt], color: null, w: 2 }; st.dirty = true; return; }
            if (!st.draft) {
                st.temp = null;
                st.draft = Object.assign({ id: uid(), type: st.tool, pts: t.n === 1 ? [pt] : [pt, Object.assign({}, pt)], w: 2 }, st.pending || {});
            } else {
                const now = Date.now();
                if (t.n === -1 && (now - lastTap < 350 || (st.draft.pts.length > 2 && dist(q, toScreen(st.draft)[0]) < 12))) { st.draft.pts.pop(); finish(); lastTap = 0; return; }
                lastTap = now;
                st.draft.pts[st.draft.pts.length - 1] = pt;
            }
            st.dirty = true; showHint();
        });
        cv.addEventListener('pointermove', e => {
            const q = local(e), t = T[st.tool];
            if (!t || !st.draft) return;
            if (down && Math.hypot(q.x - down.x, q.y - down.y) > 6) down.moved = true;
            const pt = t.anchored ? { fx: q.x / plotW(), fy: q.y / plotH() } : toData(q.x, q.y, true);
            if (!pt) return;
            if (t.n === 0) { if (down) { st.draft.pts.push(toData(q.x, q.y, false)); st.dirty = true; } return; }
            if (t.n === 1) return;
            // mouse hover moves the next point; touch moves it while the finger is down
            if (e.pointerType === 'mouse' || down) { st.draft.pts[st.draft.pts.length - 1] = pt; st.dirty = true; }
        });
        cv.addEventListener('pointerup', e => {
            const t = T[st.tool];
            if (!t || !st.draft) { down = null; return; }
            const d = down; down = null;
            if (t.n === 0) { if (st.draft.pts.length > 1) finish(); else { st.draft = null; st.dirty = true; } return; }
            if (t.n === 1) { finish(); return; }
            const need = t.n === -1 ? Infinity : t.n;
            if (d && d.first && !d.moved) { showHint(); return; }               // first tap placed: wait for the next one
            if (st.draft.pts.length >= need) { finish(); return; }
            const lastPt = st.draft.pts[st.draft.pts.length - 1];
            st.draft.pts.push(Object.assign({}, lastPt));
            st.dirty = true; showHint();
        });
        function finish() {
            const D = st.draft, t = D && T[D.type];
            st.draft = null;
            if (!t) return;
            if (t.n > 1 && D.pts.length >= 2) {
                const P = toScreen(D);
                if (P.length === 2 && dist(P[0], P[1]) < 4 && !['hline', 'vline'].includes(D.type)) { showHint(); st.dirty = true; return; }
            }
            if (t.finish) D.pts = t.finish(D.pts);
            if (D.type === 'zoom') {
                const a = t2l(D.pts[0].t), b = t2l(D.pts[1].t);
                if (a != null && b != null && Math.abs(b - a) > 2) try { chart().timeScale().setVisibleLogicalRange({ from: Math.min(a, b), to: Math.max(a, b) }); } catch (e) {}
                setTool(st.stay ? 'zoom' : null); return;
            }
            if (t.temp) { st.temp = D; setTool(st.stay ? D.type : null); st.dirty = true; return; }
            if (t.text) { const s = prompt(t.name, ''); if (s === null) { st.dirty = true; showHint(); return; } D.text = s.slice(0, 300) || t.name; }
            snap(); st.list.push(D); save();
            if (st.stay) { showHint(); st.dirty = true; } else { setTool(null); select(D.id); }
        }

        // ── selecting and moving drawings (no tool active): takes the touch only when it lands on a drawing ──
        let swallow = false;
        const capture = { capture: true, passive: false };
        pane.addEventListener('pointerdown', e => {
            if (st.tool || st.cursor === 'erase' || e.button > 0) return;
            if (e.target.closest('.pxd-rail,.pxd-handle,.pxd-bar,.pxd-q,.pxd-fav,.pxd-sel,.pxd-hint,.pxd-menu')) return;
            closeMenu();
            const r = cv.getBoundingClientRect(), x = e.clientX - r.left, y = e.clientY - r.top;
            if (x < 0 || y < 0 || x > plotW() || y > plotH()) return;
            const h = hitTest(x, y, e.pointerType === 'touch');
            if (!h) { if (st.sel) select(null); st.temp = null; st.dirty = true; return; }
            const D = st.list.find(d => d.id === h.id);
            select(D.id);
            swallow = true; e.stopPropagation(); e.preventDefault();
            if (D.locked || st.lockAll) { setTimeout(() => { swallow = false; }, 0); return; }
            const P0 = toScreen(D), start = { x, y }, before = JSON.stringify(st.list);
            let moved = false;
            const mv = ev => {
                const nx = ev.clientX - r.left, ny = ev.clientY - r.top, dx = nx - start.x, dy = ny - start.y;
                if (!moved && Math.hypot(dx, dy) < 3) return;
                moved = true;
                let P;
                if (h.handle >= 0) { P = P0.map(p => ({ x: p.x, y: p.y })); const sp = toData(nx, ny, true); P[h.handle] = sp && !T[D.type].anchored ? { x: X(sp.t), y: Y(sp.p) } : { x: nx, y: ny }; }
                else P = P0.map(p => ({ x: p.x + dx, y: p.y + dy }));
                const np = fromScreen(D, P);
                if (np.every(Boolean)) { D.pts = np; st.dirty = true; }
                ev.preventDefault();
            };
            const up = () => {
                window.removeEventListener('pointermove', mv, capture); window.removeEventListener('pointerup', up, capture); window.removeEventListener('pointercancel', up, capture);
                swallow = false;
                if (moved) { st.undo.push(before); st.redo = []; save(); }
            };
            window.addEventListener('pointermove', mv, capture); window.addEventListener('pointerup', up, capture); window.addEventListener('pointercancel', up, capture);
        }, capture);
        ['mousedown', 'touchstart', 'touchmove', 'mousemove'].forEach(ev => pane.addEventListener(ev, e => {
            if (swallow && !e.target.closest('.pxd-rail,.pxd-bar,.pxd-sel')) { e.stopPropagation(); if (ev.startsWith('touch')) e.preventDefault(); }
        }, capture));
        pane.addEventListener('pointermove', e => {
            if (st.tool || e.pointerType !== 'mouse' || swallow) return;
            const r = cv.getBoundingClientRect(), h = hitTest(e.clientX - r.left, e.clientY - r.top, false);
            const id = h ? h.id : null;
            pane.style.cursor = h ? (h.handle >= 0 ? 'grab' : 'move') : '';
            if (id !== st.hover) { st.hover = id; st.dirty = true; }
        });
        pane.addEventListener('dblclick', e => {
            const D = st.list.find(d => d.id === st.sel);
            if (D && T[D.type].text) { const s = prompt('Text', D.text || ''); if (s != null) { snap(); D.text = s.slice(0, 300); save(); st.dirty = true; } }
        });
        document.addEventListener('keydown', e => {
            if (e.target.closest && e.target.closest('input,textarea,select,[contenteditable]')) return;
            if (e.key === 'Escape') { if (st.draft || st.tool) setTool(null); else select(null); closeMenu(); }
            else if ((e.key === 'Delete' || e.key === 'Backspace') && st.sel) { const D = st.list.find(d => d.id === st.sel); if (D && !D.locked) { snap(); st.list = st.list.filter(d => d !== D); select(null); save(); } e.preventDefault(); }
            else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'z') { e.shiftKey ? redo() : undo(); e.preventDefault(); }
            else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'y') { redo(); e.preventDefault(); }
        });
        document.addEventListener('click', e => { if (menu && !menu.contains(e.target) && !rail.contains(e.target)) closeMenu(); });
        window.addEventListener('resize', () => { renderFav(); st.dirty = true; });

        renderRail(); tickQuote();
        const api = {
            setTool, refresh: () => { st.dirty = true; o.reapply && o.reapply(); },
            get drawings() { return st.list; }, tools: T, groups: GROUPS,
            _state: st,
        };
        return api;
    }
    window.PXDraw = { mount, tools: T, groups: GROUPS };
})();
