import {api, portfolio} from './public-api.js?v=2';
import {attachEngineering} from './engineering-ui.js?v=public-2';
const $ = id => document.getElementById(id);
const finite = x => typeof x === 'number' && Number.isFinite(x);
const fmt = (x, d = 1) => finite(x)
    ? x.toLocaleString(undefined, { maximumFractionDigits: d }) : '—';
const published = await portfolio().catch(e=>{ $('status').textContent='Export unavailable'; $('blockerText').textContent=e.message; return null; });
const start = published?.start ?? Date.parse('2023-06-01T00:00:00Z'), step = 600000, end = published?.end ?? start+step;
if(published){$('publicScope').textContent=`Independent public edition · ${published.data.days} days of real held-out readings · ${published.data.start.slice(0,10)} to ${published.data.end_exclusive.slice(0,10)} (exclusive). Evaluation covers the full held-out period.`; $('sampleStart').textContent=published.data.start.slice(0,10); $('sampleEnd').textContent=published.data.end_exclusive.slice(0,10)+' (exclusive)'; $('jumpDate').min=new Date(start).toISOString().slice(0,16); $('jumpDate').max=new Date(end-step).toISOString().slice(0,16);}
$('timeSlider').max = (end - start) / step - 1;
let index = 0, selected = 1, rows = [], scene = null, isReady = false, playing = false, mode = 'replay', seq = 0, eventRows = [], eventCenter = 0, uploaded = [];
let timer;
let engineeringUI = null;
let geometryById = new Map();
let eventTicket = 0;
let historyTicket = 0;
let surfaceTicket = 0;
let displayedFrameTime = null;
let caseData = null;
let eventLimit = 300;
let activeView = 'overview';
let framePending = false;
let mapPoints = [];
const names = {
    power: 'Electrical power',
    rotor_speed: 'Rotor speed',
    gearbox_oil_temperature: 'Gearbox oil temperature',
    gearbox_bearing_temperature: 'Gearbox bearing temperature',
    generator_bearing_temperature: 'Generator bearing temperature',
    generator_stator_temperature: 'Generator stator temperature',
    wind_speed: 'Wind speed',
    wind_direction: 'Wind direction',
    ambient_temperature: 'Ambient temperature',
    pitch_a: 'Blade pitch A',
    pitch_b: 'Blade pitch B',
    pitch_c: 'Blade pitch C',
    nacelle_direction: 'Nacelle direction'
};
const units = {
    power: 'kilowatts',
    rotor_speed: 'revolutions per minute',
    wind_speed: 'metres per second',
    wind_direction: 'degrees',
    pitch_a: 'degrees',
    pitch_b: 'degrees',
    pitch_c: 'degrees',
    nacelle_direction: 'degrees'
};
const unit = k => units[k] || 'degrees Celsius';
const time = () => new Date(start + index * step).toISOString();
function element(tag, text, cls) {
    const e = document.createElement(tag);
    if (text !== undefined)
        e.textContent = text;
    if (cls)
        e.className = cls;
    return e;
}
function message(id, text) {
    $(id).textContent = text;
}
function report(err) {
    message('status', err.message || String(err));
}
function select(id) {
    if (isReady && selected !== id) clearSurface();
    selected = id;
    updateAssistantContext();
    scene?.select(id);
    if (activeView === 'focus') scene?.view('focus');
    renderDetail();
    engineeringUI?.update(rows,displayedFrameTime,selected,mode);
    drawFarmMap();
    if (eventRows.length && mode === 'replay') renderEventList();
    if (isReady && mode === 'replay')
        refreshHistory().catch(report);
}
for (let i = 1; i <= 6; i++) {
    const b = element('button', String(i).padStart(2, '0'));
    b.onclick = () => select(i);
    $('turbineButtons').append(b);
}
function renderDetail() {
    const r = rows.find(r => r.turbine === selected);
    message('turbineTitle', `Turbine ${String(selected).padStart(2, '0')}`);
    [...$('turbineButtons').children].forEach((b, i) => b.classList.toggle('active', i + 1 === selected));
    const geometry = geometryById.get(selected);
    message('assetGeometry', geometry ? `${fmt(geometry.hub_height)} metre hub · 92 metre rotor · 2,050 kilowatts rated` : 'Awaiting verified dimensions');
    $('signalList').replaceChildren();
    $('explain').replaceChildren();
    $('peer').replaceChildren();
    if (!r) {
        $('turbineStatus').dataset.health = 'grey';
        message('turbineStatus', 'No measurement at this interval');
        message('explain', 'No anomaly assessment available.');
        message('peer', 'No comparison available.');
        return;
    }
    $('turbineStatus').dataset.health = r.health || 'grey';
    message('turbineStatus', `${r.state || 'unknown'} · ${mode === 'upload' ? 'preliminary upload' : r.health || 'unavailable'} · Score ${fmt(r.score ?? r.instant_score, 2)}`);
    renderSignals(r);
    renderExplanation(r);
    renderPeers(r);
}
// Display measured and expected quantities in original physical units.
function renderSignals(r) {
    for (const key of Object.keys(names)) {
        if (!(key in r))
            continue;
        const div = element('div', undefined, 'signal');
        div.append(element('span', names[key]), element('b', `${fmt(r[key])} ${unit(key)}`));
        if ('expected_' + key in r)
            div.append(element('small', `Expected ${fmt(r['expected_' + key])} · Residual ${fmt(r['residual_' + key])}`));
        $('signalList').append(div);
    }
}
// Rank the evidence contributing to the current score.
function renderExplanation(r) {
    const entries = Object.keys(names)
        .map(k => [k, mode === 'upload'
            ? Math.abs(r['standardized_' + k]) : r['contribution_' + k]])
        .filter(([, v]) => finite(v) && v > 0)
        .sort((a, b) => b[1] - a[1]);
    const total = entries.reduce((s, e) => s + e[1], 0);
    if (!total)
        message('explain', 'Insufficient calibrated evidence or zero residual contribution.');
    for (const [k, v] of entries) {
        const delta = r['residual_' + k];
        const direction = delta >= 0 ? 'above' : 'below';
        const detail = finite(delta)
            ? `${direction} expected by ${fmt(Math.abs(delta))} ${unit(k)}`
            : 'current residual unavailable';
        const contribution = `${names[k]}: ${fmt(v / total * 100, 0)}% of evidence`;
        $('explain').append(element('div', `${contribution} · ${detail}`));
        const bar = element('div', undefined, 'bar'), i = element('i');
        i.style.width = v / total * 100 + '%';
        bar.append(i);
        $('explain').append(bar);
    }
    if (entries.length)
        $('explain').append(element('p', 'Evidence of deviation, not a confirmed mechanical cause.'));
}
// Display the leave-one-turbine-out reference.
function renderPeers(r) {
    const peers = Object.keys(names).filter(k => finite(r['peer_difference_' + k]));
    if (!peers.length)
        message('peer', 'At least three other generating turbines are needed for a reference.');
    else
        for (const k of peers)
            $('peer').append(element('div', `${names[k]}: ${fmt(r['peer_difference_' + k], 2)} standardized units from peer median`));
}
function updateRows(newRows) {
    rows = newRows;
    refreshSolarClock();
    updateAssistantContext();
    updateSceneTelemetry();
    drawFarmMap();
    scene?.setRows(rows);
    scene?.select(selected);
    const p = rows.filter(r => finite(r.power));
    const powerTotal = fmt(p.reduce((sum, row) => sum + row.power, 0) / 1000, 2);
    const powerText = p.length === 6 ? powerTotal + ' megawatts'
        : p.length ? powerTotal + ' partial' : 'Not yet measured';
    message('farmPower', powerText);
    const monitored = rows.filter(r => finite(r.score));
    message('coverage', mode === 'replay' && rows.length ? `${monitored.length}/6` : 'Not yet measured');
    message('alarmCount', mode === 'replay' && rows.some(r=>typeof r.alarm==='boolean') ? String(rows.filter(r => r.alarm === true).length) : 'Unavailable');
    renderDetail();
    engineeringUI?.update(rows,displayedFrameTime,selected,mode);
}
// Plot verified positions on a north-up overhead map with no invented geographic boundaries.
function drawFarmMap() {
    const canvas = $('farmMap');
    const context = canvas.getContext('2d');
    const width = 184, height = 132;
    context.setTransform(canvas.width / width, 0, 0, canvas.height / height, 0, 0);
    context.clearRect(0, 0, width, height);
    const positions = [...geometryById.values()];
    if (!positions.length) return;
    const extent = Math.max(...positions.flatMap(p => [Math.abs(p.x), Math.abs(p.z)]), 1);
    const scale = (height - 26) / (extent * 2);
    context.strokeStyle = '#d2e0df';
    for (let x = 10; x < width; x += 20) {
        context.beginPath(); context.moveTo(x, 0); context.lineTo(x, height); context.stroke();
    }
    for (let y = 10; y < height; y += 20) {
        context.beginPath(); context.moveTo(0, y); context.lineTo(width, y); context.stroke();
    }
    const colors = { green: '#168c65', amber: '#d79422', red: '#d34048', grey: '#8e9d9f' };
    mapPoints = positions.map(point => ({ id: point.turbine, x: width / 2 + point.x * scale, y: height / 2 + point.z * scale }));
    for (const point of mapPoints) {
        const row = rows.find(item => item.turbine === point.id);
        context.fillStyle = colors[row?.health] || colors.grey;
        context.beginPath(); context.arc(point.x, point.y, 6, 0, Math.PI * 2); context.fill();
        if (point.id === selected) {
            context.strokeStyle = '#133e43'; context.lineWidth = 1.8;
            context.beginPath(); context.arc(point.x, point.y, 9, 0, Math.PI * 2); context.stroke();
            context.lineWidth = 1;
        }
        context.fillStyle = '#18373d'; context.font = '11px sans-serif';
        context.textAlign = 'center'; context.fillText(String(point.id), point.x, point.y + 18);
    }
    context.fillStyle = '#18373d'; context.font = 'bold 11px sans-serif';
    context.fillText('N', width - 10, 12);
    context.beginPath(); context.moveTo(width - 10, 15); context.lineTo(width - 14, 23); context.lineTo(width - 6, 23); context.closePath(); context.fill();
}
$('farmMap').onclick = event => {
    const canvas = $('farmMap');
    const box = canvas.getBoundingClientRect();
    const x = (event.clientX - box.left) * 184 / box.width;
    const y = (event.clientY - box.top) * 132 / box.height;
    const nearest = mapPoints.map(point => ({ ...point, distance: Math.hypot(x - point.x, y - point.y) })).sort((a,b) => a.distance - b.distance)[0];
    if (nearest && nearest.distance < 15) select(nearest.id);
};
// Update the scene overlay using the same measurements as the turbine pose.
function updateSceneTelemetry() {
    const stamp = mode === 'upload' ? rows[0]?.timestamp : displayedFrameTime;
    message('sceneTime', stamp ? stamp.slice(0, 16).replace('T', ' ') + ' Coordinated Universal Time' : 'No interval selected');
    const values = rows.filter(r => finite(r.wind_speed) && finite(r.wind_direction));
    if (!values.length) {
        message('sceneWind', 'Wind measurements unavailable');
        return;
    }
    const speed = values.reduce((sum, row) => sum + row.wind_speed, 0) / values.length;
    const north = values.reduce((sum, row) => sum + Math.cos(row.wind_direction * Math.PI / 180), 0);
    const east = values.reduce((sum, row) => sum + Math.sin(row.wind_direction * Math.PI / 180), 0);
    const direction = Math.hypot(north, east) < 1e-8 ? null : (Math.atan2(east, north) * 180 / Math.PI + 360) % 360;
    message('sceneWind', `Mean wind ${fmt(speed)} metres per second · ${finite(direction) ? fmt(direction, 0) + '° from' : 'direction unavailable'} · ${values.length}/6 turbines`);
}
function showFrameTime(t) {
    message('timeDisplay', t.slice(0, 16).replace('T', ' ') + ' Coordinated Universal Time');
    $('jumpDate').value = t.slice(0, 16);
    message('partition', t < '2023' ? 'Retrospective score · not a prospective alarm' : 'Held-out historical test period');
}
async function loadFrame() {
    if (!isReady || mode !== 'replay')
        return;
    const ticket = ++seq;
    clearSurface();
    const t = time();
    framePending = true;
    $('viewport').setAttribute('aria-busy', 'true');
    // Keep the previous frame labelled with its actual timestamp until the new one arrives.
    message('partition', `Loading ${t.slice(0, 16).replace('T', ' ')} Coordinated Universal Time · previous frame retained`);
    try {
        const d = await api('frame?time=' + encodeURIComponent(t));
        if (ticket === seq && mode === 'replay') {
            if (displayedFrameTime !== t) clearSurface();
            displayedFrameTime = t;
            showFrameTime(t);
            updateRows(d.rows);
        }
    } catch (error) {
        if (ticket === seq && mode === 'replay') message('partition', 'Requested interval could not be loaded; previous frame retained.');
        throw error;
    } finally {
        if (ticket === seq) {
            framePending = false;
            $('viewport').setAttribute('aria-busy', 'false');
        }
    }
}
function jump(t, refresh = true) {
    const ts = Date.parse(t);
    if (!Number.isFinite(ts)) return;
    if(ts < start || ts >= end){ message('status','Date outside public sample'); return; }
    index = Math.max(0, Math.min(Number($('timeSlider').max), Math.floor((ts - start) / step)));
    $('timeSlider').value = index;
    loadFrame().catch(report);
    if (refresh && mode === 'replay') {
        refreshEvents().catch(report);
        refreshHistory().catch(report);
    }
}
$('timeSlider').oninput = () => {
    index = Number($('timeSlider').value);
    clearTimeout(timer);
    timer = setTimeout(() => loadFrame().catch(report), 90);
};
$('timeSlider').onchange = () => {
    refreshEvents().catch(report);
    refreshHistory().catch(report);
};
$('jumpDate').onchange = () => jump($('jumpDate').value + 'Z');
function syncPlayback() {
    const label = playing ? 'Pause' : 'Play';
    message('play', label);
    message('overlayPlay', label);
}
function togglePlayback() {
    if (!isReady || mode !== 'replay') return;
    playing = !playing;
    syncPlayback();
}
$('play').onclick = $('overlayPlay').onclick = togglePlayback;
$('stepBack').onclick = () => { if (mode === 'replay') { playing = false; syncPlayback(); jump(Math.max(start,start + (index - 1) * step)); } };
$('stepForward').onclick = () => { if (mode === 'replay') { playing = false; syncPlayback(); jump(Math.min(end-step,start + (index + 1) * step)); } };
setInterval(() => {
    if (!playing || !isReady || mode !== 'replay' || framePending)
        return;
    index += Number($('speed').value);
    if (index > Number($('timeSlider').max)) {
        index = Number($('timeSlider').max);
        playing = false;
        syncPlayback();
    }
    $('timeSlider').value = index;
    loadFrame().catch(report);
}, 1000);
// Camera controls affect presentation only, never the measured data.
function chooseView(value) {
    activeView = value;
    const ids = { overview: 'overviewView', ground: 'groundView', focus: 'focusView' };
    for (const [modeName, id] of Object.entries(ids)) $(id).classList.toggle('active', modeName === value);
    scene?.view(value);
}
$('resetView').onclick = () => chooseView('overview');
$('overviewView').onclick = () => chooseView('overview');
$('groundView').onclick = () => chooseView('ground');
$('focusView').onclick = () => chooseView('focus');
$('tourView').onclick = () => {
    const enabled = $('tourView').getAttribute('aria-pressed') !== 'true';
    activeView = enabled ? 'tour' : 'overview';
    scene?.tour(enabled);
    if (enabled) ['overviewView', 'groundView', 'focusView'].forEach(id => $(id).classList.remove('active'));
};
function bindToggle(id, method, on, off) {
    const button = $(id);
    button.onclick = () => {
        const enabled = button.getAttribute('aria-pressed') !== 'true';
        button.setAttribute('aria-pressed', String(enabled));
        button.textContent = enabled ? on : off;
        scene?.[method](enabled);
    };
}
bindToggle('windToggle', 'setAirflow', 'Airflow on', 'Airflow off');
bindToggle('wakeToggle', 'setWakes', 'Wakes on', 'Wakes off');
bindToggle('qualityToggle', 'setQuality', 'High quality', 'Economy quality');
// Keep measured telemetry and evidence accessible without scrolling the scene inspector.
function setInspectorTab(evidence) {
    $('signalList').hidden = evidence;
    $('evidencePanel').hidden = !evidence;
    $('telemetryTab').setAttribute('aria-pressed', String(!evidence));
    $('evidenceTab').setAttribute('aria-pressed', String(evidence));
    document.querySelector('.workspace .detail').scrollTop = 0;
}
$('telemetryTab').onclick = () => setInspectorTab(false);
$('evidenceTab').onclick = () => setInspectorTab(true);
$('inspectorToggle').onclick = () => {
    const inspector = document.querySelector('.workspace .detail');
    inspector.hidden = !inspector.hidden;
    $('farmWorkspace').classList.toggle('inspector-hidden', inspector.hidden);
    $('inspectorToggle').setAttribute('aria-pressed', String(!inspector.hidden));
    message('inspectorToggle', inspector.hidden ? 'Show inspector' : 'Hide inspector');
    scene?.resize?.();
};
$('fullscreen').onclick = () => {
    if (document.fullscreenElement)
        document.exitFullscreen();
    else
        $('viewport').requestFullscreen().catch(report);
};
// Keep messages outside the graph so the plotting library cannot leave old text behind.
function setPlotMessage(id, text) {
    const graph = $(id);
    if (window.Plotly && graph.classList.contains('js-plotly-plot')) {
        Plotly.purge(graph);
    }
    graph.replaceChildren();
    graph.hidden = true;
    message(id + 'Status', text);
    $(id + 'Status').hidden = false;
}

// Render only inside the dedicated graph element with a measured container size.
async function renderPlot(id, traces, options) {
    const graph = $(id);
    if (!graph.classList.contains('js-plotly-plot')) {
        graph.replaceChildren();
    }
    $(id + 'Status').hidden = true;
    graph.hidden = false;
    await Plotly.react(graph, traces, { ...options, autosize: true }, {
        responsive: true,
        displaylogo: false
    });
}

// Respond to panel resizing as well as browser window resizing.
const plotResizeObserver = new ResizeObserver(entries => {
    for (const entry of entries) {
        const graph = entry.target.querySelector('.plot');
        if (window.Plotly && graph && !graph.hidden && graph._fullLayout) {
            Promise.resolve(Plotly.Plots.resize(graph)).catch(report);
        }
    }
});
for (const frame of document.querySelectorAll('.plot-frame')) {
    plotResizeObserver.observe(frame);
}

const layout = {
    paper_bgcolor: 'transparent',
    plot_bgcolor: 'transparent',
    margin: { l: 55, r: 15, t: 20, b: 45 },
    font: { family: 'Segoe UI, sans-serif', size: 11, color: '#40546c' },
    legend: { orientation: 'h' },
    xaxis: { gridcolor: '#e2ebe8' },
    yaxis: { gridcolor: '#e2ebe8' }
};
async function refreshHistory() {
    if (!isReady || mode !== 'replay')
        return;
    const ticket = ++historyTicket;
    const t = time(), id = selected, key = $('target').value;
    const series = await api(`series?turbine=${id}&time=${encodeURIComponent(t)}&days=7`);
    if (ticket !== historyTicket || id !== selected || key !== $('target').value || mode !== 'replay')
        return;
    if (!window.Plotly) {
        setPlotMessage('historyPlot', 'Plot library unavailable; check internet access.');
        return;
    }
    const keys = [key, 'expected_' + key, 'residual_' + key];
    if (!series.some(row => keys.some(name => finite(row[name])))) {
        setPlotMessage('historyPlot', 'No finite measurements or predictions for this signal and interval.');
        return;
    }
    const x = series.map(r => r.timestamp);
    await renderPlot('historyPlot', [
        {
            x,
            y: series.map(r => r[key]),
            name: 'Measured',
            type: 'scatter',
            mode: 'lines',
            line: { color: '#4769b6' }
        },
        {
            x,
            y: series.map(r => r['expected_' + key]),
            name: 'Expected',
            type: 'scatter',
            mode: 'lines',
            line: { color: '#8696b6', dash: 'dot' }
        },
        {
            x,
            y: series.map(r => r['residual_' + key]),
            name: 'Residual',
            type: 'scatter',
            mode: 'lines',
            line: { color: '#d99134' }
        }
    ], { ...layout, title: { text: `Turbine ${id} · Seven days ending ${t.slice(0, 16).replace('T', ' ')}`, font: { size: 11 } }, margin: { ...layout.margin, t: 35 }, yaxis: { ...layout.yaxis, title: unit(key) } });
}
$('target').onchange = () => refreshHistory().catch(report);
$('refreshHistory').onclick = () => refreshHistory().catch(report);
function clearSurface() {
    surfaceTicket++;
    setPlotMessage('surfacePlot', 'The trained-model surface requires the full local edition. Measured and expected signal history remains available here.');
    message('surfaceNote', '');
}
async function showPowerSurface() {
    if (!isReady || mode !== 'replay')
        return;
    const ticket = ++surfaceTicket;
    const turbine = selected;
    const referenceTime = displayedFrameTime;
    if (!referenceTime || framePending) return;
    setPlotMessage('surfacePlot', 'Calculating the healthy power surface…');
    message('surfaceNote', '');
    try {
        const d = await api(`surface?turbine=${turbine}&time=${encodeURIComponent(referenceTime)}`);
        if (ticket !== surfaceTicket || turbine !== selected || referenceTime !== displayedFrameTime || mode !== 'replay') return;
        if (!window.Plotly)
            throw Error('Plot library unavailable');
        const o = d.observation;
        if (!d.power.some(row => row.some(finite))) {
            setPlotMessage('surfacePlot', 'No supported healthy surface for the selected interval.');
            return;
        }
        await renderPlot('surfacePlot', [
            {
                type: 'surface',
                x: d.wind_speed,
                y: d.wind_direction,
                z: d.power,
                colorscale: 'Tealgrn',
                showscale: false,
                name: 'Healthy surface'
            },
            {
                type: 'scatter3d',
                x: [o.wind_speed],
                y: [o.wind_direction],
                z: [o.power],
                mode: 'markers',
                marker: { color: '#e15158', size: 5 },
                name: 'Selected measurement'
            }
        ], {
            ...layout,
            margin: { l: 0, r: 0, t: 5, b: 0 },
            scene: {
                xaxis: { title: 'Wind speed' },
                yaxis: { title: 'Wind direction' },
                zaxis: { title: 'Power in kilowatts' }
            }
        });
        if (ticket !== surfaceTicket) return;
        const temperatureNote = `${d.model}; ambient temperature held at ${fmt(d.ambient_temperature)} degrees Celsius`;
        const pitchNote = `pitch at ${fmt(d.pitch)} degrees. Masked outside approximate selected-month operating support.`;
        message('surfaceNote', `Turbine ${turbine} · ${referenceTime.slice(0, 16).replace('T', ' ')} Coordinated Universal Time · ${temperatureNote}, ${pitchNote}`);
    }
    catch (e) {
        if (ticket !== surfaceTicket) return;
        setPlotMessage('surfacePlot', 'Healthy surface unavailable for this interval.');
        message('surfaceNote', e.message);
    }
}
$('surfaceButton').disabled=true; $('surfaceButton').title='Model inference is available only in the full local edition';
const eventColor = {
    fault: '#db525a',
    forced_stop: '#d99134',
    maintenance: '#547ea5',
    curtailment: '#c59a4d',
    standby: '#9ba8ad',
    unknown: '#9d83b4',
    normal: '#28a777'
};
async function refreshEvents() {
    if (!isReady || mode !== 'replay')
        return;
    const ticket = ++eventTicket;
    const t = time();
    const result = await api(`events?time=${encodeURIComponent(t)}&days=30`);
    if (ticket !== eventTicket || mode !== 'replay') return;
    eventRows = result;
    eventCenter = Date.parse(t);
    eventLimit = 300;
    renderEventList();
    drawTrack();
}
// Filter the list without discarding events from the underlying timeline.
function renderEventList() {
    const category = $('eventFilter').value;
    const onlySelected = $('selectedEvents').checked;
    const filtered = eventRows.filter(e => (category === 'all' || e.category === category) && (!onlySelected || e.turbine === selected));
    $('events').replaceChildren();
    message('eventCount', `${Math.min(filtered.length, eventLimit).toLocaleString()} of ${filtered.length.toLocaleString()} matching events`);
    if (!filtered.length) message('events', published?.data.events_available ? 'No matching source events in the published window.' : 'Recorded-event file was not included in this export.');
    const fragment = document.createDocumentFragment();
    for (const e of filtered.slice(0, eventLimit)) {
        const button = element('button', undefined, 'eventrow');
        button.append(element('span', e.start.slice(0, 16).replace('T', ' ')), element('span', `Turbine ${e.turbine}`), element('span', e.category), element('span', e.description));
        button.disabled=Date.parse(e.start)<start || Date.parse(e.start)>=end; button.title=button.disabled?'Event started outside published sample':'';
        button.onclick = () => {
            select(e.turbine);
            jump(e.start);
        };
        fragment.append(button);
    }
    if (filtered.length > eventLimit) {
        const more = element('button', 'Show 300 more events');
        more.onclick = () => { eventLimit += 300; renderEventList(); };
        fragment.append(more);
    }
    $('events').append(fragment);
}
$('eventFilter').onchange = $('selectedEvents').onchange = () => {
    eventLimit = 300;
    renderEventList();
};
function drawTrack() {
    const c = $('eventTrack'), w = c.clientWidth;
    c.width = w * devicePixelRatio;
    c.height = 32 * devicePixelRatio;
    const ctx = c.getContext('2d');
    ctx.scale(devicePixelRatio, devicePixelRatio);
    ctx.fillStyle = '#d8e7e0';
    ctx.fillRect(0, 14, w, 4);
    for (const e of eventRows) {
        const x = (Date.parse(e.start) - eventCenter) / (60 * 86400000) * w + w / 2;
        if (x < 0 || x > w)
            continue;
        ctx.fillStyle = eventColor[e.category] || '#777';
        ctx.fillRect(x, 3, 2, 26);
    }
    ctx.fillStyle = '#173d40';
    ctx.fillRect(w / 2 - 1, 0, 2, 32);
}
$('eventTrack').onclick = e => {
    if (!eventRows.length)
        return;
    const x = e.offsetX / $('eventTrack').clientWidth;
    const target = eventCenter + (x - .5) * 60 * 86400000;
    const sorted = eventRows.filter(e=>Date.parse(e.start)>=start&&Date.parse(e.start)<end).sort((a, b) => Math.abs(Date.parse(a.start) - target) - Math.abs(Date.parse(b.start) - target));
    if(!sorted.length)return;
    select(sorted[0].turbine);
    jump(sorted[0].start);
};
$('refreshEvents').onclick = () => refreshEvents().catch(report);
window.addEventListener('resize', drawTrack);
function modeSwitch(m) {
    clearSurface();
    mode = m;
    message('sceneMode', m === 'upload' ? 'KELMARSH · PRELIMINARY FILE ANALYSIS' : 'KELMARSH · HISTORICAL REPLAY');
    playing = false;
    historyTicket++;
    eventTicket++;
    surfaceTicket++;
    framePending = false;
    $('viewport').setAttribute('aria-busy', 'false');
    syncPlayback();
    for (const id of ['stepBack', 'overlayPlay', 'stepForward']) $(id).disabled = m !== 'replay';
    $('uploadPanel').hidden = m !== 'upload';
    $('replayPanel').hidden = m !== 'replay';
    $('uploadMode').classList.toggle('active', m === 'upload');
    $('replayMode').classList.toggle('active', m === 'replay');
    if (m === 'upload') {
        setPlotMessage('historyPlot', 'Historical signal plot is available in replay mode.');
        message('events', 'Historical events are available in replay mode.');
        message('eventCount', '');
    }
    if (m === 'replay' && isReady) {
        displayedFrameTime = null;
        updateRows([]);
        jump(time());
    }
    else {
        seq++;
        updateRows([]);
    }
}
$('replayMode').onclick = () => modeSwitch('replay');
$('uploadMode').onclick = () => message('status','File inference requires the full local edition'); $('uploadMode').disabled=true;
async function analyseUpload() {
    try {
        const file = $('uploadFile').files[0];
        if (!file)
            throw Error('Select a file first');
        const uploadModeAtStart = mode;
        const d = await api('upload', { method: 'POST', headers: { 'Content-Type': 'text/csv' }, body: await file.text() });
        if (mode !== uploadModeAtStart || mode !== 'upload') return;
        uploaded = d.rows;
        message('uploadNotice', d.notice);
        const select = $('uploadRows');
        select.replaceChildren();
        for (const t of [...new Set(uploaded.map(r => r.timestamp))].sort()) {
            const o = element('option', t);
            o.value = t;
            select.append(o);
        }
        select.hidden = false;
        select.onchange = () => updateRows(uploaded.filter(r => r.timestamp === select.value));
        select.onchange();
    }
    catch (e) {
        message('uploadNotice', e.message);
    }
}
$('analyse').onclick = analyseUpload;
// Jump to measured historical warning cases from the existing evaluation file.
function jumpToCase(event, field) {
    if (!event[field]) return;
    if (mode !== 'replay') modeSwitch('replay');
    playing = false;
    syncPlayback();
    select(event.turbine);
    jump(event[field]);
    chooseView('focus');
    $('viewport').scrollIntoView({ behavior: 'smooth', block: 'center' });
}
async function loadCases() {
    if (!isReady) return;
    try {
        if (!caseData) caseData = await api('results');
        const measured = (caseData.failures || []).filter(e => e.detected === true && finite(e.lead_days) && e.alarm_time && e.failure_start);
        measured.sort((a, b) => b.lead_days - a.lead_days);
        const panel = $('caseList');
        panel.replaceChildren();
        if (!measured.length) {
            message('caseList', 'No detected candidate events recorded in this release.');
            return;
        }
        for (const event of measured.slice(0, 6)) {
            const card = element('article', undefined, 'case');
            card.append(element('span', `Turbine ${event.turbine} · ${event.failure_start.slice(0, 10)}`));
            card.append(element('strong', `${fmt(event.lead_days, 2)} days`));
            card.append(element('p', event.description));
            const actions = element('div', undefined, 'case-actions');
            const alarm = element('button', 'First matched alarm');
            alarm.disabled = Date.parse(event.alarm_time)<start || Date.parse(event.alarm_time)>=end; alarm.title=alarm.disabled?'Outside the public replay sample':''; alarm.onclick = () => jumpToCase(event, 'alarm_time');
            const failure = element('button', 'Recorded event');
            failure.disabled = Date.parse(event.failure_start)<start || Date.parse(event.failure_start)>=end; failure.title=failure.disabled?'Outside the public replay sample':''; failure.onclick = () => jumpToCase(event, 'failure_start');
            actions.append(alarm, failure);
            card.append(actions);
            panel.append(card);
        }
        $('loadCases').textContent = `Top six of ${measured.length} detected cases`;
    } catch (error) {
        message('caseList', error.message);
    }
}
$('loadCases').onclick = loadCases;
async function showEvaluation() {
    if (!isReady) {
        $('evaluation').hidden = false;
        message('results', 'Not yet measured — no reviewed release.');
        return;
    }
    try {
        const data = caseData || await api('results');
        caseData = data;
        $('evaluation').hidden = false;
        $('results').replaceChildren();
        for (const [name, items] of Object.entries(data)) {
            const h = element('h3', name.replaceAll('_', ' '));
            $('results').append(h);
            if (!items.length) {
                $('results').append(element('p', 'No eligible records.'));
                continue;
            }
            const table = element('table', undefined, 'resulttable');
            const keys = Object.keys(items[0]), head = element('tr');
            for (const k of keys)
                head.append(element('th', k.replaceAll('_', ' ')));
            table.append(head);
            for (const item of items) {
                const tr = element('tr');
                for (const k of keys)
                    tr.append(element('td', typeof item[k] === 'number' ? fmt(item[k], 3) : String(item[k] ?? '—')));
                table.append(tr);
            }
            const wrap = element('div');
            wrap.style.overflowX = 'auto';
            wrap.append(table);
            $('results').append(wrap);
        }
        $('evaluation').scrollIntoView({ behavior: 'smooth' });
    }
    catch (e) {
        report(e);
    }
}
$('resultsButton').onclick = showEvaluation;
// Navigate to existing functional sections without creating a second data state.
for (const button of document.querySelectorAll('.rail-link')) {
    button.addEventListener('click', () => {
        const section = button.dataset.section;
        if (section === 'evaluation') {
            showEvaluation();
            return;
        }
        if (section === 'replayPanel' && mode !== 'replay') modeSwitch('replay');
        $(section).scrollIntoView({ block: 'start', behavior: 'smooth' });
    });
}

async function init() {
    // Stop with an actionable message if the new layout stylesheet did not load.
    const styleVersion = getComputedStyle(document.documentElement)
        .getPropertyValue('--kelmarsh-visual-build').trim();
    if (styleVersion !== '7') {
        message('blockerText', 'Visual stylesheet missing. Restart the server and reload the page.');
        throw Error('Visual stylesheet missing — expected visual build 7');
    }
    const status = await api('status');
    if (!status.ready) {
        message('status', 'Not yet measured — data setup required');
        message('blockerText', status.reason);
        return;
    }
    isReady = true;
    message('status', 'Public historical sample');
    if (status.review_limitations) {
        $('status').title = status.review_limitations;
    }
    $('timeSlider').disabled = false;
    let geometry;
    try {
        geometry = await api('geometry');
    } catch (error) {
        message('blockerText', error.message);
        throw error;
    }
    geometryById = new Map(geometry.turbines.map(p => [p.turbine, p]));
    drawFarmMap();
    const terrainLabel = geometry.terrain
        ? geometry.terrain.source + ' · ' + (geometry.terrain.x.length === 501 ? 'full measured tile, reduced display mesh' : 'local measured display mesh') + ' · illustrative field texture'
        : 'Publisher turbine elevations · flat reference ground · vertical datum unconfirmed';
    message('terrainLabel', terrainLabel);
    if (geometry.aerial_warning) message('terrainLabel', terrainLabel + ' · aerial image rejected: ' + geometry.aerial_warning);
    $('viewport').addEventListener('aerial-state', event => {
        if (event.detail.loaded) {
            message('terrainLabel', terrainLabel.replace('illustrative field texture', 'aerial imagery: ' + event.detail.source + ' · ' + event.detail.licence));
            message('representationLabel', event.detail.source + ' · ' + event.detail.licence + ' · reprojected to measured terrain · distant scenery and wakes illustrative');
        } else message('terrainLabel', terrainLabel + ' · aerial image unavailable; illustrative fallback');
    });

    try {
        const { createScene } = await import('./scene.js?v=public-2');
        scene = createScene($('viewport'), geometry, select);
        refreshSolarClock(true);
        engineeringUI?.applyWeather(true);
        $('blocker').hidden = true;
        $('viewTools').hidden = false;
        scene.onTourChange(enabled => $('tourView').setAttribute('aria-pressed', String(enabled)));
        chooseView('overview');
    }
    catch (e) {
        message('blockerText', '3D unavailable on this device. Use the turbine map, inspector and charts below.');
        $('viewTools').hidden=false; $('viewport').classList.add('map-fallback');
    }
    const noon = published.data.rows.find(r=>r.timestamp.slice(11,16)==='12:00' && finite(r.power));
    jump(noon?.timestamp || published.data.rows[0].timestamp);
    loadCases();
}
// Keep actual Kelmarsh time separate from the historical measurements being inspected.
let historicalSun = true;
let lastSolarUpdate = '';
let lastSolarResult = null;
const farmFormatter = new Intl.DateTimeFormat('en-GB', {timeZone:'Europe/London',
    weekday:'short', day:'2-digit', month:'short', year:'numeric', hour:'2-digit', minute:'2-digit', second:'2-digit', timeZoneName:'short'});
function refreshSolarClock(force = false) {
    const historicalStamp = mode === 'upload' ? rows[0]?.timestamp : displayedFrameTime;
    const useReplay = historicalSun && Boolean(historicalStamp);
    const date = useReplay ? new Date(historicalStamp) : new Date();
    const key = useReplay ? historicalStamp : String(Math.floor(date.getTime() / 10000));
    if (scene && (force || key !== lastSolarUpdate)) {
        lastSolarResult = scene.setSolarTime(date);
        lastSolarUpdate = key;
    }
    message('farmClock', farmFormatter.format(date));
    message('solarMode', historicalSun ? 'Replay sun' : 'Live sun');
    $('solarMode').setAttribute('aria-pressed', String(historicalSun));
    const phase = lastSolarResult?.phase || 'Solar position unavailable';
    message('solarPhase', (useReplay ? 'Replay lighting · ' : 'Kelmarsh now · ') + phase);
    if (lastSolarResult) {
        message('solarAngles', `Sun ${lastSolarResult.altitude.toFixed(1)}° elevation · ${lastSolarResult.azimuth.toFixed(1)}° true bearing`);
        $('viewport').dataset.solarPhase = phase === 'Night' ? 'night' : phase === 'Daylight' ? 'day' : 'twilight';
    }
}
$('solarMode').onclick = () => { historicalSun = !historicalSun; refreshSolarClock(true); engineeringUI?.applyWeather(); };
setInterval(refreshSolarClock, 1000);
refreshSolarClock();

// The assistant reads release evidence on the server, not invented browser values.
const conversation = [];
let assistantBusy = false;
function updateAssistantContext() {
    const stamp = mode === 'replay' ? displayedFrameTime : null;
    message('assistantContext', stamp ? `Turbine ${selected} · ${stamp.slice(0,16).replace('T',' ')} UTC (historical)`
        : `Turbine ${selected} · Project knowledge only${mode === 'upload' ? ' (uploaded readings are not sent)' : ''}`);
}
function openAssistant(open) {
    $('assistantPanel').hidden = !open;
    $('assistantLauncher').setAttribute('aria-expanded', String(open));
    if (open) { updateAssistantContext(); $('assistantInput').focus(); }
    else $('assistantLauncher').focus();
}
$('assistantLauncher').onclick = () => openAssistant($('assistantPanel').hidden);
$('assistantClose').onclick = () => openAssistant(false);
document.addEventListener('keydown', e => { if(e.key === 'Escape' && !$('assistantPanel').hidden) openAssistant(false); });
function addAssistantMessage(text, type) {
    const item = element('div', text, `assistant-message ${type}`);
    $('assistantLog').append(item);
    $('assistantLog').scrollTop = $('assistantLog').scrollHeight;
    return item;
}
async function sendAssistantQuestion(question) {
    if (assistantBusy || !question.trim()) return;
    assistantBusy = true;
    $('assistantSend').disabled = true;
    const requestTime = mode === 'replay' ? displayedFrameTime : null;
    const requestTurbine = selected;
    addAssistantMessage(question, 'question');
    const waiting = addAssistantMessage('Checking published project evidence…', 'answer');
    try {
        const request={question,turbine:requestTurbine,time:requestTime,history:conversation.slice(-4)};
        const controller = new AbortController();
        const timeout = setTimeout(() => controller.abort(), 40000);
        let data;
        try {
            data = await api('assistant', {method:'POST', headers:{'Content-Type':'application/json'},
                body:JSON.stringify(request), signal:controller.signal});
        } finally { clearTimeout(timeout); }
        if(data.action){waiting.textContent=await engineeringUI.act(data.action);return;}
        waiting.textContent = data.answer;
        if (data.sources?.length) {
            const details = element('details');
            details.append(element('summary','Project evidence'), element('p',data.sources.join(' · ')));
            waiting.append(details);
        }
        waiting.append(element('small', `${data.model} · Turbine ${requestTurbine}${requestTime ? ' · '+requestTime : ' · project context'}`));
        conversation.push({role:'user', content:question}, {role:'assistant', content:data.answer.slice(0,3000)});
        if (conversation.length > 4) conversation.splice(0, conversation.length-4);
    } catch (error) {
        waiting.textContent = error.name === 'AbortError' ? 'This request exceeded the browser time limit. Try a specific project question.' : 'Assistant unavailable: ' + error.message;
    } finally {
        assistantBusy = false;
        $('assistantSend').disabled = false;
        $('assistantLog').scrollTop = $('assistantLog').scrollHeight;
    }
}
$('assistantForm').onsubmit = event => {
    event.preventDefault();
    if (assistantBusy) return;
    const question = $('assistantInput').value.trim();
    if (question) { $('assistantInput').value = ''; sendAssistantQuestion(question); }
};
for (const chip of document.querySelectorAll('[data-question]')) chip.onclick = () => sendAssistantQuestion(chip.dataset.question);
engineeringUI=attachEngineering({api,select,inspect:()=>{chooseView('focus');$('farmWorkspace').scrollIntoView({behavior:'smooth'});},jump:t=>{if(mode!=='replay')modeSwitch('replay');if(playing)togglePlayback();jump(t);},charts:(target)=>{if(mode!=='replay')modeSwitch('replay');if(target&&[...$('target').options].some(o=>o.value===target))$('target').value=target;$('signalCharts').scrollIntoView({behavior:'smooth'});refreshHistory().catch(report);},events:()=>{$('faultCases').scrollIntoView({behavior:'smooth'});},weather:w=>scene?.setWeather(w),wake:(ct,k)=>scene?.setWakeParameters(ct,k),isLiveSun:()=>!historicalSun});
updateAssistantContext();
init().catch(report);
let globalEvents = [];
function drawGlobal() {
    const c = $('globalTrack'), w = c.clientWidth;
    if (!w)
        return;
    c.width = w * devicePixelRatio;
    c.height = 25 * devicePixelRatio;
    const ctx = c.getContext('2d');
    ctx.scale(devicePixelRatio, devicePixelRatio);
    ctx.fillStyle = '#d8e7e0';
    ctx.fillRect(0, 11, w, 3);
    for (const e of globalEvents) {
        const x = (Date.parse(e.start) - start) / (end - start) * w;
        if (x < 0 || x > w)
            continue;
        ctx.fillStyle = eventColor[e.category] || '#777';
        ctx.fillRect(x, 2, 1.5, 20);
    }
}
$('globalTrack').onclick = e => {
    if (!globalEvents.length)
        return;
    const target = start + e.offsetX / $('globalTrack').clientWidth * (end - start);
    const nearest = globalEvents.reduce((a, b) => Math.abs(Date.parse(b.start) - target) < Math.abs(Date.parse(a.start) - target) ? b : a);
    select(nearest.turbine);
    jump(nearest.start);
};
window.addEventListener('resize', drawGlobal);
api('status').then(s => {
    if (s.ready)
        return api('event-index').then(x => {
            globalEvents = x;
            drawGlobal();
        });
}).catch(report);
