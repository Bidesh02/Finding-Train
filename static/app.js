let allTrains = [];
let map = null;
let currentTrainId = null;
let loadedTrainId = null;
let trainMarker = null;
let livePollingInterval = null;
let latestTrainLat = null;
let latestTrainLon = null;
let isAutoFollow = false;

document.addEventListener('DOMContentLoaded', async () => {
    startClock();
    await fetchStats();
    await fetchTrains();
    
    // Tab UI logic
    const tabFind = document.getElementById('tab-find');
    const tabTrack = document.getElementById('tab-track');
    const modeFind = document.getElementById('mode-find');
    const modeTrack = document.getElementById('mode-track');
    
    tabFind.addEventListener('click', () => {
        tabFind.classList.add('active');
        tabTrack.classList.remove('active');
        modeFind.classList.add('active-mode');
        modeTrack.classList.remove('active-mode');
        document.getElementById('autocomplete-suggestions').style.display = 'none';
    });
    
    tabTrack.addEventListener('click', () => {
        tabTrack.classList.add('active');
        tabFind.classList.remove('active');
        modeTrack.classList.add('active-mode');
        modeFind.classList.remove('active-mode');
        document.getElementById('autocomplete-suggestions').style.display = 'none';
    });
    
    // Swap button
    const btnSwap = document.getElementById('btn-swap');
    const inputFrom = document.getElementById('input-from');
    const inputTo = document.getElementById('input-to');
    btnSwap.addEventListener('click', () => {
        const temp = inputFrom.value;
        inputFrom.value = inputTo.value;
        inputTo.value = temp;
        // Re-trigger search if both stations filled
        const f = inputFrom.value.trim();
        const t = inputTo.value.trim();
        if (f && t) handleFindTrains(f, t);
    });
    
    // Setup unified station autocomplete for "Find Trains" mode
    setupFindTrainStationSuggestions();

    // Search handlers
    document.getElementById('btn-search-find').addEventListener('click', () => {
        const f = inputFrom.value.trim();
        const t = inputTo.value.trim();
        if (f && t) {
            handleFindTrains(f, t);
        } else {
            alert('Please select both departure and destination stations.');
        }
    });
    
    document.getElementById('btn-search-track').addEventListener('click', () => {
        const val = document.getElementById('input-track').value.trim();
        if (val) handleSearch(val, true);
    });
    
    document.getElementById('input-track').addEventListener('input', (e) => {
        handleSearch(e.target.value, false);
    });
    // Load default train (Howrah Rajdhani 12301) or train specified in URL
    const urlParams = new URLSearchParams(window.location.search);
    const trainId = urlParams.get('train') || '12301';
    loadTrain(trainId);
});

function extractStationQuery(val) {
    if (!val) return '';
    const m = val.match(/\(([A-Za-z0-9]+)\)$/);
    if (m) return m[1].trim();
    return val.trim();
}

function setupFindTrainStationSuggestions() {
    const inputFrom = document.getElementById('input-from');
    const inputTo = document.getElementById('input-to');
    const sugCont = document.getElementById('autocomplete-suggestions');
    if (!inputFrom || !inputTo || !sugCont) return;

    let debounceTimer = null;
    let currentField = null; // 'from' or 'to'
    let currentStations = [];
    let selectedIndex = -1;

    const renderStations = (stations, fieldName, query) => {
        currentStations = stations || [];
        currentField = fieldName;
        selectedIndex = -1;

        if (!stations || stations.length === 0) {
            sugCont.innerHTML = `
                <div class="sug-item" style="cursor:default; text-align:center; padding: 18px;">
                    <div class="sug-name" style="color:#fca5a5;">❌ No stations found for "${query}"</div>
                    <div class="sug-meta">Try searching by station code (e.g. NDLS, HWH, BBS) or city name.</div>
                </div>
            `;
            sugCont.style.display = 'block';
            return;
        }

        const isFrom = fieldName === 'from';
        const label = isFrom ? '🚉 Select Departure Station (From)' : '🏁 Select Destination Station (To)';
        const accentColor = isFrom ? '#60a5fa' : '#34d399';

        sugCont.innerHTML = `
            <div style="padding:10px 16px; background:rgba(59,130,246,0.12); font-size:0.8rem; font-weight:700; color:${accentColor}; border-bottom:1px solid rgba(255,255,255,0.06); display:flex; justify-content:space-between; align-items:center;">
                <span>${label}</span>
                <span style="font-size:0.72rem; color:#94a3b8;">${stations.length} suggestions · Click or press Enter</span>
            </div>
            ` + stations.map((s, idx) => `
            <div class="sug-item stn-sug-row" data-idx="${idx}">
                <div class="sug-name" style="display:flex; justify-content:space-between; align-items:center;">
                    <span>${s.name} <span style="color:#93c5fd; font-weight:600;">(${s.code})</span></span>
                    <span class="stn-badge">${s.code}</span>
                </div>
                <div class="sug-meta">${s.state ? s.state + (s.zone ? ' · ' + s.zone : '') : (s.zone || 'Indian Railways')} · ${s.trains_count || 0} active trains</div>
            </div>
        `).join('');

        sugCont.querySelectorAll('.stn-sug-row').forEach(el => {
            el.addEventListener('mousedown', (e) => {
                e.preventDefault();
                const idx = parseInt(el.getAttribute('data-idx'));
                selectStation(currentStations[idx], fieldName);
            });
        });

        sugCont.style.display = 'block';
    };

    const selectStation = (station, fieldName) => {
        if (!station) return;
        if (fieldName === 'from') {
            inputFrom.value = `${station.name} (${station.code})`;
            inputFrom.setAttribute('data-code', station.code);
            const toVal = inputTo.value.trim();
            if (!toVal) {
                inputTo.focus();
                sugCont.innerHTML = `
                    <div style="padding:14px 18px; background:rgba(34,197,94,0.1); border-bottom:1px solid rgba(255,255,255,0.06); color:#86efac; font-size:0.88rem; font-weight:700;">
                        ✅ Departure selected: <b>${station.name} (${station.code})</b> &nbsp;➔&nbsp; Now type destination station (To):
                    </div>
                `;
                sugCont.style.display = 'block';
            } else {
                handleFindTrains(inputFrom.value, inputTo.value);
            }
        } else {
            inputTo.value = `${station.name} (${station.code})`;
            inputTo.setAttribute('data-code', station.code);
            const fromVal = inputFrom.value.trim();
            if (!fromVal) {
                inputFrom.focus();
                sugCont.innerHTML = `
                    <div style="padding:14px 18px; background:rgba(59,130,246,0.1); border-bottom:1px solid rgba(255,255,255,0.06); color:#93c5fd; font-size:0.88rem; font-weight:700;">
                        ✅ Destination selected: <b>${station.name} (${station.code})</b> &nbsp;➔&nbsp; Now type departure station (From):
                    </div>
                `;
                sugCont.style.display = 'block';
            } else {
                handleFindTrains(inputFrom.value, inputTo.value);
            }
        }
    };

    const setupInput = (input, fieldName) => {
        input.addEventListener('input', (e) => {
            const raw = e.target.value.trim();
            clearTimeout(debounceTimer);
            const val = extractStationQuery(raw);
            if (val.length < 1) {
                sugCont.style.display = 'none';
                return;
            }

            debounceTimer = setTimeout(async () => {
                try {
                    const res = await fetch(`/api/stations/search?q=${encodeURIComponent(val)}&limit=8`);
                    const stations = await res.json();
                    renderStations(stations, fieldName, val);
                } catch (err) {
                    console.error('Error searching stations:', err);
                }
            }, 100);
        });

        input.addEventListener('focus', () => {
            const raw = input.value.trim();
            const val = extractStationQuery(raw);
            if (val.length >= 1) {
                fetch(`/api/stations/search?q=${encodeURIComponent(val)}&limit=8`)
                    .then(r => r.json())
                    .then(stations => renderStations(stations, fieldName, val))
                    .catch(console.error);
            }
        });

        input.addEventListener('keydown', (e) => {
            const rows = sugCont.querySelectorAll('.stn-sug-row');
            if (sugCont.style.display === 'block' && rows.length > 0 && currentField === fieldName) {
                if (e.key === 'ArrowDown') {
                    e.preventDefault();
                    selectedIndex = (selectedIndex + 1) % rows.length;
                    highlightRow(rows);
                } else if (e.key === 'ArrowUp') {
                    e.preventDefault();
                    selectedIndex = (selectedIndex - 1 + rows.length) % rows.length;
                    highlightRow(rows);
                } else if (e.key === 'Enter') {
                    e.preventDefault();
                    if (selectedIndex >= 0 && selectedIndex < currentStations.length) {
                        selectStation(currentStations[selectedIndex], fieldName);
                    } else if (fieldName === 'from') {
                        inputTo.focus();
                    } else if (fieldName === 'to') {
                        const f = inputFrom.value.trim();
                        const t = inputTo.value.trim();
                        if (f && t) handleFindTrains(f, t);
                    }
                } else if (e.key === 'Escape') {
                    sugCont.style.display = 'none';
                }
            }
        });
    };

    setupInput(inputFrom, 'from');
    setupInput(inputTo, 'to');

    const highlightRow = (rows) => {
        rows.forEach((row, idx) => {
            if (idx === selectedIndex) {
                row.style.background = 'rgba(59,130,246,0.2)';
                row.scrollIntoView({ block: 'nearest' });
            } else {
                row.style.background = '';
            }
        });
    };

    // Close when clicking outside the top search panel
    document.addEventListener('click', (e) => {
        const panel = document.querySelector('.top-search-panel');
        if (panel && !panel.contains(e.target)) {
            sugCont.style.display = 'none';
        }
    });
}

async function handleFindTrains(fromVal, toVal) {
    const sugCont = document.getElementById('autocomplete-suggestions');
    const fromCode = extractStationQuery(fromVal);
    const toCode = extractStationQuery(toVal);

    sugCont.innerHTML = `
        <div class="sug-item" style="cursor:default; text-align:center; padding:16px;">
            <div class="sug-name" style="color:#60a5fa;">🔍 Searching trains with scheduled halts at both ${fromVal} and ${toVal}...</div>
        </div>
    `;
    sugCont.style.display = 'block';

    try {
        const res = await fetch(`/api/between?from=${encodeURIComponent(fromCode)}&to=${encodeURIComponent(toCode)}`);
        const trains = await res.json();

        if (trains && trains.length > 0) {
            sugCont.innerHTML = `
                <div style="padding:10px 14px; background:rgba(59,130,246,0.15); font-weight:700; color:#93c5fd; font-size:0.85rem; border-bottom:1px solid rgba(255,255,255,0.08); display:flex; justify-content:space-between; align-items:center;">
                    <span>🚆 ${trains.length} Direct Train${trains.length > 1 ? 's' : ''} Stopping at Both Stations</span>
                    <span style="font-size:0.75rem; color:#cbd5e1;">${fromVal} ➔ ${toVal}</span>
                </div>
                ` + trains.map(t => `
                <div class="sug-item" onclick="loadTrain('${t.train_id}')">
                    <div class="sug-name" style="display:flex; justify-content:space-between; align-items:center;">
                        <span>${t.train_name} <span style="color:${t.color}; font-weight:600;">· ${t.type}</span></span>
                        <span style="font-size:0.8rem; font-weight:700; color:#38bdf8;">#${t.train_id}</span>
                    </div>
                    <div class="sug-meta" style="margin-top:4px;">
                        <span>🚉 <b>${t.source_code}</b> Dep: <b style="color:#facc15;">${t.departure}</b> (${t.source_stay || 'Halt'})</span>
                        <span style="margin:0 6px; color:#64748b;">➔</span>
                        <span>🏁 <b>${t.destination_code}</b> Arr: <b style="color:#34d399;">${t.arrival}</b> (${t.destination_stay || 'Halt'})</span>
                    </div>
                    <div class="sug-meta" style="margin-top:3px; font-size:0.75rem; color:#94a3b8;">
                        <span>📏 ${t.distance_km} km</span> · 
                        <span>🛑 ${t.stops_between} intermediate halt${t.stops_between === 1 ? '' : 's'}</span> · 
                        <span>Route: ${t.from_station_name} ➔ ${t.to_station_name}</span>
                    </div>
                </div>
            `).join('');
            sugCont.style.display = 'block';
        } else {
            sugCont.innerHTML = `
                <div class="sug-item" style="cursor:default; text-align:center; padding: 22px 16px;">
                    <div style="font-size:1.8rem; margin-bottom:8px;">🚫</div>
                    <div class="sug-name" style="color:#f87171; font-weight:700; font-size:1rem;">No Trains Halt at Both Stations</div>
                    <div class="sug-meta" style="color:#94a3b8; margin-top:6px; max-width:480px; margin-left:auto; margin-right:auto; line-height:1.4;">
                        No direct train has a scheduled commercial stay/halt at both <b>${fromVal}</b> and <b>${toVal}</b>.
                        <br><span style="font-size:0.76rem; color:#64748b; margin-top:4px; display:inline-block;">Trains that merely pass through without stopping are excluded.</span>
                    </div>
                </div>
            `;
            sugCont.style.display = 'block';
        }
    } catch (e) {
        console.error('Error finding trains:', e);
        sugCont.innerHTML = `
            <div class="sug-item" style="cursor:default; text-align:center; padding: 18px 16px;">
                <div class="sug-name" style="color:#f87171; font-weight:700;">Search Error</div>
                <div class="sug-meta">Unable to fetch trains between these stations. Please try again.</div>
            </div>
        `;
        sugCont.style.display = 'block';
    }
}

function startClock() {
    const pad = n => n < 10 ? '0'+n : String(n);
    const tick = () => {
        const n = new Date();
        let h = n.getHours(), m = n.getMinutes(), s = n.getSeconds();
        const ap = h >= 12 ? 'PM' : 'AM'; 
        h = h % 12 || 12;
        const clockEl = document.getElementById('clock');
        if (clockEl) clockEl.textContent = `${pad(h)}:${pad(m)}:${pad(s)} ${ap}`;
        
        const days = ['Sun','Mon','Tue','Wed','Thu','Fri','Sat'];
        const mo = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
        const dateEl = document.getElementById('date-str');
        if (dateEl) dateEl.textContent = `${days[n.getDay()]}, ${n.getDate()} ${mo[n.getMonth()]} ${n.getFullYear()}`;
        setTimeout(tick, 1000);
    };
    tick();
}

async function fetchStats() {
    try {
        const res = await fetch('/api/stats');
        const stats = await res.json();
        const tc = document.getElementById('trains-count');
        if (tc) tc.textContent = (stats.trains_count || 5208).toLocaleString();
        const sc = document.getElementById('stations-count');
        if (sc) sc.textContent = (stats.stations_count || 8989).toLocaleString();
        
        const pill = document.getElementById('model-status-pill');
        if (pill) {
            pill.innerHTML = '<span class="pill-dot"></span> ETA model active';
        }
    } catch(e) { console.error('Error fetching stats:', e); }
}

async function fetchTrains() {
    try {
        const res = await fetch('/api/trains');
        allTrains = await res.json();
    } catch(e) { console.error('Error fetching trains:', e); }
}

function handleSearch(query, autoLoadFirstMatch = false) {
    const sugCont = document.getElementById('autocomplete-suggestions');
    if (!query) {
        sugCont.style.display = 'none';
        return;
    }
    
    let q = query.toLowerCase().trim();
    let suggestions = [];
    
    // Check if it's a Source to Destination query (e.g. "bbs to jls" or "bbs - ndls")
    const match = q.match(/^(.*?)\s+(?:to|-)\s+(.*)$/);
    if (match) {
        handleFindTrains(match[1].trim(), match[2].trim());
        return;
    }

    // Standard search
    suggestions = allTrains.filter(t => 
        t.id.includes(q) || t.name.toLowerCase().includes(q) || t.type.toLowerCase().includes(q) || t.route_start.toLowerCase().includes(q)
    ).slice(0, 8);
    
    if (autoLoadFirstMatch) {
        if (suggestions.length > 0) {
            loadTrain(suggestions[0].id);
        } else {
            alert("❌ No train found for your search criteria.");
        }
        return;
    }
    
    if (suggestions.length > 0) {
        sugCont.innerHTML = suggestions.map(t => `
            <div class="sug-item" onclick="loadTrain('${t.id}')">
                <div class="sug-name">${t.name} <span style="color:${t.color}">· ${t.type}</span></div>
                <div class="sug-meta">#${t.id} · ${t.route_start} → ${t.route_end}</div>
            </div>
        `).join('');
        sugCont.style.display = 'block';
    } else {
        sugCont.innerHTML = `
            <div class="sug-item" style="cursor:default; text-align:center; padding: 16px;">
                <div class="sug-name" style="color:#fca5a5;">❌ No Trains Found</div>
                <div class="sug-meta">Try checking the spelling of the stations.</div>
            </div>
        `;
        sugCont.style.display = 'block';
    }
}

async function loadTrain(trainId) {
    currentTrainId = trainId;
    const sugCont = document.getElementById('autocomplete-suggestions');
    if (sugCont) sugCont.style.display = 'none';
    
    const trackInput = document.getElementById('input-track');
    if (trackInput) trackInput.value = '';
    
    const mc = document.getElementById('main-content');
    if (mc) mc.style.display = 'block';

    if (livePollingInterval) {
        clearInterval(livePollingInterval);
        livePollingInterval = null;
    }
    
    try {
        const res = await fetch(`/api/train/${trainId}`);
        const data = await res.json();
        if(data.error) { alert(data.error); return; }
        
        updateDashboard(data);
        initOrUpdateMap(data);

        // Auto-refresh live telemetry every 3 seconds
        livePollingInterval = setInterval(() => {
            fetchLiveTelemetry(trainId);
        }, 3000);
    } catch(e) { console.error('Error loading train details:', e); }
}

async function fetchLiveTelemetry(trainId) {
    if (trainId !== currentTrainId) return;
    try {
        const res = await fetch(`/api/train/${trainId}`);
        const data = await res.json();
        if (data.error) return;
        updateDashboard(data);
        updateTrainLocation(data);
    } catch(e) {
        console.warn('Telemetry update skipped:', e);
    }
}

function updateDashboard(data) {
    const { train, live, stations } = data;
    
    // 1. Train Banner Tags & Title
    const badgeTrainId = document.getElementById('badge-train-id');
    if (badgeTrainId) badgeTrainId.textContent = train.id;
    
    const badgeTrainType = document.getElementById('badge-train-type');
    if (badgeTrainType) badgeTrainType.textContent = (train.type || 'EXPRESS').toUpperCase();

    const bannerTrainName = document.getElementById('banner-train-name');
    if (bannerTrainName) bannerTrainName.textContent = train.name;

    const startStn = (stations && stations.length > 0) ? stations[0] : { name: train.from_station_name || 'Origin', code: train.from_station_code || 'START' };
    const endStn = (stations && stations.length > 0) ? stations[stations.length - 1] : { name: train.to_station_name || 'Destination', code: train.to_station_code || 'END' };
    const totalDist = live.total_dist || (stations && stations.length > 0 ? stations[stations.length - 1].dist : 1447);

    const bannerMeta = document.getElementById('banner-train-meta');
    if (bannerMeta) {
        bannerMeta.textContent = `${startStn.name} (${startStn.code}) to ${endStn.name} (${endStn.code}) · ${stations ? stations.length : 0} scheduled stops · ${totalDist.toLocaleString()} km`;
    }

    // Status Badges & Top Capsules
    const delayText = document.getElementById('delay-status-text');
    if (delayText) delayText.textContent = live.delay > 0 ? `Delayed ${live.delay} min` : 'On Time';

    const liveText = document.getElementById('live-status-text');
    if (liveText) liveText.textContent = `Live · updated ${live.last_updated}`;

    // Find next station and station after next station
    let nextIdx = -1;
    if (stations && stations.length > 0) {
        nextIdx = stations.findIndex(s => s.code === live.next_station_code);
        if (nextIdx === -1) nextIdx = stations.findIndex(s => s.status === 'upcoming' || s.status === 'current');
        if (nextIdx === -1) nextIdx = Math.min(1, stations.length - 1);
    }
    
    const nextStn = (stations && stations[nextIdx]) ? stations[nextIdx] : (stations ? stations[0] : { name: 'Station', code: 'STN', platform: 1, stay: 'Halt' });
    const afterStn = (stations && nextIdx + 1 < stations.length) ? stations[nextIdx + 1] : null;

    // 2. NEXT STOP Hero Card
    const nextStnNameEl = document.getElementById('next-stn-name');
    if (nextStnNameEl) nextStnNameEl.textContent = nextStn.name;

    const nextStnCodeEl = document.getElementById('next-stn-code');
    if (nextStnCodeEl) nextStnCodeEl.textContent = nextStn.code;

    const nextStnPlatEl = document.getElementById('next-stn-platform');
    if (nextStnPlatEl) nextStnPlatEl.textContent = nextStn.platform || '1';

    const nextStnHaltEl = document.getElementById('next-stn-halt');
    if (nextStnHaltEl) nextStnHaltEl.textContent = nextStn.stay || '3 min halt';

    const etaTimeEl = document.getElementById('eta-pill-time');
    if (etaTimeEl) etaTimeEl.textContent = live.eta_time || nextStn.arr_time || '--:--';

    const etaMinEl = document.getElementById('eta-pill-min');
    if (etaMinEl) etaMinEl.textContent = `${live.eta_min || 30} min`;

    const etaDiffEl = document.getElementById('eta-diff-delay');
    if (etaDiffEl) {
        if (live.delay > 0) {
            etaDiffEl.textContent = `${live.delay} min behind schedule`;
            etaDiffEl.className = 'exp-diff-delay';
        } else {
            etaDiffEl.textContent = 'On time';
            etaDiffEl.style.color = '#15803d';
        }
    }

    const afterTagLabel = document.getElementById('after-tag-label');
    const afterNextText = document.getElementById('after-next-text');
    if (afterStn) {
        if (afterTagLabel) afterTagLabel.textContent = `AFTER ${nextStn.code}`;
        if (afterNextText) afterNextText.textContent = `${afterStn.name} · arrives ${afterStn.arr_time || afterStn.sched} · ${afterStn.stay || 'Halt'}`;
    } else {
        if (afterTagLabel) afterTagLabel.textContent = 'TERMINUS';
        if (afterNextText) afterNextText.textContent = `${nextStn.name} is the final destination.`;
    }

    // 3. 2x2 Metric Cards
    const valSpeed = document.getElementById('val-speed');
    if (valSpeed) valSpeed.textContent = live.speed;

    const valDelay = document.getElementById('val-delay');
    if (valDelay) valDelay.textContent = live.delay;

    const valDist = document.getElementById('val-dist');
    if (valDist) valDist.textContent = (live.covered_dist || 0).toLocaleString();

    const pct = totalDist > 0 ? Math.round(((live.covered_dist || 0) / totalDist) * 100) : 0;
    const coveredRatio = document.getElementById('covered-ratio-desc');
    if (coveredRatio) coveredRatio.textContent = `${pct}% of ${totalDist.toLocaleString()} km`;

    const valRem = document.getElementById('val-remaining');
    const remKm = live.remaining_dist || Math.max(0, totalDist - (live.covered_dist || 0));
    if (valRem) valRem.textContent = remKm.toLocaleString();

    const remDest = document.getElementById('remaining-dest-desc');
    if (remDest) remDest.textContent = `To ${endStn.name} (${endStn.code})`;

    // 4. Horizontal Route Card
    const routePct = document.getElementById('route-pct-val');
    if (routePct) routePct.textContent = `${pct}%`;

    const routeTotalKm = document.getElementById('route-total-km');
    if (routeTotalKm) routeTotalKm.textContent = totalDist.toLocaleString();

    const routeBetween = document.getElementById('route-between-info');
    const lastPassedName = live.last_passed_station || (nextIdx > 0 && stations ? stations[nextIdx - 1].name : startStn.name);
    if (routeBetween) routeBetween.textContent = `${lastPassedName} and ${nextStn.name}`;

    renderRouteTrack(stations, pct, train.id, live.speed, nextIdx);

    // 5. Timetable Table (Page 2)
    renderTimetable(stations, nextIdx, live.eta_time);
}

function renderRouteTrack(stations, progressPct, trainId, speed, nextIdx) {
    const badgeLeft = Math.max(5, Math.min(94, progressPct));

    // Update 3D Locomotive position & tag
    const trainAssembly = document.getElementById('train-assembly-3d');
    if (trainAssembly) {
        trainAssembly.style.left = `${badgeLeft}%`;
    }

    const speedTag = document.getElementById('loco-speed-tag');
    if (speedTag) {
        speedTag.textContent = `${trainId} · ${speed} km/h`;
    }

    // Render Diorama Stations
    const stationsRow = document.getElementById('diorama-stations-row');
    if (stationsRow && stations && stations.length > 0) {
        let stationsHtml = '';
        stations.forEach((s, idx) => {
            let nodeClass = 'upcoming';
            if (idx < nextIdx) {
                nodeClass = 'departed';
            } else if (idx === nextIdx) {
                nodeClass = 'next-stop';
            }

            stationsHtml += `
                <div class="diorama-stop-node ${nodeClass}" onclick="if(map) map.flyTo([${s.lat}, ${s.lon}], 11)">
                    <div class="stop-bead-3d"></div>
                    <div class="diorama-stn-title">${s.name}</div>
                    <div class="diorama-stn-sub">${s.code} · ${s.dist} km</div>
                </div>
            `;
        });
        stationsRow.innerHTML = stationsHtml;
    }
}

function renderTimetable(stations, nextIdx, etaTime) {
    const tbody = document.getElementById('timetable-body');
    if (!tbody || !stations || stations.length === 0) return;

    let rowsHtml = '';
    stations.forEach((s, idx) => {
        const isNext = (idx === nextIdx);
        const isPassed = (idx < nextIdx);
        const isSource = s.is_source || idx === 0;
        const isDest = s.is_destination || idx === stations.length - 1;

        const rowClass = isNext ? 'row-next-stop' : '';

        let nodeClass = 'node-upcoming';
        if (isPassed) nodeClass = 'node-departed';
        if (isNext) nodeClass = 'node-next';

        let tagHtml = `<span class="stn-badge-tag">${s.code}</span>`;
        if (isSource) tagHtml = `<span class="stn-badge-tag" style="color:#16a34a; font-weight:800;">ORIGIN</span>`;
        if (isDest) tagHtml = `<span class="stn-badge-tag" style="color:#dc2626; font-weight:800;">DESTINATION</span>`;

        let statusPill = '';
        if (isSource && isPassed) {
            statusPill = `<span class="tb-status-pill departed">Departed</span>`;
        } else if (isDest) {
            statusPill = isPassed 
                ? `<span class="tb-status-pill departed">Arrived</span>`
                : `<span class="tb-status-pill terminates">Terminates</span>`;
        } else if (isPassed) {
            statusPill = `<span class="tb-status-pill departed">Departed</span>`;
        } else if (isNext) {
            statusPill = `<span class="tb-status-pill next-stop">Next · ETA ${etaTime || s.arr_time || s.sched}</span>`;
        } else {
            statusPill = `<span class="tb-status-pill expected">Expected</span>`;
        }

        const arrDisp = isSource ? '—' : (s.arr_time || s.sched || '--:--');
        const depDisp = isDest ? '—' : (s.dep_time || s.sched || '--:--');

        rowsHtml += `
            <tr class="${rowClass}">
                <td>
                    <div class="stn-cell-wrap">
                        <div class="stn-timeline-node ${nodeClass}"></div>
                        <div class="stn-name-block">
                            <span class="stn-title-bold">${s.name}</span>
                            ${tagHtml}
                        </div>
                    </div>
                </td>
                <td><b>${arrDisp}</b></td>
                <td><b>${depDisp}</b></td>
                <td>${s.stay || 'Halt'}</td>
                <td>${s.platform || '1'}</td>
                <td>${s.dist} km</td>
                <td>${statusPill}</td>
            </tr>
        `;
    });

    tbody.innerHTML = rowsHtml;
}

function hav(a, b, c, d) {
    const R = 6371, dl = (c - a) * Math.PI / 180, dn = (d - b) * Math.PI / 180;
    const x = Math.sin(dl / 2) ** 2 + Math.cos(a * Math.PI / 180) * Math.cos(c * Math.PI / 180) * Math.sin(dn / 2) ** 2;
    return R * 2 * Math.atan2(Math.sqrt(x), Math.sqrt(1 - x));
}

function initOrUpdateMap(data) {
    const { live, stations, line_coords } = data;
    const TL = live.lat;
    const TN = live.lon;
    latestTrainLat = TL;
    latestTrainLon = TN;
    const floatingCoords = document.getElementById('floating-live-coords');
    if (floatingCoords) {
        floatingCoords.textContent = `GPS: ${TL.toFixed(4)}, ${TN.toFixed(4)} · ${live.speed || 0} km/h`;
    }
    if (!stations || stations.length === 0) return;

    const sourceStn = stations[0];
    const destStn = stations[stations.length - 1];
    
    if (!map || loadedTrainId !== data.train.id) {
        if(map) { map.remove(); }
        loadedTrainId = data.train.id;
        map = L.map('map', {zoomControl:true, attributionControl:true});
        
        // Original OpenStreetMap (Standard Base Map - 100% Free, No Watermark/API Key)
        const osmStandard = L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
        }).addTo(map);

        // High-resolution Satellite Imagery
        const esriSat = L.tileLayer('https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}', {
            maxZoom: 18,
            attribution: 'Tiles &copy; Esri &mdash; Source: Esri, Maxar, Earthstar Geographics'
        });

        // OpenRailwayMap (Live Railway Track Overlay)
        const railwayOverlay = L.tileLayer('https://{s}.tiles.openrailwaymap.org/standard/{z}/{x}/{y}.png', {
            maxZoom: 19,
            attribution: 'Map: &copy; <a href="https://www.OpenRailwayMap.org">OpenRailwayMap</a>'
        });

        // Layer Switcher Control
        L.control.layers(
            { "🗺️ Original OpenStreetMap": osmStandard, "🛰️ Satellite View": esriSat },
            { "🛤️ Railway Track Network": railwayOverlay },
            { position: 'topright' }
        ).addTo(map);

        // Track polyline geometry (complete track curves)
        let trackPoints = [];
        if (line_coords && line_coords.length > 1) {
            trackPoints = line_coords.map(c => [c[1], c[0]]);
        } else {
            trackPoints = stations.map(s => [s.lat, s.lon]);
        }
        
        if (trackPoints.length > 1) {
            L.polyline(trackPoints, { color: '#3b82f6', weight: 4, opacity: 0.75 }).addTo(map);
        }

        // 1. DIRECTLY ADD PROMINENT SOURCE (ORIGIN) MARKER
        const srcIcon = L.divIcon({
            html: `
                <div class="stn-pin-src" style="background:#16a34a; color:#fff; border:2px solid #fff; border-radius:18px; padding:3px 9px; font-weight:800; font-size:11px; white-space:nowrap; box-shadow:0 0 14px rgba(22,163,74,0.9); display:flex; align-items:center; gap:4px;">
                    <span>🚩 START</span>
                    <span style="background:rgba(0,0,0,0.25); padding:1px 5px; border-radius:8px;">${sourceStn.code}</span>
                </div>
            `,
            className: '',
            iconAnchor: [40, 14]
        });
        const srcMarker = L.marker([sourceStn.lat, sourceStn.lon], { icon: srcIcon, zIndexOffset: 1200 }).addTo(map);
        srcMarker.bindPopup(`
            <div style="font-size:11px; font-weight:800; color:#4ade80; text-transform:uppercase;">🚩 Train Origin (Source)</div>
            <b style="font-size:14px; color:#f1f5f9;">${sourceStn.name} (${sourceStn.code})</b><br>
            <span style="color:#94a3b8; font-size:11px;">Departure: <b style="color:#facc15;">${sourceStn.dep_time || sourceStn.sched}</b> · Day ${sourceStn.day}</span><br>
            <span style="color:#64748b; font-size:10px;">Stop 1 of ${stations.length} scheduled stops</span>
        `);

        // 2. DIRECTLY ADD PROMINENT DESTINATION MARKER
        const dstIcon = L.divIcon({
            html: `
                <div class="stn-pin-dst" style="background:#dc2626; color:#fff; border:2px solid #fff; border-radius:18px; padding:3px 9px; font-weight:800; font-size:11px; white-space:nowrap; box-shadow:0 0 14px rgba(220,38,38,0.9); display:flex; align-items:center; gap:4px;">
                    <span>🏁 DEST</span>
                    <span style="background:rgba(0,0,0,0.25); padding:1px 5px; border-radius:8px;">${destStn.code}</span>
                </div>
            `,
            className: '',
            iconAnchor: [38, 14]
        });
        const dstMarker = L.marker([destStn.lat, destStn.lon], { icon: dstIcon, zIndexOffset: 1200 }).addTo(map);
        dstMarker.bindPopup(`
            <div style="font-size:11px; font-weight:800; color:#f87171; text-transform:uppercase;">🏁 Final Destination</div>
            <b style="font-size:14px; color:#f1f5f9;">${destStn.name} (${destStn.code})</b><br>
            <span style="color:#94a3b8; font-size:11px;">Arrival: <b style="color:#38bdf8;">${destStn.arr_time || destStn.sched}</b> · Total ${destStn.dist} km</span><br>
            <span style="color:#64748b; font-size:10px;">Final Stop (${stations.length} of ${stations.length})</span>
        `);

        // 3. INTERMEDIATE COMMERCIAL STOPS ONLY (No pass-through waypoints)
        const midStops = stations.slice(1, -1);
        midStops.forEach(s => {
            if (s.lat === 0 && s.lon === 0) return;
            let bg = '#1e3a5f', bd = '#3b82f6', sz = 11, gl = '';
            if (s.status === 'passed') { bg = '#22c55e'; bd = '#16a34a'; sz = 10; gl = '0 0 6px #22c55e'; }
            if (s.status === 'current') { bg = '#facc15'; bd = '#ea580c'; sz = 16; gl = '0 0 14px #facc15'; }

            const ic = L.divIcon({
                html: `<div style="width:${sz}px; height:${sz}px; border-radius:50%; background:${bg}; border:2.5px solid ${bd}; box-shadow:${gl};"></div>`,
                className: '', iconAnchor: [sz / 2, sz / 2]
            });
            const colorSt = s.status === 'passed' ? '#4ade80' : s.status === 'current' ? '#fbbf24' : '#60a5fa';
            const popup = `
                <div style="font-size:10px; color:#94a3b8; font-weight:700;">STOP ${s.stop_number} OF ${s.total_stops}</div>
                <b style="font-size:13px; color:#f1f5f9;">${s.name} (${s.code})</b><br>
                <span style="color:#94a3b8; font-size:11px;">Arr: <b>${s.arr_time || s.sched}</b> | Dep: <b>${s.dep_time || s.sched}</b></span><br>
                <span style="color:#facc15; font-size:11px; font-weight:600;">⏱️ ${s.stay || 'Halt'}</span> · 
                <span style="color:${colorSt}; font-size:11px; font-weight:700; text-transform:uppercase;">${s.status}</span><br>
                <span style="color:#64748b; font-size:10px;">${s.dist} km from start · Platform ${s.platform}</span>
            `;
            L.marker([s.lat, s.lon], { icon: ic }).addTo(map).bindPopup(popup);
        });

        // 4. LIVE TRAIN MARKER
        const ti = L.divIcon({
            html: `<div style="font-size:30px; animation:tp 2s ease-in-out infinite; filter:drop-shadow(0 0 12px rgba(250,204,21,0.9));">🚆</div>`,
            className: '', iconAnchor: [15, 15]
        });
        trainMarker = L.marker([TL, TN], { icon: ti, zIndexOffset: 2000 }).addTo(map);
        trainMarker.bindPopup(`
            <b style="color:#fde68a; font-size:13px;">🚆 Train is HERE (Live)</b><br>
            <span style="color:#86efac; font-weight:700;">⚡ ${live.speed} km/h &nbsp;·&nbsp; ⏱️ ${live.delay}m late</span><br>
            <span style="color:#94a3b8; font-size:11px;">GPS: ${TL.toFixed(5)}, ${TN.toFixed(5)}</span><br>
            <span style="color:#60a5fa; font-size:11px;">Next Stop: <b>${live.next_station_name} (${live.next_station_code})</b></span>
        `);
        trainMarker.openPopup();

        // 5. DIRECTLY FIT BOUNDS TO SHOW SOURCE AND DESTINATION ON MAP
        const bounds = L.latLngBounds([
            [sourceStn.lat, sourceStn.lon],
            [destStn.lat, destStn.lon],
            [TL, TN]
        ]);
        map.fitBounds(bounds, { padding: [50, 50], maxZoom: 9 });

        // 6. SETUP QUICK-NAV BUTTONS ABOVE MAP
        const quickNav = document.getElementById('map-quick-nav');
        if (quickNav) {
            quickNav.innerHTML = `
                <button class="map-nav-btn src-btn" title="Focus Source Station" onclick="map.flyTo([${sourceStn.lat}, ${sourceStn.lon}], 11)">🚩 Source: ${sourceStn.code}</button>
                <button class="map-nav-btn live-btn" title="Focus Live Train Location" onclick="focusLiveTrain()">🚆 Train: Live (${live.speed || 0} km/h)</button>
                <button class="map-nav-btn dst-btn" title="Focus Final Destination" onclick="map.flyTo([${destStn.lat}, ${destStn.lon}], 11)">🏁 Dest: ${destStn.code}</button>
                <button class="map-nav-btn" title="Fit Entire Route" onclick="map.fitBounds([[${sourceStn.lat}, ${sourceStn.lon}], [${destStn.lat}, ${destStn.lon}], [${TL}, ${TN}]], {padding:[50,50]})">🗺️ View All</button>
                <button class="map-nav-btn" id="radar-toggle-btn" title="Show/Hide All Live Active Trains Across India" onclick="toggleLiveFleetRadar()">📡 All Live Trains</button>
            `;
        }

        setupUserGeolocation(TL, TN);
    } else {
        updateTrainLocation(data);
    }
}

function updateTrainLocation(data) {
    const { live } = data;
    const TL = live.lat;
    const TN = live.lon;
    latestTrainLat = TL;
    latestTrainLon = TN;
    const floatingCoords = document.getElementById('floating-live-coords');
    if (floatingCoords) {
        floatingCoords.textContent = `GPS: ${TL.toFixed(4)}, ${TN.toFixed(4)} · ${live.speed || 0} km/h`;
    }
    if (trainMarker && TL && TN) {
        trainMarker.setLatLng([TL, TN]);
        trainMarker.setPopupContent(`
            <b style="color:#fde68a;font-size:13px;">🚆 Train is HERE (Live)</b><br>
            <span style="color:#86efac;font-weight:700;font-size:11px;">⚡ ${live.speed} km/h &nbsp;·&nbsp; ⏱️ ${live.delay} min delay</span><br>
            <span style="color:#94a3b8;font-size:10px;">GPS: ${TL.toFixed(5)}, ${TN.toFixed(5)}</span><br>
            <span style="color:#60a5fa;font-size:10px;">➡️ Next: ${live.next_station_name}</span>
        `);
    }
    if (isAutoFollow && map && TL && TN) {
        map.panTo([TL, TN], { animate: true, duration: 1.0 });
    }
}

function focusLiveTrain() {
    if (!map || latestTrainLat == null || latestTrainLon == null) {
        console.warn('Live train coordinates not available yet');
        return;
    }
    map.flyTo([latestTrainLat, latestTrainLon], 14, {
        animate: true,
        duration: 1.2
    });
    if (trainMarker) {
        trainMarker.openPopup();
    }
}

function toggleAutoFollow() {
    isAutoFollow = !isAutoFollow;
    const btn = document.getElementById('btn-autofollow');
    const st = document.getElementById('autofollow-status');
    if (isAutoFollow) {
        if (btn) btn.classList.add('active');
        if (st) st.textContent = 'ON';
        focusLiveTrain();
    } else {
        if (btn) btn.classList.remove('active');
        if (st) st.textContent = 'OFF';
    }
}

window.focusLiveTrain = focusLiveTrain;
window.toggleAutoFollow = toggleAutoFollow;

function setupUserGeolocation(TL, TN) {
    const gs = document.getElementById('gs'), ds = document.getElementById('ds');
    if (!gs) return;
    if(navigator.geolocation) {
        navigator.geolocation.getCurrentPosition(
            (p) => {
                const ul=p.coords.latitude, un=p.coords.longitude, ac=p.coords.accuracy;
                const ui = L.divIcon({
                    html: `<div style="width:18px;height:18px;border-radius:50%;background:#3b82f6;border:3px solid #fff;box-shadow:0 0 0 6px rgba(59,130,246,0.25);animation:up 2s ease-in-out infinite;"></div>`,
                    className: '', iconAnchor: [9,9]
                });
                L.marker([ul, un], {icon: ui, zIndexOffset:1500}).addTo(map)
                    .bindPopup(`<b style="color:#93c5fd;">📍 Your Location</b><br><span style="color:#94a3b8;font-size:11px;">Lat:${ul.toFixed(5)}, Lon:${un.toFixed(5)}<br>Accuracy:±${Math.round(ac)}m</span>`);
                L.circle([ul, un], {radius: ac, color:'#3b82f6', fillColor:'#3b82f6', fillOpacity:0.07, weight:1}).addTo(map);
                L.polyline([[ul, un], [TL, TN]], {color:'#a78bfa', weight:2, opacity:0.5, dashArray:'6,6'}).addTo(map);
                
                const d = hav(ul, un, TL, TN);
                gs.style.color = '#15803d';
                gs.innerHTML = `Lat:${ul.toFixed(4)}, Lon:${un.toFixed(4)}`;
                if (ds) ds.innerHTML = `· You are <b>${d.toFixed(0)} km</b> from train`;
                const distLegend = document.getElementById('user-km-dist');
                if (distLegend) distLegend.textContent = d.toFixed(0);
            },
            (e) => {
                const m = {1:'Permission denied', 2:'GPS unavailable', 3:'GPS timeout'};
                gs.style.color = '#fca5a5';
                gs.innerHTML = '⚠️ ' + (m[e.code] || 'GPS error');
            },
            {enableHighAccuracy: true, timeout: 12000, maximumAge: 0}
        );
    } else {
        gs.innerHTML = '❌ Geolocation not supported';
    }
}

let radarLayerGroup = null;
let isRadarActive = false;

async function toggleLiveFleetRadar() {
    if (!map) return;
    const btn = document.getElementById('radar-toggle-btn');
    if (isRadarActive) {
        if (radarLayerGroup) {
            map.removeLayer(radarLayerGroup);
            radarLayerGroup = null;
        }
        isRadarActive = false;
        if (btn) {
            btn.style.background = '#ffffff';
            btn.style.color = '#0f172a';
            btn.textContent = '📡 All Live Trains';
        }
        return;
    }

    if (btn) {
        btn.textContent = '⏳ Loading Live Trains...';
    }

    try {
        const res = await fetch('/api/trains/live_active?limit=150');
        const trains = await res.json();
        
        radarLayerGroup = L.layerGroup();
        trains.forEach(t => {
            if (t.id === currentTrainId) return;
            const icon = L.divIcon({
                html: `<div style="font-size:16px; filter:drop-shadow(0 1px 2px rgba(0,0,0,0.35)); cursor:pointer;" title="#${t.id} ${t.name}">🚆</div>`,
                className: '',
                iconAnchor: [8, 8]
            });
            const m = L.marker([t.lat, t.lon], { icon }).addTo(radarLayerGroup);
            m.bindPopup(`
                <b style="font-size:13px; color:#1e1b4b;">🚆 #${t.id} · ${t.name}</b><br>
                <span style="font-size:11px; color:#475569;">${t.type} · <b>${t.speed} km/h</b> · ${t.delay > 0 ? t.delay + 'm delay' : 'On time'}</span><br>
                <span style="font-size:11px; color:#64748b;">➡️ Next: <b>${t.next_station}</b> (${t.eta})</span><br>
                <div style="margin-top:8px;">
                    <button onclick="loadTrain('${t.id}')" style="background:#f472b6; color:#fff; border:1.5px solid #0f172a; border-radius:8px; padding:3px 10px; font-weight:800; font-size:11px; cursor:pointer;">Track This Train</button>
                </div>
            `);
        });

        radarLayerGroup.addTo(map);
        isRadarActive = true;
        if (btn) {
            btn.style.background = '#fef08a';
            btn.style.color = '#854d0e';
            btn.textContent = `📡 Active Radar (${trains.length} Trains)`;
        }
    } catch(e) {
        console.error('Failed to load live fleet:', e);
        if (btn) btn.textContent = '❌ Failed to load';
    }
}
