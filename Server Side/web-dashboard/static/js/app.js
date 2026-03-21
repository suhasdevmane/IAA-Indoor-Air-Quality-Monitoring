/**
 * IAA Indoor Air Quality Dashboard — Main Application
 * =====================================================
 * Fetches data from the FastAPI backend and renders charts,
 * risk gauges, rankings, and notifications.
 */

const API = '';  // relative — nginx proxies /api/* to backend

// ── State ────────────────────────────────────────────────
let currentDevice = null;
let charts = {};

// ── Initialise ───────────────────────────────────────────
document.addEventListener('DOMContentLoaded', async () => {
    await loadHomes();
    setupRangeButtons();
    setupRankingButtons();
    document.getElementById('btnRefreshRisk').addEventListener('click', refreshRisk);
});

// ── Homes dropdown ───────────────────────────────────────
async function loadHomes() {
    const res = await fetch(`${API}/api/homes/`);
    const homes = await res.json();
    const sel = document.getElementById('deviceSelect');
    sel.innerHTML = '';
    homes.forEach(h => {
        const opt = document.createElement('option');
        opt.value = h.device_id;
        opt.textContent = `${h.home_name} (${h.device_id.slice(-8)})`;
        sel.appendChild(opt);
    });
    sel.addEventListener('change', () => switchDevice(sel.value));
    if (homes.length > 0) switchDevice(homes[0].device_id);
}

async function switchDevice(deviceId) {
    currentDevice = deviceId;
    await Promise.all([
        loadLatestReadings(),
        loadChartData('day'),
        loadRisk(),
        loadMouldHistory(),
        loadNotifications(),
    ]);
    loadRankings('DAILY');
}

// ── Latest readings ──────────────────────────────────────
async function loadLatestReadings() {
    const res = await fetch(`${API}/api/readings/${currentDevice}?limit=1`);
    const data = await res.json();
    if (data.length === 0) return;
    const r = data[0];
    document.getElementById('livePM25').textContent = r.pm25?.toFixed(1) ?? '--';
    document.getElementById('livePM10').textContent = r.pm10?.toFixed(1) ?? '--';
    document.getElementById('liveCO2').textContent = r.co2?.toFixed(0) ?? '--';
    document.getElementById('liveTemp').textContent = r.temperature?.toFixed(1) ?? '--';
    document.getElementById('liveRH').textContent = r.humidity?.toFixed(1) ?? '--';
    // Dew point calc (Magnus formula)
    if (r.temperature != null && r.humidity != null) {
        const a = 17.27, b = 237.7;
        const alpha = (a * r.temperature) / (b + r.temperature) + Math.log(r.humidity / 100);
        const dew = (b * alpha) / (a - alpha);
        document.getElementById('liveDew').textContent = dew.toFixed(1);
    }
}

// ── Chart data ───────────────────────────────────────────
function setupRangeButtons() {
    document.querySelectorAll('.chart-controls .btn').forEach(btn => {
        btn.addEventListener('click', function() {
            document.querySelectorAll('.chart-controls .btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            loadChartData(this.dataset.range);
        });
    });
}

async function loadChartData(range) {
    let endpoint, labelFormat;
    if (range === 'day') {
        endpoint = `/api/readings/${currentDevice}/hourly?`;
        labelFormat = 'hour';
    } else if (range === 'week') {
        const start = new Date(Date.now() - 7 * 86400000).toISOString();
        endpoint = `/api/readings/${currentDevice}/hourly?start=${start}`;
        labelFormat = 'day-hour';
    } else {
        endpoint = `/api/readings/${currentDevice}/daily?`;
        labelFormat = 'date';
    }

    const res = await fetch(`${API}${endpoint}`);
    const data = await res.json();
    if (data.length === 0) return;

    const sorted = data.reverse();  // oldest first
    const labels = sorted.map(d => d.hour_start || d.day_date);

    renderChart('chartTemp', 'Temperature (°C)', labels, sorted.map(d => d.avg_temperature), '#f97316');
    renderChart('chartHumidity', 'Humidity (%)', labels, sorted.map(d => d.avg_humidity), '#3b82f6');
    renderChart('chartCO2', 'CO₂ (ppm)', labels, sorted.map(d => d.avg_co2), '#8b5cf6');
    renderChart('chartPM', 'PM2.5 (ug/m³)', labels, sorted.map(d => d.avg_pm25), '#10b981');
}

function renderChart(canvasId, label, labels, dataPoints, color) {
    if (charts[canvasId]) charts[canvasId].destroy();
    const ctx = document.getElementById(canvasId).getContext('2d');
    charts[canvasId] = new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [{
                label,
                data: dataPoints,
                borderColor: color,
                backgroundColor: color + '22',
                fill: true,
                tension: 0.3,
                pointRadius: 1,
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: {
                    type: 'time',
                    time: { tooltipFormat: 'PPpp' },
                    ticks: { maxTicksLimit: 12 }
                },
                y: { beginAtZero: false }
            },
            plugins: { legend: { display: false } }
        }
    });
}

// ── Mould risk ───────────────────────────────────────────
async function loadRisk() {
    const res = await fetch(`${API}/api/analysis/${currentDevice}/mould-history?limit=1`);
    const data = await res.json();
    if (data.length === 0) {
        document.getElementById('riskScore').textContent = '--';
        document.getElementById('riskLevel').textContent = 'No assessment yet';
        return;
    }
    displayRisk(data[0]);
}

async function refreshRisk() {
    const res = await fetch(`${API}/api/analysis/${currentDevice}/mould-risk?hours=24`, { method: 'POST' });
    const data = await res.json();
    if (data.error) {
        document.getElementById('riskLevel').textContent = data.error;
        return;
    }
    displayRisk(data);
    loadNotifications();
}

function displayRisk(r) {
    const scoreEl = document.getElementById('riskScore');
    const levelEl = document.getElementById('riskLevel');
    scoreEl.textContent = r.risk_score;
    levelEl.textContent = r.risk_level;
    levelEl.className = `risk-label risk-${r.risk_level}`;
    scoreEl.className = `risk-score risk-${r.risk_level}`;

    // Breakdown
    const bd = document.getElementById('riskBreakdown');
    bd.innerHTML = `
        <div class="rb-item">Humidity <span class="rb-val">${r.humidity_score}/35</span></div>
        <div class="rb-item">Temperature <span class="rb-val">${r.temperature_score}/25</span></div>
        <div class="rb-item">Ventilation <span class="rb-val">${r.ventilation_score}/20</span></div>
        <div class="rb-item">Duration <span class="rb-val">${r.duration_score}/10</span></div>
        ${r.dew_point_avg != null ? `<div class="rb-item">Dew Point <span class="rb-val">${r.dew_point_avg}°C</span></div>` : ''}
    `;

    // Recommendations
    const recs = r.recommendations || (r.details_json?.recommendations) || [];
    const recEl = document.getElementById('recommendations');
    recEl.innerHTML = recs.map(t => `<p>${t}</p>`).join('');
}

// ── Mould risk history chart ─────────────────────────────
async function loadMouldHistory() {
    const res = await fetch(`${API}/api/analysis/${currentDevice}/mould-history?limit=60`);
    const data = await res.json();
    if (data.length === 0) return;
    const sorted = data.reverse();
    const labels = sorted.map(d => d.assessed_at);
    const scores = sorted.map(d => d.risk_score);

    if (charts['chartMouldRisk']) charts['chartMouldRisk'].destroy();
    const ctx = document.getElementById('chartMouldRisk').getContext('2d');
    charts['chartMouldRisk'] = new Chart(ctx, {
        type: 'bar',
        data: {
            labels,
            datasets: [{
                label: 'Mould Risk Score',
                data: scores,
                backgroundColor: scores.map(s =>
                    s >= 76 ? '#7c2d12' : s >= 51 ? '#dc2626' : s >= 26 ? '#f59e0b' : '#16a34a'
                ),
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            scales: {
                x: { type: 'time', ticks: { maxTicksLimit: 15 } },
                y: { beginAtZero: true, max: 100 }
            },
            plugins: { legend: { display: false } }
        }
    });
}

// ── Rankings ─────────────────────────────────────────────
function setupRankingButtons() {
    document.querySelectorAll('.ranking-controls .btn').forEach(btn => {
        btn.addEventListener('click', function() {
            document.querySelectorAll('.ranking-controls .btn').forEach(b => b.classList.remove('active'));
            this.classList.add('active');
            loadRankings(this.dataset.period);
        });
    });
}

async function loadRankings(period) {
    const res = await fetch(`${API}/api/rankings/${period}`);
    const data = await res.json();
    const tbody = document.querySelector('#rankingTable tbody');
    if (data.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:#94a3b8">No rankings available yet</td></tr>';
        return;
    }
    tbody.innerHTML = data.map(r => {
        const cls = r.rank_position <= 3 ? `rank-${r.rank_position}` : 'rank-other';
        return `<tr>
            <td><span class="rank-badge ${cls}">${r.rank_position}</span></td>
            <td>${r.home_name}</td>
            <td><strong>${r.overall_score.toFixed(0)}</strong>/100</td>
            <td>${r.air_quality_score?.toFixed(0) ?? '-'}</td>
            <td>${r.humidity_score?.toFixed(0) ?? '-'}</td>
            <td>${r.ventilation_score?.toFixed(0) ?? '-'}</td>
            <td>${r.temperature_score?.toFixed(0) ?? '-'}</td>
        </tr>`;
    }).join('');
}

// ── Notifications ────────────────────────────────────────
async function loadNotifications() {
    const res = await fetch(`${API}/api/notifications/${currentDevice}?limit=20`);
    const data = await res.json();
    const container = document.getElementById('notificationList');
    if (data.length === 0) {
        container.innerHTML = '<p style="color:#94a3b8;text-align:center">No notifications</p>';
        return;
    }
    const icons = { INFO: 'ℹ️', WARNING: '⚠️', ALERT: '🔴', CRITICAL: '🚨' };
    container.innerHTML = data.map(n => `
        <div class="notif-item notif-${n.severity}">
            <div class="notif-icon">${icons[n.severity] || 'ℹ️'}</div>
            <div class="notif-body">
                <div class="notif-title">${n.title}</div>
                <div class="notif-time">${new Date(n.created_at).toLocaleString()}</div>
                <div class="notif-msg">${n.message.replace(/\n/g, '<br>')}</div>
            </div>
        </div>
    `).join('');
}
