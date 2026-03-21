/* ═══════════════════════════════════════════════
   IAA Mobile / User Web App — Main JavaScript
   ═══════════════════════════════════════════════ */
(() => {
"use strict";

const API = "/api";
const STORAGE_KEY = "iaa_device_id";

let deviceId   = localStorage.getItem(STORAGE_KEY);
let homeData   = null;
let charts     = {};
let pollTimer  = null;

/* ─── Helpers ───────────────────────────────── */
const $ = s => document.querySelector(s);
const $$ = s => document.querySelectorAll(s);

async function api(path, opts = {}) {
    const res = await fetch(`${API}${path}`, {
        headers: { "Content-Type": "application/json" },
        ...opts,
    });
    if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || res.statusText);
    }
    return res.json();
}

function fmtDate(iso) {
    const d = new Date(iso);
    return d.toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit" });
}

function timeAgo(iso) {
    const diff = (Date.now() - new Date(iso).getTime()) / 1000;
    if (diff < 60) return "just now";
    if (diff < 3600) return Math.floor(diff / 60) + "m ago";
    if (diff < 86400) return Math.floor(diff / 3600) + "h ago";
    return Math.floor(diff / 86400) + "d ago";
}

function riskClass(level) {
    if (!level) return "";
    return "risk-" + level.toLowerCase();
}

function riskBarColor(level) {
    const m = { LOW: "#16a34a", MODERATE: "#ea580c", HIGH: "#dc2626", CRITICAL: "#7f1d1d" };
    return m[level] || "#6b7280";
}

/* ─── Navigation ────────────────────────────── */
const tabs    = $$(".tab");
const views   = $$(".view");
const tabBar  = $("#tabBar");

function showView(name) {
    views.forEach(v  => v.classList.add("hidden"));
    tabs.forEach(t   => t.classList.remove("active"));

    const map = {
        register: "viewRegister", home: "viewHome", data: "viewData",
        risk: "viewRisk", alerts: "viewAlerts", ranking: "viewRanking", settings: "viewSettings"
    };
    const el = $(`#${map[name]}`);
    if (el) el.classList.remove("hidden");

    const tab = $(`[data-view="${name}"]`);
    if (tab) tab.classList.add("active");
}

tabs.forEach(t => t.addEventListener("click", () => {
    const v = t.dataset.view;
    showView(v);
    if (v === "data")    loadCharts("day");
    if (v === "risk")    loadRiskFull();
    if (v === "alerts")  loadAlerts();
    if (v === "ranking") loadRanking();
    if (v === "settings") populateSettings();
}));

/* ─── Init ──────────────────────────────────── */
async function init() {
    if (!deviceId) {
        tabBar.style.display = "none";
        showView("register");
        return;
    }
    try {
        homeData = await api(`/homes/${deviceId}`);
        tabBar.style.display = "flex";
        showView("home");
        await refreshHome();
        startPolling();
    } catch {
        tabBar.style.display = "none";
        showView("register");
    }
}

/* ─── Registration ──────────────────────────── */
$("#registerForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl  = $("#registerError");
    const okEl   = $("#registerSuccess");
    errEl.style.display = "none";
    okEl.style.display  = "none";

    const payload = {
        device_id:     $("#regDeviceId").value.trim().toLowerCase(),
        home_name:     $("#regHomeName").value.trim(),
        owner_email:   $("#regEmail").value.trim() || null,
        location_desc: $("#regLocation").value.trim() || null,
        latitude:      $("#regLat").value ? parseFloat($("#regLat").value) : null,
        longitude:     $("#regLng").value ? parseFloat($("#regLng").value) : null,
    };

    try {
        homeData = await api("/homes/", { method: "POST", body: JSON.stringify(payload) });
        deviceId = payload.device_id;
        localStorage.setItem(STORAGE_KEY, deviceId);
        okEl.textContent = "Device registered successfully! Redirecting…";
        okEl.style.display = "block";
        setTimeout(() => init(), 1200);
    } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = "block";
    }
});

/* GPS button */
$("#btnGetLocation").addEventListener("click", () => {
    if (!navigator.geolocation) {
        $("#gpsStatus").textContent = "Geolocation not supported";
        return;
    }
    $("#gpsStatus").textContent = "Detecting location…";
    navigator.geolocation.getCurrentPosition(
        (pos) => {
            $("#regLat").value = pos.coords.latitude.toFixed(6);
            $("#regLng").value = pos.coords.longitude.toFixed(6);
            $("#gpsStatus").textContent = "Location detected!";
        },
        (err) => { $("#gpsStatus").textContent = "Error: " + err.message; }
    );
});

/* Connect existing device */
$("#btnConnect").addEventListener("click", async () => {
    const errEl = $("#connectError");
    errEl.style.display = "none";
    const id = $("#connectDeviceId").value.trim().toLowerCase();
    if (!id) return;
    try {
        homeData = await api(`/homes/${id}`);
        deviceId = id;
        localStorage.setItem(STORAGE_KEY, deviceId);
        init();
    } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = "block";
    }
});

/* ─── Home Dashboard ────────────────────────── */
async function refreshHome() {
    if (!deviceId) return;
    try {
        const readings = await api(`/readings/${deviceId}?limit=1`);
        const r = readings[0];
        if (r) {
            $("#liveTemp").textContent  = r.temperature?.toFixed(1) ?? "--";
            $("#liveRH").textContent    = r.humidity?.toFixed(0) ?? "--";
            $("#liveCO2").textContent   = r.co2?.toFixed(0) ?? "--";
            $("#livePM25").textContent  = r.pm25?.toFixed(1) ?? "--";
        } else {
            $("#liveTemp").textContent  = "--";
            $("#liveRH").textContent    = "--";
            $("#liveCO2").textContent   = "--";
            $("#livePM25").textContent  = "--";
        }
        // Status
        const home = await api(`/homes/${deviceId}`);
        homeData = home;
        $("#homeName").textContent = home.home_name;
        const chip = $("#statusChip");
        if (home.last_seen_at) {
            const secs = (Date.now() - new Date(home.last_seen_at).getTime()) / 1000;
            if (secs < 300) {
                chip.className = "status-chip";
                $("#statusText").textContent = "Online";
            } else {
                chip.className = "status-chip offline";
                $("#statusText").textContent = timeAgo(home.last_seen_at);
            }
        } else {
            chip.className = "status-chip offline";
            $("#statusText").textContent = "No data yet";
        }

        // Mini risk
        try {
            const history = await api(`/analysis/${deviceId}/mould-history?limit=1`);
            if (history.length) {
                const a = history[0];
                $("#riskMiniScore").textContent = Math.round(a.risk_score);
                const lvl = a.risk_level;
                $("#riskMiniLevel").textContent = lvl;
                $("#riskMiniLevel").className = "risk-mini-level " + riskClass(lvl);
                const icon = $(".risk-mini-left .material-icons-round");
                icon.className = "material-icons-round " + riskClass(lvl);
            } else {
                $("#riskMiniScore").textContent = "--";
                $("#riskMiniLevel").textContent = "--";
                $("#riskMiniLevel").className = "risk-mini-level";
                const icon = $(".risk-mini-left .material-icons-round");
                icon.className = "material-icons-round";
            }
        } catch {}

        // 24h chart
        await loadHomeChart(currentHomeRange);

        // Last reading card
        await loadLastReading();
        await refreshAlertBadge();
    } catch (err) {
        console.error("refreshHome:", err);
    }
}

async function refreshAlertBadge() {
    try {
        const alerts = await api(`/notifications/${deviceId}?limit=50&unread_only=true`);
        const unread = alerts.length;
        const badge = $("#alertBadge");
        if (unread > 0) {
            badge.textContent = unread > 99 ? "99+" : String(unread);
            badge.style.display = "block";
        } else {
            badge.style.display = "none";
        }
    } catch {
        // silent badge failures should not block UI
    }
}

/* ─── Last Reading Card ─────────────────────── */
async function loadLastReading() {
    try {
        const readings = await api(`/readings/${deviceId}?limit=1`);
        const r = readings[0];
        if (!r) {
            $("#lastReadingTime").textContent = "No readings received yet";
            $("#lastReadingStatus").className = "last-reading-status lr-status-offline";
            $("#lastReadingStatus").textContent = "NO DATA";
            $("#lrTemp").textContent  = "--";
            $("#lrHum").textContent   = "--";
            $("#lrCO2").textContent   = "--";
            $("#lrPM1").textContent   = "--";
            $("#lrPM25").textContent  = "--";
            $("#lrPM10").textContent  = "--";
            $("#lastReadingDevice").textContent = "Device: " + deviceId;
            return;
        }
        const recTime = new Date(r.recorded_at);
        const secsAgo = (Date.now() - recTime.getTime()) / 1000;
        $("#lastReadingTime").textContent = recTime.toLocaleString("en-GB", { day:"numeric", month:"short", year:"numeric", hour:"2-digit", minute:"2-digit", second:"2-digit" });

        const badge = $("#lastReadingStatus");
        if (secsAgo < 120) {
            badge.textContent = "LIVE";
            badge.className = "last-reading-status lr-status-live";
        } else if (secsAgo < 600) {
            badge.textContent = timeAgo(r.recorded_at);
            badge.className = "last-reading-status lr-status-recent";
        } else {
            badge.textContent = timeAgo(r.recorded_at);
            badge.className = "last-reading-status lr-status-offline";
        }

        $("#lrTemp").textContent  = r.temperature?.toFixed(1) ?? "--";
        $("#lrHum").textContent   = r.humidity?.toFixed(0) ?? "--";
        $("#lrCO2").textContent   = r.co2?.toFixed(0) ?? "--";
        $("#lrPM1").textContent   = r.pm1?.toFixed(1) ?? "--";
        $("#lrPM25").textContent  = r.pm25?.toFixed(1) ?? "--";
        $("#lrPM10").textContent  = r.pm10?.toFixed(1) ?? "--";

        $("#lastReadingDevice").textContent = "Device: " + deviceId;
    } catch (err) {
        console.error("loadLastReading:", err);
    }
}

function startPolling() {
    if (pollTimer) clearInterval(pollTimer);
    pollTimer = setInterval(refreshHome, 30000);
}

/* ─── Home Chart with Time Range ────────────── */
let currentHomeRange = "day";

$$(".home-range-picker .btn").forEach(b => b.addEventListener("click", (e) => {
    $$(".home-range-picker .btn").forEach(x => x.classList.remove("active"));
    e.target.classList.add("active");
    currentHomeRange = e.target.dataset.hrange;
    loadHomeChart(currentHomeRange);
}));

async function loadHomeChart(range) {
    const now = new Date();
    let data, timeUnit;

    if (range === "year") {
        // Last 365 days — use daily summaries
        const start = new Date(now - 365 * 86400e3);
        data = await api(`/readings/${deviceId}/daily?start=${start.toISOString()}&end=${now.toISOString()}`);
        data.reverse();
        data = data.map(r => ({ time: new Date(r.day_date), temp: r.avg_temperature, hum: r.avg_humidity }));
        timeUnit = "month";
    } else if (range === "month") {
        // Last 30 days — use daily summaries (week view)
        const start = new Date(now - 30 * 86400e3);
        data = await api(`/readings/${deviceId}/daily?start=${start.toISOString()}&end=${now.toISOString()}`);
        data.reverse();
        data = data.map(r => ({ time: new Date(r.day_date), temp: r.avg_temperature, hum: r.avg_humidity }));
        timeUnit = "week";
    } else if (range === "week") {
        // Last 7 days — use hourly summaries
        const start = new Date(now - 7 * 86400e3);
        data = await api(`/readings/${deviceId}/hourly?start=${start.toISOString()}&end=${now.toISOString()}`);
        data.reverse();
        data = data.map(r => ({ time: new Date(r.hour_start), temp: r.avg_temperature, hum: r.avg_humidity }));
        timeUnit = "day";
    } else {
        // Last 24 hours — use raw readings
        const start = new Date(now - 24 * 3600e3);
        data = await api(`/readings/${deviceId}?start=${start.toISOString()}&end=${now.toISOString()}&limit=2000`);
        data.reverse();
        data = data.map(r => ({ time: new Date(r.recorded_at), temp: r.temperature, hum: r.humidity }));
        timeUnit = "hour";
    }

    const labels = data.map(r => r.time);
    const tempData = data.map(r => r.temp);
    const humData  = data.map(r => r.hum);

    if (charts.h24) charts.h24.destroy();
    charts.h24 = new Chart($("#chart24h"), {
        type: "line",
        data: {
            labels,
            datasets: [
                { label: "Temperature °C", data: tempData, borderColor: "#ef4444", backgroundColor: "rgba(239,68,68,.1)", fill: true, tension: .3, pointRadius: 0 },
                { label: "Humidity %", data: humData, borderColor: "#3b82f6", backgroundColor: "rgba(59,130,246,.1)", fill: true, tension: .3, pointRadius: 0, yAxisID: "y1" },
            ],
        },
        options: {
            responsive: true, maintainAspectRatio: false,
            interaction: { mode: "index", intersect: false },
            scales: {
                x: { type: "time", time: { unit: timeUnit }, ticks: { maxTicksLimit: 8, font: { size: 10 } } },
                y:  { position: "left", title: { display: true, text: "°C" }, ticks: { font: { size: 10 } } },
                y1: { position: "right", title: { display: true, text: "%" }, grid: { drawOnChartArea: false }, ticks: { font: { size: 10 } } },
            },
            plugins: { legend: { labels: { font: { size: 11 }, boxWidth: 12 } } },
        },
    });
}

/* ─── Data Charts ───────────────────────────── */
$$(".range-picker .btn").forEach(b => b.addEventListener("click", (e) => {
    $$(".range-picker .btn").forEach(x => x.classList.remove("active"));
    e.target.classList.add("active");
    loadCharts(e.target.dataset.range);
}));

async function loadCharts(range) {
    const now = new Date();
    let start, unit;
    if (range === "week") { start = new Date(now - 7 * 86400e3); unit = "day"; }
    else if (range === "month") { start = new Date(now - 30 * 86400e3); unit = "day"; }
    else { start = new Date(now - 24 * 3600e3); unit = "hour"; }

    let data;
    if (range === "day") {
        data = await api(`/readings/${deviceId}?start=${start.toISOString()}&end=${now.toISOString()}&limit=5000`);
    } else {
        data = await api(`/readings/${deviceId}/hourly?start=${start.toISOString()}&end=${now.toISOString()}`);
    }
    data.reverse();

    const labels = data.map(r => new Date(r.recorded_at || r.hour_start));
    const getField = (f) => data.map(r => r[f] ?? r["avg_" + f] ?? null);

    // Temp + Humidity
    if (charts.tempHum) charts.tempHum.destroy();
    charts.tempHum = new Chart($("#chartTempHum"), {
        type: "line",
        data: {
            labels,
            datasets: [
                { label: "Temp °C", data: getField("temperature"), borderColor: "#ef4444", fill: false, tension: .3, pointRadius: 0 },
                { label: "Humidity %", data: getField("humidity"), borderColor: "#3b82f6", fill: false, tension: .3, pointRadius: 0, yAxisID: "y1" },
            ],
        },
        options: chartOpts(unit, "°C", "%"),
    });

    // CO2
    if (charts.co2) charts.co2.destroy();
    charts.co2 = new Chart($("#chartCO2"), {
        type: "line",
        data: {
            labels,
            datasets: [{ label: "CO₂ ppm", data: getField("co2"), borderColor: "#8b5cf6", fill: true, backgroundColor: "rgba(139,92,246,.08)", tension: .3, pointRadius: 0 }],
        },
        options: chartOpts(unit, "ppm"),
    });

    // PM
    if (charts.pm) charts.pm.destroy();
    charts.pm = new Chart($("#chartPM"), {
        type: "line",
        data: {
            labels,
            datasets: [
                { label: "PM2.5", data: getField("pm25"), borderColor: "#f59e0b", fill: false, tension: .3, pointRadius: 0 },
                { label: "PM10", data: getField("pm10"), borderColor: "#84cc16", fill: false, tension: .3, pointRadius: 0 },
            ],
        },
        options: chartOpts(unit, "μg/m³"),
    });
}

function chartOpts(unit, yLabel, y1Label) {
    const o = {
        responsive: true, maintainAspectRatio: false,
        interaction: { mode: "index", intersect: false },
        scales: {
            x: { type: "time", time: { unit }, ticks: { maxTicksLimit: 8, font: { size: 10 } } },
            y: { position: "left", title: { display: true, text: yLabel }, ticks: { font: { size: 10 } } },
        },
        plugins: { legend: { labels: { font: { size: 11 }, boxWidth: 12 } } },
    };
    if (y1Label) {
        o.scales.y1 = { position: "right", title: { display: true, text: y1Label }, grid: { drawOnChartArea: false }, ticks: { font: { size: 10 } } };
    }
    return o;
}

/* ─── Risk Full View ────────────────────────── */
async function loadRiskFull() {
    try {
        const history = await api(`/analysis/${deviceId}/mould-history?limit=30`);
        if (!history.length) {
            $("#riskScoreText").textContent = "--";
            $("#riskLevelText").textContent = "No assessment yet";
            $("#riskBars").innerHTML = "";
            $("#riskRecs").innerHTML = "";
            $("#riskHistory").innerHTML = '<div class="empty-state"><span class="material-icons-round">shield</span><p>No assessments yet. Press the button below to run one.</p></div>';
            // Clear gauge
            const canvas = $("#riskGauge");
            const ctx = canvas.getContext("2d");
            ctx.clearRect(0, 0, canvas.width, canvas.height);
            return;
        }
        const a = history[0];
        renderGauge(a.risk_score, a.risk_level);

        // Bars
        const bars = [
            { label: "Humidity", value: a.humidity_score, max: 35 },
            { label: "Temperature", value: a.temperature_score, max: 25 },
            { label: "Ventilation", value: a.ventilation_score, max: 20 },
            { label: "Duration", value: a.duration_score, max: 10 },
        ];
        const barsDiv = $("#riskBars");
        barsDiv.innerHTML = bars.map(b => {
            const pct = Math.min(100, (b.value / b.max) * 100);
            const color = riskBarColor(a.risk_level);
            return `<div class="risk-bar-row">
                <span class="risk-bar-label">${b.label}</span>
                <div class="risk-bar-track"><div class="risk-bar-fill" style="width:${pct}%;background:${color}"></div></div>
                <span class="risk-bar-val">${b.value?.toFixed(1) ?? 0}/${b.max}</span>
            </div>`;
        }).join("");

        // Recommendations
        const recs = a.details_json?.recommendations || [];
        const recsDiv = $("#riskRecs");
        if (recs.length) {
            recsDiv.innerHTML = recs.map(r => {
                let cls = "";
                if (r.includes("CRITICAL")) cls = "danger";
                else if (r.includes("elevated") || r.includes("concern")) cls = "warn";
                return `<div class="risk-rec ${cls}">${r}</div>`;
            }).join("");
        }

        // History list
        const histDiv = $("#riskHistory");
        histDiv.innerHTML = history.map(h => `
            <div class="history-item">
                <span class="history-date">${fmtDate(h.assessed_at)}</span>
                <span class="history-score ${riskClass(h.risk_level)}">${Math.round(h.risk_score)} — ${h.risk_level}</span>
            </div>
        `).join("");
    } catch (err) {
        console.error("loadRiskFull:", err);
    }
}

function renderGauge(score, level) {
    const canvas = $("#riskGauge");
    const ctx = canvas.getContext("2d");
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    const cx = canvas.width / 2, cy = canvas.height - 10, radius = 100;
    const startAngle = Math.PI, endAngle = 2 * Math.PI;
    const scoreAngle = startAngle + (score / 100) * Math.PI;

    // Background arc
    ctx.beginPath();
    ctx.arc(cx, cy, radius, startAngle, endAngle);
    ctx.lineWidth = 18;
    ctx.strokeStyle = "#e5e7eb";
    ctx.lineCap = "round";
    ctx.stroke();

    // Score arc
    const colors = { LOW: "#16a34a", MODERATE: "#ea580c", HIGH: "#dc2626", CRITICAL: "#7f1d1d" };
    ctx.beginPath();
    ctx.arc(cx, cy, radius, startAngle, scoreAngle);
    ctx.lineWidth = 18;
    ctx.strokeStyle = colors[level] || "#6b7280";
    ctx.lineCap = "round";
    ctx.stroke();

    $("#riskScoreText").textContent = Math.round(score);
    $("#riskScoreText").className = "gauge-score " + riskClass(level);
    $("#riskLevelText").textContent = level;
    $("#riskLevelText").className = "gauge-level " + riskClass(level);
}

$("#btnRunAssessment").addEventListener("click", async () => {
    try {
        const result = await api(`/analysis/${deviceId}/mould-risk`, { method: "POST" });
        if (result.risk_score !== undefined) loadRiskFull();
    } catch (err) { alert("Assessment failed: " + err.message); }
});

/* Click mini risk card to go to risk tab */
$("#riskMiniCard").addEventListener("click", () => {
    showView("risk");
    loadRiskFull();
});

/* ─── Alerts ────────────────────────────────── */
async function loadAlerts() {
    try {
        const alerts = await api(`/notifications/${deviceId}?limit=50`);
        const container = $("#alertsList");
        if (!alerts.length) {
            container.innerHTML = `<div class="empty-state"><span class="material-icons-round">notifications_none</span><p>No notifications yet</p></div>`;
            return;
        }
        container.innerHTML = alerts.map(a => `
            <div class="alert-item severity-${a.severity} ${a.is_read ? "" : "unread"}">
                <div class="alert-title">${a.title}</div>
                <div class="alert-msg">${a.message}</div>
                <div class="alert-time">${fmtDate(a.created_at)}</div>
            </div>
        `).join("");

        // Update badge
        const unread = alerts.filter(a => !a.is_read).length;
        const badge = $("#alertBadge");
        if (unread > 0) {
            badge.textContent = unread;
            badge.style.display = "block";
        } else {
            badge.style.display = "none";
        }
    } catch (err) {
        console.error("loadAlerts:", err);
    }
}

/* ─── Ranking ───────────────────────────────── */
async function loadRanking() {
    try {
        const data = await api(`/rankings/device/${deviceId}`);
        if (!data.has_ranking) {
            $("#rankPosition").textContent = "--";
            $("#rankTotal").textContent = "--";
            $("#rankScore").textContent = "--";
            $("#rankComponents").innerHTML = '<p style="color:var(--text-3);text-align:center">Rankings are computed daily. Check back tomorrow.</p>';
            $("#leaderboardList").innerHTML = '<div class="empty-state"><span class="material-icons-round">leaderboard</span><p>Rankings will appear after the daily computation</p></div>';
            return;
        }

        // Hero card
        $("#rankPosition").textContent = data.rank_position;
        $("#rankTotal").textContent = data.total_homes;
        $("#rankScore").textContent = Math.round(data.overall_score);

        // Component scores
        const comps = [
            { label: "Air Quality", value: data.air_quality_score, color: "#16a34a" },
            { label: "Humidity", value: data.humidity_score, color: "#3b82f6" },
            { label: "Ventilation", value: data.ventilation_score, color: "#8b5cf6" },
            { label: "Temperature", value: data.temperature_score, color: "#ef4444" },
        ];
        $("#rankComponents").innerHTML = comps.map(c => {
            const pct = Math.min(100, c.value ?? 0);
            return `<div class="rank-comp-row">
                <span class="rank-comp-label">${c.label}</span>
                <div class="rank-comp-track"><div class="rank-comp-fill" style="width:${pct}%;background:${c.color}"></div></div>
                <span class="rank-comp-val">${pct.toFixed(0)}</span>
            </div>`;
        }).join("");

        // Leaderboard
        const lb = data.leaderboard || [];
        if (lb.length === 0) {
            $("#leaderboardList").innerHTML = '<div class="empty-state"><span class="material-icons-round">leaderboard</span><p>No leaderboard data</p></div>';
            return;
        }
        $("#leaderboardList").innerHTML = lb.map(r => {
            const isMe = r.home_id === data.home_id;
            const rankCls = r.rank_position === 1 ? "gold" : r.rank_position === 2 ? "silver" : r.rank_position === 3 ? "bronze" : "";
            return `<div class="lb-item ${isMe ? "me" : ""}">
                <div class="lb-rank ${rankCls}">${r.rank_position}</div>
                <div class="lb-name">${r.home_name || "Home"}${isMe ? " (You)" : ""}</div>
                <div class="lb-score">${Math.round(r.overall_score)}/100</div>
            </div>`;
        }).join("");
    } catch (err) {
        console.error("loadRanking:", err);
    }
}

/* ─── Settings ──────────────────────────────── */
function populateSettings() {
    if (!homeData) return;
    $("#settingsDeviceId").value          = homeData.device_id || "";
    $("#settingsHomeName").value          = homeData.home_name || "";
    $("#settingsLocation").value          = homeData.location_desc || "";
    $("#settingsLat").value               = homeData.latitude ?? "";
    $("#settingsLng").value               = homeData.longitude ?? "";
    $("#settingsRegistered").textContent  = fmtDate(homeData.registered_at);
    $("#settingsStatus").textContent      = homeData.is_active ? "Active" : "Inactive";
    $("#settingsServer").textContent      = window.location.host;
    $("#settingsError").style.display     = "none";
    $("#settingsSuccess").style.display   = "none";
}

$("#settingsForm").addEventListener("submit", async (e) => {
    e.preventDefault();
    if (!deviceId) return;

    const errEl = $("#settingsError");
    const okEl = $("#settingsSuccess");
    errEl.style.display = "none";
    okEl.style.display = "none";

    const nextDeviceId = $("#settingsDeviceId").value.trim().toLowerCase();
    const payload = {
        device_id: nextDeviceId,
        home_name: $("#settingsHomeName").value.trim(),
        location_desc: $("#settingsLocation").value.trim() || null,
        latitude: $("#settingsLat").value ? parseFloat($("#settingsLat").value) : null,
        longitude: $("#settingsLng").value ? parseFloat($("#settingsLng").value) : null,
    };

    if (!payload.device_id || !payload.home_name) {
        errEl.textContent = "Device ID and Home Name are required.";
        errEl.style.display = "block";
        return;
    }

    try {
        const updated = await api(`/homes/${deviceId}`, {
            method: "PUT",
            body: JSON.stringify(payload),
        });
        homeData = updated;

        if (updated.device_id && updated.device_id !== deviceId) {
            deviceId = updated.device_id;
            localStorage.setItem(STORAGE_KEY, deviceId);
        }

        okEl.textContent = "Settings saved.";
        okEl.style.display = "block";
        populateSettings();
        await refreshHome();
    } catch (err) {
        errEl.textContent = err.message;
        errEl.style.display = "block";
    }
});

$("#btnDisconnect").addEventListener("click", () => {
    if (!confirm("Disconnect this device? You can reconnect later.")) return;
    localStorage.removeItem(STORAGE_KEY);
    deviceId = null;
    homeData = null;
    if (pollTimer) clearInterval(pollTimer);
    init();
});

/* ─── Start ─────────────────────────────────── */
init();

})();
