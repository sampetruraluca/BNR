/**
 * app.js – BNR KRW Forecast · Frontend Logic
 * Fetch API + Plotly charts + Chat widget
 */

const API_BASE = '';  // Same origin – FastAPI servește și frontend-ul

// ═════════════════════════════════════════════════════════════════════════════
// Utilități
// ═════════════════════════════════════════════════════════════════════════════

function showToast(msg, type = 'info', durationMs = 4000) {
  const el = document.getElementById('toast');
  el.textContent = msg;
  el.className = `toast ${type}`;
  setTimeout(() => { el.className = 'toast hidden'; }, durationMs);
}

function setBtn(id, loading, label) {
  const btn = document.getElementById(id);
  if (!btn) return;
  btn.disabled = loading;
  btn.innerHTML = loading
    ? `<span class="spinner"></span>${label}`
    : btn.dataset.originalHtml || btn.innerHTML;
  if (!loading && btn.dataset.originalHtml) btn.innerHTML = btn.dataset.originalHtml;
}

function fmt(val, decimals = 4) {
  if (val === null || val === undefined || isNaN(val)) return '—';
  return Number(val).toFixed(decimals);
}

function fmtDate(iso) {
  if (!iso) return '—';
  return new Date(iso).toLocaleDateString('ro-RO', { day: '2-digit', month: '2-digit', year: 'numeric' });
}

// ─── Plotly config comun ───────────────────────────────────────────────────
const PLOTLY_LAYOUT_BASE = {
  paper_bgcolor: 'transparent',
  plot_bgcolor:  'transparent',
  font: { family: 'Inter, sans-serif', color: '#8899bb', size: 11 },
  xaxis: {
    gridcolor: 'rgba(255,255,255,0.05)',
    linecolor: 'rgba(255,255,255,0.08)',
    tickcolor: 'rgba(255,255,255,0.08)',
    color: '#8899bb',
  },
  yaxis: {
    gridcolor: 'rgba(255,255,255,0.05)',
    linecolor: 'rgba(255,255,255,0.08)',
    tickcolor: 'rgba(255,255,255,0.08)',
    color: '#8899bb',
    title: { text: 'RON / 100 KRW', font: { size: 11 } },
  },
  margin: { l: 55, r: 20, t: 30, b: 40 },
  legend: {
    bgcolor: 'rgba(15,22,41,0.8)',
    bordercolor: 'rgba(255,255,255,0.08)',
    borderwidth: 1,
    font: { color: '#f0f4ff', size: 11 },
  },
  hovermode: 'x unified',
  hoverlabel: {
    bgcolor: 'rgba(15,22,41,0.95)',
    bordercolor: 'rgba(99,179,237,0.4)',
    font: { color: '#f0f4ff', size: 12 },
  },
};

const PLOTLY_CONFIG = {
  displaylogo: false,
  responsive: true,
  modeBarButtonsToRemove: ['lasso2d', 'select2d'],
  toImageButtonOptions: { format: 'png', scale: 2 },
};

// ═════════════════════════════════════════════════════════════════════════════
// Fetch date: rates
// ═════════════════════════════════════════════════════════════════════════════

let allRates = [];

async function fetchRates() {
  try {
    const res = await fetch(`${API_BASE}/api/rates`);
    if (!res.ok) throw new Error(res.statusText);
    allRates = await res.json();

    // Stat: înregistrări
    document.getElementById('val-records').textContent = allRates.length.toLocaleString('ro-RO');

    // Stat: curs actual
    if (allRates.length > 0) {
      const last = allRates[allRates.length - 1];
      document.getElementById('val-latest').textContent = fmt(last.value, 4) + ' RON';
      document.getElementById('val-latest-date').textContent = fmtDate(last.date);
    }
  } catch (e) {
    console.warn('fetchRates error:', e);
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Fetch date: runs (metrici modele)
// ═════════════════════════════════════════════════════════════════════════════

let latestRun = null;

async function fetchRuns() {
  try {
    const res = await fetch(`${API_BASE}/api/runs?limit=1`);
    if (!res.ok) throw new Error(res.statusText);
    const runs = await res.json();
    if (!runs.length) return;
    latestRun = runs[0];

    // Stat: model câștigător
    document.getElementById('val-winner').textContent = latestRun.winner_model || '—';
    document.getElementById('val-winner-mae').textContent = latestRun.winner_mae
      ? `MAE: ${fmt(latestRun.winner_mae, 6)} RON`
      : '—';

    renderMetricsTable(latestRun);
  } catch (e) {
    console.warn('fetchRuns error:', e);
  }
}

function renderMetricsTable(run) {
  const tbody = document.getElementById('metrics-tbody');
  if (!run.results || !run.results.length) {
    tbody.innerHTML = '<tr><td colspan="5" class="loading-cell">Nu există rezultate.</td></tr>';
    return;
  }

  const sorted = [...run.results].sort((a, b) => a.mae - b.mae);
  tbody.innerHTML = sorted.map((r, i) => {
    const isWinner = r.model_name === run.winner_model;
    return `
      <tr class="${isWinner ? 'winner' : ''}">
        <td><strong>${r.model_name}</strong></td>
        <td>${fmt(r.mae, 6)}</td>
        <td>${fmt(r.rmse, 6)}</td>
        <td>${fmt(r.mape, 4)}%</td>
        <td>${isWinner
          ? '<span class="badge-winner">🏆 Câștigător</span>'
          : `<span class="badge-runner">#${i + 1}</span>`}</td>
      </tr>`;
  }).join('');
}

// ═════════════════════════════════════════════════════════════════════════════
// Fetch date: forecast
// ═════════════════════════════════════════════════════════════════════════════

let latestForecast = null;

async function fetchForecast() {
  try {
    const res = await fetch(`${API_BASE}/api/forecast/latest`);
    if (!res.ok) return;
    latestForecast = await res.json();

    // Stat: prognoză mâine
    const future = (latestForecast.forecasts || []).filter(f => f.actual_value === null);
    if (future.length > 0) {
      document.getElementById('val-forecast').textContent = fmt(future[0].predicted_value, 4) + ' RON';
      document.getElementById('val-forecast-model').textContent = latestForecast.winner_model || '—';
    }
  } catch (e) {
    console.warn('fetchForecast error:', e);
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Graficul principal: istoric + prognoze + CI
// ═════════════════════════════════════════════════════════════════════════════

function renderMainChart() {
  if (!allRates.length) return;

  // Ultimele 60 zile de curs real
  const recentRates = allRates.slice(-60);
  const realDates  = recentRates.map(r => r.date);
  const realValues = recentRates.map(r => r.value);

  const traces = [
    {
      x: realDates,
      y: realValues,
      type: 'scatter',
      mode: 'lines',
      name: 'Curs oficial BNR',
      line: { color: '#63b3ed', width: 2.5 },
      hovertemplate: '<b>%{x}</b><br>Curs: %{y:.4f} RON<extra></extra>',
    },
  ];

  // Prognoze retroactive (test set) + CI
  if (latestForecast && latestForecast.forecasts) {
    const backtest = latestForecast.forecasts.filter(f => f.actual_value !== null);
    const forward  = latestForecast.forecasts.filter(f => f.actual_value === null);

    if (backtest.length) {
      // Bandă CI test set
      traces.push({
        x: [...backtest.map(f => f.forecast_date), ...backtest.map(f => f.forecast_date).reverse()],
        y: [...backtest.map(f => f.upper_95 || f.predicted_value), ...backtest.map(f => f.lower_95 || f.predicted_value).reverse()],
        type: 'scatter', fill: 'toself', fillcolor: 'rgba(246,173,85,0.1)',
        line: { color: 'transparent' }, name: 'CI 95% (test)', showlegend: true,
        hoverinfo: 'skip',
      });
      // Linie predicție test set
      traces.push({
        x: backtest.map(f => f.forecast_date),
        y: backtest.map(f => f.predicted_value),
        type: 'scatter', mode: 'lines+markers',
        name: `Predicție ${latestForecast.winner_model || ''} (test)`,
        line: { color: '#f6ad55', width: 2, dash: 'dot' },
        marker: { size: 5, color: '#f6ad55' },
        hovertemplate: '<b>%{x}</b><br>Predicție: %{y:.4f} RON<extra></extra>',
      });
    }

    if (forward.length) {
      // Bandă CI prognozat
      traces.push({
        x: [...forward.map(f => f.forecast_date), ...forward.map(f => f.forecast_date).reverse()],
        y: [...forward.map(f => f.upper_95 || f.predicted_value), ...forward.map(f => f.lower_95 || f.predicted_value).reverse()],
        type: 'scatter', fill: 'toself', fillcolor: 'rgba(159,122,234,0.12)',
        line: { color: 'transparent' }, name: 'CI 95% (prognoză)', showlegend: true,
        hoverinfo: 'skip',
      });
      // Linie prognoză forward
      traces.push({
        x: forward.map(f => f.forecast_date),
        y: forward.map(f => f.predicted_value),
        type: 'scatter', mode: 'lines+markers',
        name: `Prognoză ${latestForecast.winner_model || ''} (viitor)`,
        line: { color: '#9f7aea', width: 2.5 },
        marker: { size: 7, color: '#9f7aea', symbol: 'diamond' },
        hovertemplate: '<b>%{x}</b><br>Prognoză: %{y:.4f} RON<extra></extra>',
      });
    }
  }

  const layout = {
    ...PLOTLY_LAYOUT_BASE,
    height: 420,
    shapes: latestForecast ? [{
      type: 'line',
      x0: allRates[allRates.length - 1]?.date,
      x1: allRates[allRates.length - 1]?.date,
      y0: 0, y1: 1, yref: 'paper',
      line: { color: 'rgba(255,255,255,0.15)', width: 1, dash: 'dash' },
    }] : [],
  };

  Plotly.newPlot('chart-main', traces, layout, PLOTLY_CONFIG);
}

// ═════════════════════════════════════════════════════════════════════════════
// Grafice diagnostice
// ═════════════════════════════════════════════════════════════════════════════

function renderDiagnosticCharts() {
  if (!latestForecast || !latestForecast.forecasts) return;

  const backtest = latestForecast.forecasts.filter(f => f.actual_value !== null);
  if (!backtest.length) return;

  const dates      = backtest.map(f => f.forecast_date);
  const actuals    = backtest.map(f => f.actual_value);
  const preds      = backtest.map(f => f.predicted_value);
  const absErrors  = actuals.map((a, i) => Math.abs(a - preds[i]));
  const residuals  = actuals.map((a, i) => a - preds[i]);

  // ── Curba erorii absolute ─────────────────────────────────────────────────
  Plotly.newPlot('chart-errors', [{
    x: dates,
    y: absErrors,
    type: 'bar',
    name: 'Eroare absolută',
    marker: {
      color: absErrors.map(e => e > 0.005 ? '#fc8181' : '#68d391'),
      opacity: 0.85,
    },
    hovertemplate: '<b>%{x}</b><br>|Eroare|: %{y:.6f} RON<extra></extra>',
  }], {
    ...PLOTLY_LAYOUT_BASE,
    height: 280,
    yaxis: { ...PLOTLY_LAYOUT_BASE.yaxis, title: { text: '|Eroare| (RON)', font: { size: 10 } } },
    showlegend: false,
  }, PLOTLY_CONFIG);

  // ── Histogramă reziduuri ─────────────────────────────────────────────────
  Plotly.newPlot('chart-residuals', [{
    x: residuals,
    type: 'histogram',
    name: 'Reziduuri',
    nbinsx: 8,
    marker: {
      color: 'rgba(99,179,237,0.7)',
      line: { color: 'rgba(99,179,237,1)', width: 1 },
    },
    hovertemplate: 'Interval: %{x:.4f}<br>Frecvență: %{y}<extra></extra>',
  }], {
    ...PLOTLY_LAYOUT_BASE,
    height: 280,
    xaxis: { ...PLOTLY_LAYOUT_BASE.xaxis, title: { text: 'Reziduuri (RON)', font: { size: 10 } } },
    yaxis: { ...PLOTLY_LAYOUT_BASE.yaxis, title: { text: 'Frecvență', font: { size: 10 } } },
    showlegend: false,
  }, PLOTLY_CONFIG);
}

// ═════════════════════════════════════════════════════════════════════════════
// Grafic comparativ: toate modelele vs real
// ═════════════════════════════════════════════════════════════════════════════

async function renderCompareChart() {
  try {
    const res = await fetch(`${API_BASE}/api/runs?limit=1`);
    if (!res.ok) return;
    const runs = await res.json();
    if (!runs.length || !runs[0].results) return;

    const runId = runs[0].id;
    const fc_res = await fetch(`${API_BASE}/api/forecast/latest`);
    if (!fc_res.ok) return;
    const fc_data = await fc_res.json();
    if (!fc_data.forecasts) return;

    // Grupăm prognozele retroactive pe model
    const byModel = {};
    fc_data.forecasts
      .filter(f => f.actual_value !== null)
      .forEach(f => {
        if (!byModel[f.model_name]) byModel[f.model_name] = [];
        byModel[f.model_name].push(f);
      });

    const MODEL_COLORS = {
      'Prophet': '#f6ad55',
      'XGBoost': '#9f7aea',
      'ARIMA':   '#68d391',
    };

    const traces = [];

    // Linie cursul real
    const firstModel = Object.values(byModel)[0];
    if (firstModel) {
      traces.push({
        x: firstModel.map(f => f.forecast_date),
        y: firstModel.map(f => f.actual_value),
        type: 'scatter', mode: 'lines+markers',
        name: 'Curs real BNR',
        line: { color: '#63b3ed', width: 2.5 },
        marker: { size: 5, color: '#63b3ed' },
        hovertemplate: '<b>%{x}</b><br>Real: %{y:.4f} RON<extra></extra>',
      });
    }

    // Câte o linie per model
    for (const [modelName, data] of Object.entries(byModel)) {
      traces.push({
        x: data.map(f => f.forecast_date),
        y: data.map(f => f.predicted_value),
        type: 'scatter', mode: 'lines+markers',
        name: modelName,
        line: { color: MODEL_COLORS[modelName] || '#aaa', width: 2, dash: 'dot' },
        marker: { size: 5, color: MODEL_COLORS[modelName] || '#aaa' },
        hovertemplate: `<b>%{x}</b><br>${modelName}: %{y:.4f} RON<extra></extra>`,
      });
    }

    Plotly.newPlot('chart-compare', traces, {
      ...PLOTLY_LAYOUT_BASE,
      height: 380,
    }, PLOTLY_CONFIG);

  } catch (e) {
    console.warn('renderCompareChart error:', e);
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Acțiuni: Scrape + Train
// ═════════════════════════════════════════════════════════════════════════════

async function doScrape() {
  const btn = document.getElementById('btn-scrape');
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>Scraping BNR...';

  try {
    const res = await fetch(`${API_BASE}/api/scrape`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ currency_code: 'KRW', start_date: '22/02/2020' }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || res.statusText);
    showToast(`✓ ${data.message}`, 'success');
    await loadAll();
  } catch (e) {
    showToast(`✗ Eroare: ${e.message}`, 'error');
  } finally {
    btn.disabled = false;
    btn.innerHTML = origHtml;
  }
}

async function doTrain() {
  const btn = document.getElementById('btn-train');
  const origHtml = btn.innerHTML;
  btn.disabled = true;
  btn.innerHTML = '<span class="spinner"></span>Antrenare în curs...';

  try {
    const res = await fetch(`${API_BASE}/api/train`, { method: 'POST' });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || res.statusText);
    showToast(`⚙ Antrenare pornită (run #${data.run_id}). Așteptați câteva minute...`, 'info', 8000);

    // Polling la 15s pentru status
    let tries = 0;
    const interval = setInterval(async () => {
      tries++;
      try {
        const rr = await fetch(`${API_BASE}/api/runs?limit=1`);
        const runs = await rr.json();
        if (runs.length && runs[0].status === 'done') {
          clearInterval(interval);
          showToast(`✓ Antrenare completă! Câștigător: ${runs[0].winner_model}`, 'success', 6000);
          await loadAll();
          btn.disabled = false;
          btn.innerHTML = origHtml;
        } else if (runs.length && runs[0].status === 'error') {
          clearInterval(interval);
          showToast(`✗ Eroare antrenare: ${runs[0].error_msg || 'necunoscută'}`, 'error', 8000);
          btn.disabled = false;
          btn.innerHTML = origHtml;
        } else if (tries > 40) {  // 10 minute maxim
          clearInterval(interval);
          btn.disabled = false;
          btn.innerHTML = origHtml;
        }
      } catch (_) {}
    }, 15000);

  } catch (e) {
    showToast(`✗ Eroare: ${e.message}`, 'error');
    btn.disabled = false;
    btn.innerHTML = origHtml;
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Load All
// ═════════════════════════════════════════════════════════════════════════════

async function loadAll() {
  await fetchRates();
  await fetchRuns();
  await fetchForecast();
  renderMainChart();
  renderDiagnosticCharts();
  await renderCompareChart();
}

// ═════════════════════════════════════════════════════════════════════════════
// Chat Widget
// ═════════════════════════════════════════════════════════════════════════════

let chatOpen = false;
let chatThinking = false;

function toggleChat() {
  chatOpen = !chatOpen;
  const panel = document.getElementById('chat-panel');
  if (chatOpen) {
    panel.classList.remove('hidden');
    document.getElementById('chat-input').focus();
  } else {
    panel.classList.add('hidden');
  }
}

function appendMsg(text, role) {
  const container = document.getElementById('chat-messages');
  const div = document.createElement('div');
  div.className = `chat-msg ${role}`;

  const bubble = document.createElement('div');
  bubble.className = 'chat-msg-bubble';
  bubble.textContent = text;
  div.appendChild(bubble);

  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
  return div;
}

function showTyping() {
  const container = document.getElementById('chat-messages');
  const div = document.createElement('div');
  div.className = 'chat-msg bot thinking';
  div.id = 'typing-indicator';
  div.innerHTML = `<div class="chat-msg-bubble"><div class="typing-dots"><span></span><span></span><span></span></div></div>`;
  container.appendChild(div);
  container.scrollTop = container.scrollHeight;
}

function hideTyping() {
  const el = document.getElementById('typing-indicator');
  if (el) el.remove();
}

function sendSuggestion(text) {
  document.getElementById('chat-input').value = text;
  // Ascunde suggestions după prima utilizare
  const sugg = document.getElementById('chat-suggestions');
  if (sugg) sugg.style.display = 'none';
  sendChat();
}

async function sendChat() {
  if (chatThinking) return;

  const input = document.getElementById('chat-input');
  const msg = input.value.trim();
  if (!msg) return;

  input.value = '';
  appendMsg(msg, 'user');
  chatThinking = true;
  document.getElementById('btn-send').disabled = true;
  document.getElementById('chat-status-label').textContent = 'Agent gândește...';

  showTyping();

  try {
    const res = await fetch(`${API_BASE}/api/chat`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: msg }),
    });

    const data = await res.json();
    hideTyping();

    if (!res.ok) {
      appendMsg(`⚠️ ${data.detail || 'Eroare server.'}`, 'bot');
    } else {
      appendMsg(data.response || '...', 'bot');
    }
  } catch (e) {
    hideTyping();
    appendMsg(`⚠️ Nu pot contacta serverul: ${e.message}`, 'bot');
  } finally {
    chatThinking = false;
    document.getElementById('btn-send').disabled = false;
    document.getElementById('chat-status-label').textContent = 'Powered by Gemini';
  }
}

// ═════════════════════════════════════════════════════════════════════════════
// Init
// ═════════════════════════════════════════════════════════════════════════════

document.addEventListener('DOMContentLoaded', () => {
  loadAll();
  // Auto-refresh la 5 minute
  setInterval(loadAll, 5 * 60 * 1000);
});
