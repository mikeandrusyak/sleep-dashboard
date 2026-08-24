/**
 * Static front-end for the Sleep Dashboard.
 *
 * Replaces the four Dash callbacks with client-side state. Every figure was
 * pre-rendered by build_static.py, so interaction is a lookup, not a request:
 *   - user toggle      → swap overview + heatmap, clear the selected night
 *   - click on a bar   → highlight it and lazy-load that night's timeline
 * Zoom, pan, hover and legend behaviour come from Plotly itself, unchanged.
 */
(function () {
  "use strict";

  const CONFIG = { displayModeBar: false, responsive: true };
  const OVERVIEW = "chart-monthly-bars";
  const HEATMAP = "chart-corr-heatmap";
  const DETAIL = "chart-nightly-detail";

  const state = { user: "mykhailo", date: null };
  const nightCache = new Map();
  let manifest = null;

  const $ = (id) => document.getElementById(id);

  /** Matches figures.empty_fig() so placeholders look identical to the Dash app. */
  function emptyFig(msg) {
    return {
      data: [],
      layout: {
        annotations: [{
          text: msg, xref: "paper", yref: "paper", x: 0.5, y: 0.5,
          showarrow: false, font: { size: 14, color: "#aaa" },
        }],
        paper_bgcolor: "rgba(0,0,0,0)",
        plot_bgcolor: "rgba(0,0,0,0)",
        xaxis: { visible: false },
        yaxis: { visible: false },
        margin: { l: 0, r: 0, t: 0, b: 0 },
      },
    };
  }

  const dayOf = (value) => String(value).slice(0, 10);

  // ── Overview ───────────────────────────────────────────────────────────────

  function renderOverview() {
    const u = manifest.users[state.user];
    const fig = u.overview;

    $("overview-title").textContent = u.title;
    $("stat-avg-duration").textContent = u.stats.avgDuration;

    Plotly.react(OVERVIEW, fig.data, fig.layout, CONFIG).then(highlightSelectedBar);
  }

  /** Dim every bar except the selected night — the Dash version rebuilt the
   *  whole figure for this; a restyle is enough and keeps the current zoom. */
  function highlightSelectedBar() {
    const dates = manifest.users[state.user].dates;
    const selected = state.date;
    Plotly.restyle(OVERVIEW, {
      "marker.opacity": [dates.map((d) => (selected === null || d === selected ? 1.0 : 0.3))],
      "marker.line.width": [dates.map((d) => (selected !== null && d === selected ? 2 : 0))],
    }, [0]);
  }

  // ── Correlation heatmap ────────────────────────────────────────────────────

  function renderHeatmap() {
    const fig = manifest.users[state.user].heatmap;
    Plotly.react(HEATMAP, fig.data, fig.layout, CONFIG);
  }

  // ── Nightly detail ─────────────────────────────────────────────────────────

  function renderNightPayload(payload) {
    $("detail-title").textContent = payload.title;
    $("night-badges").innerHTML = payload.badges;
    Plotly.react(DETAIL, payload.figure.data, payload.figure.layout, CONFIG);
  }

  function clearNight() {
    $("detail-title").textContent = "Nightly Timeline";
    $("night-badges").innerHTML = "";
    const fig = emptyFig("Click a bar above to see night details");
    Plotly.react(DETAIL, fig.data, fig.layout, CONFIG);
  }

  async function loadNight(user, date) {
    const key = user + "/" + date;
    const container = $(DETAIL);

    if (nightCache.has(key)) {
      renderNightPayload(nightCache.get(key));
      return;
    }

    container.classList.add("is-loading");
    try {
      const res = await fetch(`data/nights/${user}/${date}.json`);
      if (!res.ok) throw new Error(res.status + " " + res.statusText);
      const payload = await res.json();
      nightCache.set(key, payload);
      // Guard against a slow response arriving after the user moved on.
      if (state.user === user && state.date === date) renderNightPayload(payload);
    } catch (err) {
      console.error("Failed to load night", key, err);
      $("detail-title").textContent = "Timeline: " + date;
      $("night-badges").innerHTML = "";
      const fig = emptyFig("Could not load data for " + date);
      Plotly.react(DETAIL, fig.data, fig.layout, CONFIG);
    } finally {
      container.classList.remove("is-loading");
    }
  }

  function selectDate(date) {
    state.date = date;
    highlightSelectedBar();
    loadNight(state.user, date);
  }

  // ── User toggle ────────────────────────────────────────────────────────────

  function selectUser(user) {
    if (!manifest.users[user] || state.user === user) return;
    state.user = user;
    state.date = null;          // the Dash callback cleared the selection too
    renderOverview();
    renderHeatmap();
    clearNight();
  }

  // ── Bootstrap ──────────────────────────────────────────────────────────────

  async function init() {
    try {
      const res = await fetch("data/manifest.json");
      if (!res.ok) throw new Error(res.status + " " + res.statusText);
      manifest = await res.json();
    } catch (err) {
      console.error("Failed to load manifest", err);
      const fig = emptyFig("Could not load dashboard data");
      [OVERVIEW, HEATMAP, DETAIL].forEach((id) =>
        Plotly.react(id, fig.data, fig.layout, CONFIG));
      return;
    }

    renderOverview();
    renderHeatmap();
    clearNight();

    $(OVERVIEW).on("plotly_click", (ev) => {
      if (!ev.points || !ev.points.length) return;
      selectDate(dayOf(ev.points[0].x));
    });

    $("user-toggle").addEventListener("change", (ev) => selectUser(ev.target.value));
  }

  document.addEventListener("DOMContentLoaded", init);
})();
