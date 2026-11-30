const $ = id => document.getElementById(id);
let snapshot = null;

function toast(msg, error = false) {
    const t = $("toast");
    t.textContent = msg;
    t.className = "toast" + (error ? " error" : "");
    setTimeout(() => t.classList.add("hidden"), 3200);
}

async function api(url, opts = {}) {
    const r = await fetch(url, {
        headers: { "Content-Type": "application/json" },
        ...opts
    });
    const d = await r.json();
    if (!r.ok) throw Error(d.error || "Request failed");
    return d;
}

function signal(el, v) {
    el.textContent = v || "—";
    el.className = v === "BUY" || v === "bullish" ? "bullish"
        : v === "SELL" || v === "bearish" ? "bearish"
        : "neutral";
}

function renderChart(d) {
    const c = $("price-chart"),
        ctx = c.getContext("2d"),
        w = c.clientWidth,
        h = c.clientHeight,
        ratio = devicePixelRatio || 1;
    c.width = w * ratio;
    c.height = h * ratio;
    ctx.scale(ratio, ratio);

    const rows = d.candles || [];
    if (!rows.length) {
        $("chart-empty").classList.remove("hidden");
        return;
    }
    $("chart-empty").classList.add("hidden");

    const values = rows.flatMap(x => [x.low, x.high]);
    let lo = Math.min(...values),
        hi = Math.max(...values),
        pad = (hi - lo) * .08 || .001;
    lo -= pad;
    hi += pad;

    const l = 8, r = 62, t = 12, b = 20,
        cw = w - l - r,
        ch = h - t - b,
        x = i => l + i * cw / (rows.length - 1 || 1),
        y = v => t + (hi - v) / (hi - lo) * ch;

    ctx.font = "10px DM Mono";
    ctx.strokeStyle = "#24313b";
    ctx.fillStyle = "#82919c";
    for (let i = 0; i < 5; i++) {
        let yy = t + i * ch / 4;
        ctx.beginPath();
        ctx.moveTo(l, yy);
        ctx.lineTo(w - r, yy);
        ctx.stroke();
        ctx.fillText((hi - i * (hi - lo) / 4).toFixed(d.symbol.includes("JPY") ? 3 : 4), w - r + 5, yy + 3);
    }

    const step = Math.max(2, cw / rows.length * .62);
    rows.forEach((v, i) => {
        let xx = x(i),
            up = v.close >= v.open;
        ctx.strokeStyle = up ? "#00d3a2" : "#ff667a";
        ctx.fillStyle = ctx.strokeStyle;
        ctx.beginPath();
        ctx.moveTo(xx, y(v.high));
        ctx.lineTo(xx, y(v.low));
        ctx.stroke();
        let top = y(Math.max(v.open, v.close)),
            height = Math.max(1, Math.abs(y(v.open) - y(v.close)));
        ctx.fillRect(xx - step / 2, top, step, height);
    });

    const line = (arr, color) => {
        ctx.beginPath();
        let started = false;
        arr.forEach((v, i) => {
            if (v == null) return;
            if (!started) {
                ctx.moveTo(x(i), y(v));
                started = true;
            } else ctx.lineTo(x(i), y(v));
        });
        ctx.strokeStyle = color;
        ctx.lineWidth = 1.2;
        ctx.stroke();
    };
    line(d.sma20_series, "#6aa9ff");
    line(d.sma50_series, "#eabf64");

    if (d.bollinger) {
        ctx.setLineDash([3, 3]);
        ctx.strokeStyle = "#9b83d5";
        [d.bollinger.upper, d.bollinger.lower].forEach(v => {
            ctx.beginPath();
            ctx.moveTo(l, y(v));
            ctx.lineTo(w - r, y(v));
            ctx.stroke();
        });
        ctx.setLineDash([]);
    }
}

async function loadMarket(symbol = $("symbol").value.trim().toUpperCase()) {
    $("symbol").value = symbol;
    $("status").textContent = "LOADING";
    try {
        const d = await api(`/api/market?symbol=${encodeURIComponent(symbol)}&interval=${$("interval").value}`);
        snapshot = d;

        $("instrument-title").textContent = d.symbol;
        $("price").textContent = Number(d.price).toFixed(d.symbol.includes("JPY") ? 3 : 5);
        $("change").textContent = `${d.change >= 0 ? "+" : ""}${d.change.toFixed(5)} (${d.change_pct.toFixed(3)}%)`;
        $("change").className = d.change >= 0 ? "change positive" : "change negative";
        $("sma20").textContent = d.sma20?.toFixed(5) ?? "—";
        $("sma50").textContent = d.sma50?.toFixed(5) ?? "—";
        $("rsi").textContent = d.rsi14?.toFixed(1) ?? "—";

        signal($("signal"), d.composite);
        signal($("tech"), d.tech_signal);
        signal($("sentiment"), d.news_signal);

        $("rsi-regime").textContent = d.rsi14 == null ? "Insufficient history"
            : d.rsi14 >= 70 ? "Overbought"
            : d.rsi14 <= 30 ? "Oversold"
            : "Neutral";

        $("macd").textContent = d.macd?.toFixed(5) ?? "—";
        $("macd-signal").textContent = d.macd_signal?.toFixed(5) ?? "—";
        $("bollinger").textContent = d.bollinger
            ? `${d.bollinger.lower.toFixed(5)} – ${d.bollinger.upper.toFixed(5)}`
            : "—";

        $("chart-title").textContent = `${d.symbol} · ${d.interval}`;
        $("chart-foot").textContent = `${d.candles.length} candles · retrieved ${new Date(d.as_of_utc).toLocaleTimeString()}`;

        $("news").innerHTML = d.news?.length
            ? d.news.map(n => `<div class="news-item"><a href="${safeUrl(n.url)}" target="_blank" rel="noopener">${esc(n.title || "Untitled")}</a><small>${esc(n.source || "Source unavailable")}</small></div>`).join("")
            : '<p class="muted">No headlines available. Check MARKETAUX_API_KEY.</p>';

        $("error").classList.add("hidden");
        $("status").textContent = "DATA CONNECTED";
        renderChart(d);
        await refreshWatchlist();
    } catch (e) {
        $("error").textContent = e.message;
        $("error").classList.remove("hidden");
        $("status").textContent = "DATA UNAVAILABLE";
    }
}

function esc(s) {
    return String(s ?? "").replace(/[&<>"']/g, c => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
    }[c]));
}

function safeUrl(s) {
    try {
        let u = new URL(s);
        return ["https:", "http:"].includes(u.protocol) ? u.href : "#";
    } catch {
        return "#";
    }
}

function showTab(name) {
    document.querySelectorAll(".tab").forEach(b => b.classList.toggle("active", b.dataset.tab === name));
    document.querySelectorAll(".tab-content").forEach(s => s.classList.toggle("hidden", s.id !== `tab-${name}`));
    if (name === "portfolio") refreshPortfolio();
    if (name === "watchlist") {
        refreshWatchlist();
        refreshAlerts();
    }
    if (name === "calendar") loadCalendar();
}

document.querySelectorAll(".tab").forEach(b => b.addEventListener("click", () => showTab(b.dataset.tab)));

$("load-market").onclick = () => loadMarket();
$("interval").onchange = () => loadMarket();
window.addEventListener("resize", () => {
    if (snapshot) renderChart(snapshot);
});

async function refreshPortfolio() {
    try {
        const d = await api("/api/portfolio");
        $("positions").innerHTML = table(
            ["SYMBOL", "NET QUANTITY", "AVERAGE COST"],
            d.holdings.map(h => [h.symbol, h.quantity.toFixed(4), (h.cost_basis / h.quantity).toFixed(5)])
        );
        $("transactions").innerHTML = table(
            ["DATE", "SYMBOL", "SIDE", "QUANTITY", "PRICE"],
            d.transactions.map(t => [new Date(t.executed_at).toLocaleString(), t.symbol, t.side, t.quantity, t.price])
        );
    } catch (e) {
        toast(e.message, true);
    }
}

function table(headers, rows) {
    if (!rows.length) return '<p class="muted">No records yet.</p>';
    return `<table><thead><tr>${headers.map(x => `<th>${x}</th>`).join("")}</tr></thead><tbody>${rows.map(r => `<tr>${r.map(x => `<td>${esc(x)}</td>`).join("")}</tr>`).join("")}</tbody></table>`;
}

$("add-tx").onclick = async () => {
    try {
        await api("/api/transactions", {
            method: "POST",
            body: JSON.stringify({
                symbol: $("tx-symbol").value,
                side: $("tx-side").value,
                quantity: $("tx-qty").value,
                price: $("tx-price").value
            })
        });
        toast("Trade recorded");
        refreshPortfolio();
    } catch (e) {
        toast(e.message, true);
    }
};

$("refresh-portfolio").onclick = refreshPortfolio;

async function refreshWatchlist() {
    try {
        let d = await api("/api/watchlist");
        $("watch-items").innerHTML = d.symbols.map(s => `<span class="watch-chip">${esc(s)} <button data-remove="${esc(s)}">×</button></span>`).join("") || '<p class="muted">Your watchlist is empty.</p>';
        document.querySelectorAll("[data-remove]").forEach(b => b.onclick = async () => {
            await api(`/api/watchlist/${encodeURIComponent(b.dataset.remove)}`, { method: "DELETE" });
            refreshWatchlist();
        });
    } catch (e) {
        toast(e.message, true);
    }
}

$("add-watch").onclick = async () => {
    try {
        await api("/api/watchlist", {
            method: "POST",
            body: JSON.stringify({ symbol: $("watch-symbol").value })
        });
        $("watch-symbol").value = "";
        refreshWatchlist();
        toast("Added to watchlist");
    } catch (e) {
        toast(e.message, true);
    }
};

async function refreshAlerts() {
    try {
        let d = await api("/api/alerts");
        $("alerts").innerHTML = table(
            ["SYMBOL", "CONDITION", "TARGET", "STATUS", ""],
            d.alerts.map(a => [a.symbol, a.condition, a.target, a.active ? "ACTIVE" : `TRIGGERED ${a.triggered_at || ""}`, `<button data-alert="${a.id}">DELETE</button>`])
        );
        document.querySelectorAll("[data-alert]").forEach(b => b.onclick = async () => {
            await api(`/api/alerts/${b.dataset.alert}`, { method: "DELETE" });
            refreshAlerts();
        });
    } catch (e) {
        toast(e.message, true);
    }
}

$("add-alert").onclick = async () => {
    try {
        await api("/api/alerts", {
            method: "POST",
            body: JSON.stringify({
                symbol: $("alert-symbol").value,
                condition: $("alert-condition").value,
                target: $("alert-target").value
            })
        });
        toast("Alert created");
        refreshAlerts();
    } catch (e) {
        toast(e.message, true);
    }
};

async function loadCalendar() {
    try {
        let d = await api("/api/calendar");
        $("calendar-events").innerHTML = table(
            ["DATE", "TIME", "COUNTRY", "EVENT", "IMPACT", "ACTUAL", "FORECAST", "PREVIOUS"],
            d.events.map(e => [e.time || e.date || "", e.hour || "", e.country || "", e.event || "", e.impact || "", e.actual ?? "—", e.estimate ?? "—", e.prev ?? "—"])
        );
    } catch (e) {
        $("calendar-events").textContent = e.message;
    }
}

$("load-calendar").onclick = loadCalendar;

function runCommand(raw) {
    let s = raw.trim().toUpperCase();
    if (!s) return;

    if (s === "HELP") {
        toast("Commands: EURUSD, GBPUSD, AAPL, SPY, NEWS, PORT, CAL, WATCH");
        return;
    }
    if (s === "PORT") {
        showTab("portfolio");
        return;
    }
    if (s === "CAL") {
        showTab("calendar");
        return;
    }
    if (s === "WATCH") {
        showTab("watchlist");
        return;
    }
    if (s === "NEWS") {
        showTab("overview");
        $("news").scrollIntoView({ behavior: "smooth" });
        return;
    }

    let aliases = {
        EURUSD: "EUR/USD",
        GBPUSD: "GBP/USD",
        USDJPY: "USD/JPY",
        EURGBP: "EUR/GBP",
        AUDUSD: "AUD/USD",
        USDCAD: "USD/CAD",
        USDCHF: "USD/CHF",
        NZDUSD: "NZD/USD"
    };
    let symbol = aliases[s] || s;

    if (!/^[A-Z0-9.^/_-]{1,24}$/.test(symbol)) {
        toast("Unknown command. Type HELP.", true);
        return;
    }

    showTab("overview");
    loadMarket(symbol);
}

$("run-command").onclick = () => {
    runCommand($("command").value);
    $("command").value = "";
};

$("command").onkeydown = e => {
    if (e.key === "Enter") $("run-command").click();
};

function clock() {
    $("clock").textContent = new Date().toISOString().slice(11, 19) + " UTC";
}
clock();
setInterval(clock, 1000);

loadMarket("EUR/USD");
setInterval(() => {
    if (!document.hidden) loadMarket();
}, Math.max(30, window.CONFIG.refreshSeconds) * 1000);