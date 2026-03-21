/* ═══════════════════════════════════════
   IAA Owner Admin — Application Logic
   ═══════════════════════════════════════ */

const API = '/api';
let map = null;
let mapMarkers = [];
let allDevices = [];
let devicesCache = [];
let filteredDevices = [];
let charts = {};
const DEVICES_STATE_KEY = 'iaa-owner-devices-state-v1';
let devicesState = {
    q: '',
    status: 'all',
    risk: 'all',
    sort_by: 'registered_at',
    sort_dir: 'desc',
    page: 1,
    page_size: 25,
    total_pages: 1,
};
let deviceSearchTimer = null;

// ─── Navigation ───
const pages = {
    dashboard: { el: 'pageDashboard', title: 'Dashboard',  load: loadDashboard },
    devices:   { el: 'pageDevices',   title: 'Devices',    load: loadDevices },
    map:       { el: 'pageMap',       title: 'Device Map',  load: loadMap },
    analytics: { el: 'pageAnalytics', title: 'Analytics',   load: loadAnalytics },
    rankings:  { el: 'pageRankings',  title: 'Rankings',    load: () => loadRankingsPage('DAILY') },
    alerts:    { el: 'pageAlerts',    title: 'Alerts',      load: loadAlerts },
    reports:   { el: 'pageReports',   title: 'Reports',     load: loadReports },
};

document.querySelectorAll('[data-page]').forEach(el => {
    el.addEventListener('click', e => {
        e.preventDefault();
        navigate(el.dataset.page);
    });
});

function navigate(page) {
    Object.values(pages).forEach(p => document.getElementById(p.el).classList.add('hidden'));
    document.getElementById(pages[page].el).classList.remove('hidden');
    document.querySelectorAll('.nav-item').forEach(n => n.classList.remove('active'));
    document.querySelector(`.nav-item[data-page="${page}"]`)?.classList.add('active');
    document.getElementById('topbarTitle').textContent = pages[page].title;
    pages[page].load();
    // close sidebar on mobile
    document.getElementById('sidebar').classList.remove('open');
}

// ─── Mobile menu ───
document.getElementById('menuToggle').addEventListener('click', () => {
    document.getElementById('sidebar').classList.toggle('open');
});

// ─── API Helpers ───
async function api(path, opts = {}) {
    const r = await fetch(API + path, {
        headers: { 'Content-Type': 'application/json' },
        ...opts,
    });
    if (!r.ok) {
        let detail = '';
        try {
            const body = await r.json();
            detail = body?.detail || body?.message || '';
        } catch {
            detail = await r.text();
        }
        throw new Error(detail ? `${detail}` : `API ${r.status}`);
    }
    return r.json();
}

function timeAgo(iso) {
    if (!iso) return 'Never';
    const diff = (Date.now() - new Date(iso).getTime()) / 1000;
    if (diff < 60) return 'Just now';
    if (diff < 3600) return Math.floor(diff / 60) + 'm ago';
    if (diff < 86400) return Math.floor(diff / 3600) + 'h ago';
    return Math.floor(diff / 86400) + 'd ago';
}

function riskClass(score) {
    if (score == null) return 'na';
    if (score < 30) return 'low';
    if (score < 60) return 'moderate';
    if (score < 80) return 'high';
    return 'critical';
}

function riskLabel(score) {
    if (score == null) return 'N/A';
    const cls = riskClass(score);
    return cls.charAt(0).toUpperCase() + cls.slice(1);
}

function isOnline(lastSeen) {
    if (!lastSeen) return false;
    return (Date.now() - new Date(lastSeen).getTime()) < 5 * 60 * 1000;
}

function destroyChart(key) {
    if (charts[key]) { charts[key].destroy(); delete charts[key]; }
}

// ═══════════ DASHBOARD ═══════════
async function loadDashboard() {
    try {
        const [dash, alertData] = await Promise.all([
            api('/owner/dashboard'),
            api('/owner/alerts?limit=8')
        ]);

        document.getElementById('kpiTotal').textContent    = dash.total_devices || 0;
        document.getElementById('kpiOnline').textContent   = dash.online_devices || 0;
        document.getElementById('kpiOffline').textContent  = (dash.total_devices || 0) - (dash.online_devices || 0);
        document.getElementById('kpiAlerts').textContent   = dash.unread_alerts || 0;
        document.getElementById('dashRefreshTime').textContent = 'Updated ' + new Date().toLocaleTimeString();

        // Risk distribution doughnut
        destroyChart('riskDist');
        const rd = dash.risk_distribution || {};
        charts.riskDist = new Chart(document.getElementById('chartRiskDist'), {
            type: 'doughnut',
            data: {
                labels: ['Low', 'Moderate', 'High', 'Critical'],
                datasets: [{
                    data: [rd.low || 0, rd.moderate || 0, rd.high || 0, rd.critical || 0],
                    backgroundColor: ['#16a34a', '#f59e0b', '#dc2626', '#7f1d1d'],
                    borderWidth: 0
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } }
        });

        // Status doughnut
        destroyChart('devStatus');
        const onCount = dash.online_devices || 0;
        const offCount = (dash.total_devices || 0) - onCount;
        charts.devStatus = new Chart(document.getElementById('chartDeviceStatus'), {
            type: 'doughnut',
            data: {
                labels: ['Online', 'Offline'],
                datasets: [{ data: [onCount, offCount], backgroundColor: ['#16a34a', '#94a3b8'], borderWidth: 0 }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { position: 'bottom' } } }
        });

        // Recent alerts
        const list = document.getElementById('recentAlertsList');
        const alerts = alertData.alerts || alertData || [];
        if (alerts.length === 0) {
            list.innerHTML = '<p style="color:var(--txt-muted);padding:12px">No alerts yet.</p>';
        } else {
            list.innerHTML = alerts.map(a => `
                <div class="alert-row">
                    <div class="alert-severity ${a.severity || 'info'}"></div>
                    <div class="alert-body">
                        <div class="alert-msg">${esc(a.message)}</div>
                        <div class="alert-meta">${esc(a.home_name || a.device_id || '')} · ${timeAgo(a.created_at)}</div>
                    </div>
                </div>`).join('');
        }

        // Update alert badge
        updateAlertBadge(dash.unread_alerts || 0);
    } catch (e) {
        console.error('Dashboard load error:', e);
    }
}

function updateAlertBadge(count) {
    const badge = document.getElementById('navAlertBadge');
    if (count > 0) {
        badge.style.display = '';
        badge.textContent = count > 99 ? '99+' : count;
    } else {
        badge.style.display = 'none';
    }
}

// ═══════════ DEVICES ═══════════
loadDevicesState();
syncDevicesControls();

async function fetchAllDevices() {
    const pageSize = 200;
    let page = 1;
    let totalPages = 1;
    const items = [];

    while (page <= totalPages) {
        const data = await api(`/owner/devices?page=${page}&page_size=${pageSize}&sort_by=registered_at&sort_dir=desc`);
        const rows = data.devices || [];
        const pagination = data.pagination || {};
        totalPages = pagination.total_pages || 1;
        items.push(...rows);
        page += 1;
    }

    return items;
}

async function loadDevices(forceRefresh = false) {
    try {
        if (forceRefresh || devicesCache.length === 0) {
            devicesCache = await fetchAllDevices();
            allDevices = devicesCache;
            populateDeviceDropdowns(allDevices);
        }

        applyDevicesView();
    } catch (e) {
        console.error('Devices load error:', e);
    }
}

function applyDevicesView() {
    const q = devicesState.q.trim().toLowerCase();
    const riskTarget = devicesState.risk.toUpperCase();
    let rows = [...devicesCache];

    rows = rows.filter(d => {
        const online = isOnline(d.last_seen_at);
        if (devicesState.status === 'online' && !online) return false;
        if (devicesState.status === 'offline' && online) return false;
        if (devicesState.status === 'active' && d.is_active === false) return false;
        if (devicesState.status === 'inactive' && d.is_active !== false) return false;

        if (riskTarget !== 'ALL') {
            const level = (d.risk_level || '').toUpperCase();
            if (level !== riskTarget) return false;
        }

        if (q) {
            const location = d.location_desc || (d.latitude != null && d.longitude != null ? `${d.latitude},${d.longitude}` : '');
            const blob = `${d.device_id || ''} ${d.home_name || ''} ${location}`.toLowerCase();
            if (!blob.includes(q)) return false;
        }

        return true;
    });

    rows.sort((a, b) => compareDevices(a, b, devicesState.sort_by, devicesState.sort_dir));
    filteredDevices = rows;

    const total = rows.length;
    devicesState.total_pages = Math.max(1, Math.ceil(total / devicesState.page_size));
    if (devicesState.page > devicesState.total_pages) devicesState.page = devicesState.total_pages;
    if (devicesState.page < 1) devicesState.page = 1;

    const start = (devicesState.page - 1) * devicesState.page_size;
    const pageRows = rows.slice(start, start + devicesState.page_size);

    renderDeviceTable(pageRows);
    renderDevicesPagination(total, devicesCache.length);
    updateSortIndicators();
    persistDevicesState();
}

function compareDevices(a, b, sortBy, sortDir) {
    const dir = sortDir === 'asc' ? 1 : -1;
    const aOnline = isOnline(a.last_seen_at);
    const bOnline = isOnline(b.last_seen_at);
    const aLocation = (a.location_desc || '').toLowerCase();
    const bLocation = (b.location_desc || '').toLowerCase();
    const aRisk = a.risk_score == null ? -1 : Number(a.risk_score);
    const bRisk = b.risk_score == null ? -1 : Number(b.risk_score);
    const aSeen = a.last_seen_at ? new Date(a.last_seen_at).getTime() : 0;
    const bSeen = b.last_seen_at ? new Date(b.last_seen_at).getTime() : 0;
    const aReg = a.registered_at ? new Date(a.registered_at).getTime() : 0;
    const bReg = b.registered_at ? new Date(b.registered_at).getTime() : 0;

    const cmpStr = (x, y) => x.localeCompare(y);

    let cmp = 0;
    if (sortBy === 'status') cmp = Number(aOnline) - Number(bOnline);
    else if (sortBy === 'device_id') cmp = cmpStr((a.device_id || '').toLowerCase(), (b.device_id || '').toLowerCase());
    else if (sortBy === 'home_name') cmp = cmpStr((a.home_name || '').toLowerCase(), (b.home_name || '').toLowerCase());
    else if (sortBy === 'location') cmp = cmpStr(aLocation, bLocation);
    else if (sortBy === 'risk') cmp = aRisk - bRisk;
    else if (sortBy === 'last_seen_at') cmp = aSeen - bSeen;
    else if (sortBy === 'actions') cmp = Number(a.is_active !== false) - Number(b.is_active !== false);
    else cmp = aReg - bReg;

    if (cmp === 0) {
        cmp = cmpStr((a.device_id || '').toLowerCase(), (b.device_id || '').toLowerCase());
    }
    return cmp * dir;
}

function renderDeviceTable(devices) {
    const tbody = document.getElementById('devicesTableBody');
    if (devices.length === 0) {
        tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--txt-muted);padding:32px">No devices registered.</td></tr>';
        return;
    }
    tbody.innerHTML = devices.map(d => {
        const on = isOnline(d.last_seen_at);
        const rc = riskClass(d.risk_score);
        const location = d.location_desc || (d.latitude ? d.latitude.toFixed(4) + ', ' + d.longitude.toFixed(4) : '—');
        return `
        <tr>
            <td><span class="status-dot ${on ? 'online' : 'offline'}"></span>${on ? 'Online' : 'Offline'}</td>
            <td style="font-family:monospace;font-size:.82rem">${esc(d.device_id)}</td>
            <td>${esc(d.home_name || '—')}</td>
            <td>${esc(location)}</td>
            <td><span class="risk-badge risk-${rc}">${riskLabel(d.risk_score)}</span></td>
            <td>${timeAgo(d.last_seen_at)}</td>
            <td>
                <button class="btn-icon-only" onclick="openDeviceDetail(${d.id})" title="Edit Device">
                    <span class="material-icons-round" style="font-size:18px">edit</span>
                </button>
                <button class="btn-icon-only danger" onclick="deleteDevice('${d.device_id}')" title="Delete Device">
                    <span class="material-icons-round" style="font-size:18px">delete</span>
                </button>
            </td>
        </tr>`;
    }).join('');
}

function renderDevicesPagination(filteredTotal, totalDevices) {
    const pageInfo = document.getElementById('devicesPageInfo');
    const prev = document.getElementById('devicesPrev');
    const next = document.getElementById('devicesNext');
    const summary = document.getElementById('devicesSummary');

    pageInfo.textContent = `Page ${devicesState.page} of ${devicesState.total_pages}`;
    prev.disabled = devicesState.page <= 1;
    next.disabled = devicesState.page >= devicesState.total_pages;
    summary.textContent = `Showing ${filteredTotal} of ${totalDevices} devices`;
}

function updateSortIndicators() {
    document.querySelectorAll('#devicesTable thead th.sortable').forEach(th => {
        th.classList.remove('sort-asc', 'sort-desc');
        if (th.dataset.sort === devicesState.sort_by) {
            th.classList.add(devicesState.sort_dir === 'asc' ? 'sort-asc' : 'sort-desc');
        }
    });
}

function syncDevicesControls() {
    const search = document.getElementById('deviceSearch');
    const status = document.getElementById('deviceStatusFilter');
    const risk = document.getElementById('deviceRiskFilter');
    const sortBy = document.getElementById('deviceSortBy');
    const sortDir = document.getElementById('deviceSortDir');
    const pageSize = document.getElementById('devicePageSize');

    if (search) search.value = devicesState.q;
    if (status) status.value = devicesState.status;
    if (risk) risk.value = devicesState.risk;
    if (sortBy && [...sortBy.options].some(o => o.value === devicesState.sort_by)) sortBy.value = devicesState.sort_by;
    if (sortDir) sortDir.value = devicesState.sort_dir;
    if (pageSize) pageSize.value = String(devicesState.page_size);
}

function persistDevicesState() {
    localStorage.setItem(DEVICES_STATE_KEY, JSON.stringify({
        q: devicesState.q,
        status: devicesState.status,
        risk: devicesState.risk,
        sort_by: devicesState.sort_by,
        sort_dir: devicesState.sort_dir,
        page_size: devicesState.page_size,
    }));
}

function loadDevicesState() {
    try {
        const raw = localStorage.getItem(DEVICES_STATE_KEY);
        if (!raw) return;
        const parsed = JSON.parse(raw);
        devicesState = {
            ...devicesState,
            q: parsed.q ?? devicesState.q,
            status: parsed.status ?? devicesState.status,
            risk: parsed.risk ?? devicesState.risk,
            sort_by: parsed.sort_by ?? devicesState.sort_by,
            sort_dir: parsed.sort_dir ?? devicesState.sort_dir,
            page_size: Number(parsed.page_size) || devicesState.page_size,
            page: 1,
        };
    } catch {
        // ignore malformed cache
    }
}

// Search filter
document.getElementById('deviceSearch').addEventListener('input', e => {
    clearTimeout(deviceSearchTimer);
    deviceSearchTimer = setTimeout(() => {
        devicesState.q = e.target.value.trim();
        devicesState.page = 1;
        applyDevicesView();
    }, 150);
});

document.getElementById('deviceStatusFilter').addEventListener('change', e => {
    devicesState.status = e.target.value;
    devicesState.page = 1;
    applyDevicesView();
});

document.getElementById('deviceRiskFilter').addEventListener('change', e => {
    devicesState.risk = e.target.value;
    devicesState.page = 1;
    applyDevicesView();
});

document.getElementById('deviceSortBy').addEventListener('change', e => {
    devicesState.sort_by = e.target.value;
    devicesState.page = 1;
    applyDevicesView();
});

document.getElementById('deviceSortDir').addEventListener('change', e => {
    devicesState.sort_dir = e.target.value;
    devicesState.page = 1;
    applyDevicesView();
});

document.querySelectorAll('#devicesTable thead th.sortable').forEach(th => {
    th.addEventListener('click', () => {
        const nextSortBy = th.dataset.sort;
        if (!nextSortBy) return;
        if (devicesState.sort_by === nextSortBy) {
            devicesState.sort_dir = devicesState.sort_dir === 'asc' ? 'desc' : 'asc';
        } else {
            devicesState.sort_by = nextSortBy;
            devicesState.sort_dir = 'asc';
        }
        devicesState.page = 1;

        const sortBySel = document.getElementById('deviceSortBy');
        const sortDirSel = document.getElementById('deviceSortDir');
        sortBySel.value = devicesState.sort_by;
        sortDirSel.value = devicesState.sort_dir;
        applyDevicesView();
    });
});

document.getElementById('devicePageSize').addEventListener('change', e => {
    devicesState.page_size = parseInt(e.target.value, 10) || 25;
    devicesState.page = 1;
    applyDevicesView();
});

document.getElementById('devicesResetFilters').addEventListener('click', () => {
    devicesState = {
        ...devicesState,
        q: '',
        status: 'all',
        risk: 'all',
        sort_by: 'registered_at',
        sort_dir: 'desc',
        page: 1,
        page_size: 25,
    };
    syncDevicesControls();
    applyDevicesView();
});

document.getElementById('devicesExportCsv').addEventListener('click', () => {
    if (filteredDevices.length === 0) {
        window.alert('No rows to export for current filters.');
        return;
    }

    const rows = [['Status', 'Device ID', 'Home Name', 'Location', 'Risk Level', 'Risk Score', 'Last Seen', 'Active']];
    filteredDevices.forEach(d => {
        const on = isOnline(d.last_seen_at);
        const location = d.location_desc || (d.latitude != null && d.longitude != null ? `${d.latitude.toFixed(4)}, ${d.longitude.toFixed(4)}` : '');
        rows.push([
            on ? 'Online' : 'Offline',
            d.device_id || '',
            d.home_name || '',
            location,
            d.risk_level || '',
            d.risk_score != null ? String(d.risk_score) : '',
            d.last_seen_at || '',
            d.is_active !== false ? 'Yes' : 'No',
        ]);
    });

    const csv = rows.map(r => r.map(v => `"${String(v).replace(/"/g, '""')}"`).join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `devices-${new Date().toISOString().slice(0, 10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
});

document.getElementById('devicesPrev').addEventListener('click', () => {
    if (devicesState.page <= 1) return;
    devicesState.page -= 1;
    applyDevicesView();
});

document.getElementById('devicesNext').addEventListener('click', () => {
    if (devicesState.page >= devicesState.total_pages) return;
    devicesState.page += 1;
    applyDevicesView();
});

// Device Detail Modal
async function openDeviceDetail(homeId) {
    const d = allDevices.find(x => x.id === homeId);
    if (!d) return;
    const on = isOnline(d.last_seen_at);
    const rc = riskClass(d.risk_score);
    const modal = document.getElementById('deviceModal');
    document.getElementById('modalTitle').textContent = d.name || d.device_id;
    document.getElementById('modalBody').innerHTML = `
        <form id="ownerEditDeviceForm" class="detail-grid">
            <div class="detail-item"><label>Device ID</label><input class="select-input" id="editDeviceId" value="${esc(d.device_id)}" maxlength="32" pattern="[a-fA-F0-9]+" required></div>
            <div class="detail-item"><label>Home Name</label><input class="select-input" id="editHomeName" value="${esc(d.home_name || '')}" maxlength="128" required></div>
            <div class="detail-item"><label>Location Description</label><input class="select-input" id="editLocationDesc" value="${esc(d.location_desc || '')}" maxlength="256"></div>
            <div class="detail-item"><label>Status</label><div class="val"><span class="status-dot ${on?'online':'offline'}"></span>${on?'Online':'Offline'}</div></div>
            <div class="detail-item"><label>Latitude</label><input class="select-input" id="editLatitude" type="number" step="any" value="${d.latitude ?? ''}"></div>
            <div class="detail-item"><label>Longitude</label><input class="select-input" id="editLongitude" type="number" step="any" value="${d.longitude ?? ''}"></div>
            <div class="detail-item"><label>Risk Score</label><div class="val"><span class="risk-badge risk-${rc}">${d.risk_score != null ? d.risk_score : 'N/A'}</span></div></div>
            <div class="detail-item"><label>Last Seen</label><div class="val">${d.last_seen_at ? new Date(d.last_seen_at).toLocaleString() : 'Never'}</div></div>
            <div class="detail-item"><label>Active</label><div class="val">${d.is_active !== false ? 'Yes' : 'Disabled'}</div></div>
            <div class="detail-item" style="grid-column:1/-1;display:flex;justify-content:flex-end;gap:8px;">
                <button type="button" class="btn btn-outline" id="ownerEditCancel">Cancel</button>
                <button type="submit" class="btn btn-primary" id="ownerEditSave">Save Changes</button>
            </div>
            <div class="detail-item" style="grid-column:1/-1;">
                <div id="ownerEditError" style="color:#dc2626;font-size:.85rem;display:none"></div>
                <div id="ownerEditSuccess" style="color:#16a34a;font-size:.85rem;display:none"></div>
            </div>
        </form>
    `;

    const form = document.getElementById('ownerEditDeviceForm');
    const cancelBtn = document.getElementById('ownerEditCancel');
    cancelBtn.addEventListener('click', () => modal.classList.add('hidden'));

    form.addEventListener('submit', async (e) => {
        e.preventDefault();
        const err = document.getElementById('ownerEditError');
        const ok = document.getElementById('ownerEditSuccess');
        err.style.display = 'none';
        ok.style.display = 'none';

        const payload = {
            device_id: document.getElementById('editDeviceId').value.trim().toLowerCase(),
            home_name: document.getElementById('editHomeName').value.trim(),
            location_desc: document.getElementById('editLocationDesc').value.trim() || null,
            latitude: document.getElementById('editLatitude').value ? parseFloat(document.getElementById('editLatitude').value) : null,
            longitude: document.getElementById('editLongitude').value ? parseFloat(document.getElementById('editLongitude').value) : null,
        };

        if (!payload.device_id || !payload.home_name) {
            err.textContent = 'Device ID and Home Name are required.';
            err.style.display = 'block';
            return;
        }

        try {
            await api(`/homes/${encodeURIComponent(d.device_id)}`, {
                method: 'PUT',
                body: JSON.stringify(payload),
            });
            ok.textContent = 'Saved successfully.';
            ok.style.display = 'block';
            await loadDevices(true);
            loadDashboard();
            setTimeout(() => modal.classList.add('hidden'), 500);
        } catch (ex) {
            err.textContent = ex.message || 'Save failed.';
            err.style.display = 'block';
        }
    });

    modal.classList.remove('hidden');
}

async function deleteDevice(deviceId) {
    const d = devicesCache.find(x => x.device_id === deviceId);
    const homeName = d?.home_name || '';
    const label = homeName ? `${homeName} (${deviceId})` : deviceId;
    const ok = window.confirm(`Delete device ${label}?\n\nThis will remove the home and all stored readings for this device.`);
    if (!ok) return;

    try {
        await api(`/homes/${encodeURIComponent(deviceId)}`, { method: 'DELETE' });
        await loadDevices(true);
        loadDashboard();
    } catch (ex) {
        window.alert(`Delete failed: ${ex.message || 'Unknown error'}`);
    }
}

document.getElementById('modalClose').addEventListener('click', () => document.getElementById('deviceModal').classList.add('hidden'));
document.getElementById('deviceModal').addEventListener('click', e => {
    if (e.target === e.currentTarget) e.currentTarget.classList.add('hidden');
});

// ═══════════ MAP ═══════════
async function loadMap() {
    try {
        const data = await api('/owner/map-data');
        const devices = data.devices || data || [];

        if (!map) {
            map = L.map('mapContainer').setView([54.5, -2.5], 6); // Default UK center
            L.tileLayer('https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png', {
                attribution: '© OpenStreetMap contributors',
                maxZoom: 18
            }).addTo(map);
        }

        // Clear old markers
        mapMarkers.forEach(m => map.removeLayer(m));
        mapMarkers = [];

        const bounds = [];
        devices.forEach(d => {
            if (d.latitude == null || d.longitude == null) return;
            const on = isOnline(d.last_seen_at);
            const rc = riskClass(d.risk_score);
            let color = '#94a3b8'; // offline grey
            if (on) {
                if (rc === 'low') color = '#16a34a';
                else if (rc === 'moderate') color = '#f59e0b';
                else color = '#dc2626';
            }

            const marker = L.circleMarker([d.latitude, d.longitude], {
                radius: 10,
                fillColor: color,
                color: '#fff',
                weight: 2,
                fillOpacity: 0.9
            }).addTo(map);

            marker.bindPopup(`
                <strong>${esc(d.name || d.device_id)}</strong><br>
                Status: ${on ? '🟢 Online' : '⚫ Offline'}<br>
                Risk: ${riskLabel(d.risk_score)}<br>
                Last: ${timeAgo(d.last_seen_at)}
            `);
            mapMarkers.push(marker);
            bounds.push([d.latitude, d.longitude]);
        });

        if (bounds.length > 0) {
            map.fitBounds(bounds, { padding: [40, 40], maxZoom: 14 });
        }

        // Invalidate size after tab switch
        setTimeout(() => map.invalidateSize(), 200);
    } catch (e) {
        console.error('Map load error:', e);
    }
}

// ═══════════ ANALYTICS ═══════════
async function loadAnalytics() {
    try {
        if (allDevices.length === 0) {
            const data = await api('/owner/devices');
            allDevices = data.devices || data || [];
            populateDeviceDropdowns(allDevices);
        }

        const sel = document.getElementById('analyticsDevice').value;
        const hours = parseInt(document.getElementById('analyticsHours').value, 10) || 48;
        const autoAlerts = document.getElementById('analyticsAutoAlerts').checked;
        // For each device, get latest readings → show comparison bars / lines
        const reportData = await api(`/owner/report?days=7${sel !== 'all' ? '&device_id=' + encodeURIComponent(sel) : ''}`);
        const advData = await api(`/owner/advanced-analytics?hours=${hours}${sel !== 'all' ? '&device_id=' + encodeURIComponent(sel) : ''}&auto_alerts=${autoAlerts}`);
        renderAnalyticsCharts(reportData, advData);
        if ((advData?.generated_alerts || 0) > 0) {
            loadDashboard();
        }
    } catch (e) {
        console.error('Analytics load error:', e);
    }
}

function renderAnalyticsCharts(report, adv) {
    const entries = report.devices || (report.device ? [report] : []);
    if (entries.length === 0) return;

    // Prepare labels and data
    const labels = entries.map(e => (e.home_name || e.device_id || '').substring(0, 16));
    const temps = entries.map(e => e.averages?.temperature ?? 0);
    const hums = entries.map(e => e.averages?.humidity ?? 0);
    const co2s = entries.map(e => e.averages?.co2 ?? 0);
    const risks = entries.map(e => e.latest_risk_score ?? 0);

    const barOpts = (label, data, color) => ({
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{ label, data, backgroundColor: color, borderRadius: 4, maxBarThickness: 48 }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true } } }
    });

    destroyChart('aTemp'); destroyChart('aHum'); destroyChart('aCO2'); destroyChart('aRisk'); destroyChart('aAnomaly');
    charts.aTemp = new Chart(document.getElementById('chartAnalyticsTemp'), barOpts('Temp (°C)', temps, '#2563eb'));
    charts.aHum  = new Chart(document.getElementById('chartAnalyticsHum'),  barOpts('Humidity (%)', hums, '#06b6d4'));
    charts.aCO2  = new Chart(document.getElementById('chartAnalyticsCO2'),  barOpts('CO₂ (ppm)', co2s, '#7c3aed'));
    charts.aRisk = new Chart(document.getElementById('chartAnalyticsRisk'), {
        type: 'bar',
        data: {
            labels: labels,
            datasets: [{ label: 'Risk Score', data: risks, backgroundColor: risks.map(r => {
                if (r < 30) return '#16a34a';
                if (r < 60) return '#f59e0b';
                return '#dc2626';
            }), borderRadius: 4, maxBarThickness: 48 }]
        },
        options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, max: 100 } } }
    });

    const advDevices = adv?.devices || [];
    if (advDevices.length > 0) {
        const advLabels = advDevices.map(d => (d.home_name || d.device_id || '').substring(0, 16));
        const anomalyVals = advDevices.map(d => d.anomaly_index ?? 0);
        charts.aAnomaly = new Chart(document.getElementById('chartAnalyticsAnomaly'), {
            type: 'bar',
            data: {
                labels: advLabels,
                datasets: [{
                    label: 'Anomaly Index',
                    data: anomalyVals,
                    backgroundColor: anomalyVals.map(v => v >= 70 ? '#7f1d1d' : (v >= 50 ? '#dc2626' : (v >= 30 ? '#f59e0b' : '#16a34a'))),
                    borderRadius: 4,
                    maxBarThickness: 48,
                }]
            },
            options: { responsive: true, maintainAspectRatio: false, plugins: { legend: { display: false } }, scales: { y: { beginAtZero: true, max: 100 } } }
        });

        const kpis = document.getElementById('analyticsKpis');
        const c = adv.correlations || {};
        kpis.innerHTML = `
            <div class="analytics-kpi"><span class="k">Devices Analysed</span><span class="v">${adv.device_count || 0}</span></div>
            <div class="analytics-kpi"><span class="k">Auto Alerts Generated</span><span class="v">${adv.generated_alerts || 0}</span></div>
            <div class="analytics-kpi"><span class="k">Humidity vs Risk Corr</span><span class="v">${c.humidity_vs_risk ?? 'N/A'}</span></div>
            <div class="analytics-kpi"><span class="k">CO₂ vs Risk Corr</span><span class="v">${c.co2_vs_risk ?? 'N/A'}</span></div>
        `;

        const recs = document.getElementById('analyticsRecommendations');
        const recItems = adv.recommendations || [];
        recs.innerHTML = recItems.map(r => `<div class="rec">${esc(r)}</div>`).join('') || '<div class="rec">No recommendations available.</div>';

        const anomBody = document.getElementById('analyticsAnomaliesBody');
        const anoms = adv.anomalies || [];
        if (anoms.length === 0) {
            anomBody.innerHTML = '<tr><td colspan="5" style="text-align:center;color:var(--txt-muted);padding:18px">No high anomalies detected for selected period.</td></tr>';
        } else {
            anomBody.innerHTML = anoms.map(a => `
                <tr>
                    <td>${esc(a.home_name || '—')}</td>
                    <td style="font-family:monospace;font-size:.82rem">${esc(a.device_id || '')}</td>
                    <td>${a.anomaly_index}</td>
                    <td><span class="risk-badge risk-${riskClass(a.anomaly_index >= 70 ? 90 : (a.anomaly_index >= 50 ? 70 : (a.anomaly_index >= 30 ? 45 : 15)))}">${esc(a.anomaly_level)}</span></td>
                    <td>${esc(a.risk_level || 'N/A')}</td>
                </tr>`).join('');
        }

        document.getElementById('analyticsGeneratedAt').textContent = adv.generated_at ? new Date(adv.generated_at).toLocaleString() : '--';
    }
}

document.getElementById('analyticsDevice').addEventListener('change', loadAnalytics);
document.getElementById('analyticsHours').addEventListener('change', loadAnalytics);
document.getElementById('analyticsAutoAlerts').addEventListener('change', loadAnalytics);
document.getElementById('btnRunAdvancedAnalytics').addEventListener('click', loadAnalytics);

// ═══════════ ALERTS ═══════════
async function loadAlerts() {
    try {
        const unreadOnly = document.getElementById('alertsUnreadOnly').checked;
        const data = await api(`/owner/alerts?limit=100${unreadOnly ? '&unread_only=true' : ''}`);
        const alerts = data.alerts || data || [];
        const list = document.getElementById('alertsFullList');

        if (alerts.length === 0) {
            list.innerHTML = '<div style="padding:32px;text-align:center;color:var(--txt-muted)">No alerts found.</div>';
            return;
        }

        list.innerHTML = alerts.map(a => `
            <div class="alert-row">
                <div class="alert-severity ${a.severity || 'info'}"></div>
                <div class="alert-body">
                    <div class="alert-msg">${esc(a.message)}</div>
                    <div class="alert-meta">${esc(a.home_name || a.device_id || '')} · ${a.created_at ? new Date(a.created_at).toLocaleString() : ''}</div>
                </div>
            </div>`).join('');
    } catch (e) {
        console.error('Alerts load error:', e);
    }
}

document.getElementById('alertsUnreadOnly').addEventListener('change', loadAlerts);

document.getElementById('btnSendManualNotify').addEventListener('click', async () => {
    const target = document.getElementById('notifyTarget').value;
    const severity = document.getElementById('notifySeverity').value;
    const title = document.getElementById('notifyTitle').value.trim();
    const message = document.getElementById('notifyMessage').value.trim();
    const status = document.getElementById('manualNotifyStatus');

    if (!title || !message) {
        status.textContent = 'Title and message are required.';
        status.style.color = '#dc2626';
        return;
    }

    const payload = {
        device_id: target === 'all' ? null : target,
        send_to_all: target === 'all',
        only_active: true,
        notification_type: 'INFO',
        severity,
        title,
        message,
    };

    try {
        const res = await api('/owner/notifications/manual', {
            method: 'POST',
            body: JSON.stringify(payload),
        });
        status.textContent = `Notification sent to ${res.sent} device(s).`;
        status.style.color = '#16a34a';
        document.getElementById('notifyMessage').value = '';
        loadAlerts();
        loadDashboard();
    } catch (e) {
        status.textContent = `Send failed: ${e.message || 'Unknown error'}`;
        status.style.color = '#dc2626';
    }
});

// ═══════════ REPORTS ═══════════
let lastReport = null;

async function loadReports() {
    if (allDevices.length === 0) {
        try {
            const data = await api('/owner/devices');
            allDevices = data.devices || data || [];
            populateDeviceDropdowns(allDevices);
        } catch (e) { /* ignore */ }
    }
}

document.getElementById('btnGenerateReport').addEventListener('click', async () => {
    const deviceId = document.getElementById('reportDevice').value;
    const days = parseInt(document.getElementById('reportDays').value) || 7;
    const btn = document.getElementById('btnGenerateReport');
    btn.disabled = true;
    btn.innerHTML = '<span class="material-icons-round" style="font-size:16px">hourglass_top</span> Generating…';

    try {
        const url = `/owner/report?days=${days}${deviceId ? '&device_id=' + encodeURIComponent(deviceId) : ''}`;
        lastReport = await api(url);
        renderReport(lastReport);
        document.getElementById('reportResults').classList.remove('hidden');
    } catch (e) {
        console.error('Report generation error:', e);
    } finally {
        btn.disabled = false;
        btn.innerHTML = '<span class="material-icons-round">download</span> Generate Report';
    }
});

function renderReport(report) {
    const content = document.getElementById('reportContent');
    const entries = report.devices || (report.device ? [report] : []);

    if (entries.length === 0) {
        content.innerHTML = '<p style="color:var(--txt-muted)">No data available for this period.</p>';
        return;
    }

    content.innerHTML = entries.map(d => `
        <div class="report-section">
            <h4>${esc(d.home_name || d.device_id)}</h4>
            <div class="report-stat"><span>Period</span><span>${d.period_days || '—'} days</span></div>
            <div class="report-stat"><span>Total Readings</span><span>${d.total_readings ?? '—'}</span></div>
            <div class="report-stat"><span>Avg Temperature</span><span>${fmt(d.averages?.temperature)} °C</span></div>
            <div class="report-stat"><span>Avg Humidity</span><span>${fmt(d.averages?.humidity)} %</span></div>
            <div class="report-stat"><span>Avg CO₂</span><span>${fmt(d.averages?.co2)} ppm</span></div>
            <div class="report-stat"><span>Avg PM2.5</span><span>${fmt(d.averages?.pm25)} µg/m³</span></div>
            <div class="report-stat"><span>Latest Risk Score</span><span>${d.latest_risk_score ?? 'N/A'}</span></div>
        </div>`).join('');
}

function fmt(v) { return v != null ? Number(v).toFixed(1) : '—'; }

// Export CSV
document.getElementById('btnExportCSV').addEventListener('click', () => {
    if (!lastReport) return;
    const entries = lastReport.devices || (lastReport.device ? [lastReport] : []);
    if (entries.length === 0) return;

    const rows = [['Device', 'Home', 'Period Days', 'Readings', 'Avg Temp', 'Avg RH', 'Avg CO2', 'Avg PM2.5', 'Risk Score']];
    entries.forEach(d => {
        rows.push([
            d.device_id, d.home_name || '', d.period_days || '', d.total_readings || '',
            fmt(d.averages?.temperature), fmt(d.averages?.humidity),
            fmt(d.averages?.co2), fmt(d.averages?.pm25),
            d.latest_risk_score ?? ''
        ]);
    });

    const csv = rows.map(r => r.join(',')).join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const a = document.createElement('a');
    a.href = URL.createObjectURL(blob);
    a.download = `iaa-report-${new Date().toISOString().slice(0,10)}.csv`;
    a.click();
    URL.revokeObjectURL(a.href);
});

// ═══════════ RANKINGS ═══════════
async function loadRankingsPage(period) {
    try {
        const data = await api(`/rankings/${period}`);
        const tbody = document.getElementById('rankingsTableBody');
        if (data.length === 0) {
            tbody.innerHTML = '<tr><td colspan="7" style="text-align:center;color:var(--txt-muted);padding:32px">No rankings available yet. Rankings are computed daily.</td></tr>';
            return;
        }
        tbody.innerHTML = data.map(r => {
            const cls = r.rank_position <= 3 ? `rank-${r.rank_position}` : '';
            return `<tr>
                <td><span class="rank-num ${cls}">${r.rank_position}</span></td>
                <td>${esc(r.home_name)}</td>
                <td><strong>${r.overall_score.toFixed(0)}</strong> / 100</td>
                <td>${r.air_quality_score?.toFixed(0) ?? '—'}</td>
                <td>${r.humidity_score?.toFixed(0) ?? '—'}</td>
                <td>${r.ventilation_score?.toFixed(0) ?? '—'}</td>
                <td>${r.temperature_score?.toFixed(0) ?? '—'}</td>
            </tr>`;
        }).join('');
    } catch (e) {
        console.error('Rankings load error:', e);
    }
}

document.querySelectorAll('[data-rperiod]').forEach(btn => {
    btn.addEventListener('click', () => {
        document.querySelectorAll('[data-rperiod]').forEach(b => b.classList.remove('active'));
        btn.classList.add('active');
        loadRankingsPage(btn.dataset.rperiod);
    });
});

// ─── Shared Helpers ───
function populateDeviceDropdowns(devices) {
    ['analyticsDevice', 'reportDevice', 'notifyTarget'].forEach(id => {
        const sel = document.getElementById(id);
        if (!sel) return;
        const current = sel.value;
        // Keep first option (All)
        while (sel.options.length > 1) sel.remove(1);
        devices.forEach(d => {
            const opt = document.createElement('option');
            opt.value = d.device_id;
            opt.textContent = ((d.home_name || d.name || d.device_id) + ' (' + d.device_id + ')').substring(0, 48);
            sel.appendChild(opt);
        });
        sel.value = current;
    });
}

function esc(s) {
    if (!s) return '';
    const d = document.createElement('div');
    d.textContent = s;
    return d.innerHTML;
}

// ─── Auto-refresh ───
setInterval(() => {
    const active = document.querySelector('.nav-item.active');
    if (active) {
        const page = active.dataset.page;
        if (page === 'dashboard') loadDashboard();
    }
}, 60000);

// ─── Initial load ───
loadDashboard();
