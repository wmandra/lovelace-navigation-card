/*
 * Navigation Card for Home Assistant
 *
 * A top bar for wall dashboards: an optional left anchor, a centered row of
 * items, an optional right anchor (text, icon, clock or any card) and a second
 * row that drops down under the items. The second row can be any card (for
 * example a horizontal scroller) and each item can have its own. Config can
 * come from a dashboard-level template.
 *
 * https://github.com/wmandra/lovelace-navigation-card
 */

const NAV_VERSION = "0.1.0";

const NAV_DEFAULTS = {
  template: "",
  mode: "bar",
  animation_duration: 250,
  overlay: true,
  close_on_navigate: true,
  haptic: false,
  drawer_background: "",
  style: "",
};

/* ---------- state kept across views ----------
 * Home Assistant builds a new copy of the card for every view, so what must
 * survive a navigation lives here (and in sessionStorage for full reloads).
 */
const NAV_STATE = (() => {
  const state = { openKey: null, path: null, pending: null, pendingAt: 0 };
  try {
    const saved = JSON.parse(sessionStorage.getItem("navigation-card-state") || "null");
    if (saved && typeof saved === "object") {
      state.openKey = saved.openKey ?? null;
      state.path = saved.path ?? null;
    }
  } catch (err) {
    /* storage can be unavailable */
  }
  return state;
})();

function navSaveState() {
  try {
    sessionStorage.setItem(
      "navigation-card-state",
      JSON.stringify({ openKey: NAV_STATE.openKey, path: NAV_STATE.path })
    );
  } catch (err) {
    /* ignore */
  }
}

/* ---------- helpers ---------- */

/* The look of the buttons in a drawer that is a horizontal scroller, from theme variables. Each one is a
 * --navigation-card-button-* variable first, then the theme's ha-card variable, so by default the buttons
 * look like any other card. The button card inside is made clear so that only this wrapper paints. */
const NAV_BUTTON_STYLE = [
  "height: var(--navigation-card-button-height, 90px);",
  "box-sizing: border-box;",
  "overflow: hidden;",
  "border-radius: var(--navigation-card-button-radius, var(--ha-card-border-radius, 12px));",
  "background: var(--navigation-card-button-background, var(--ha-card-background, var(--card-background-color, #1c1c1c)));",
  "-webkit-backdrop-filter: var(--navigation-card-button-backdrop-filter, var(--ha-card-backdrop-filter, none));",
  "backdrop-filter: var(--navigation-card-button-backdrop-filter, var(--ha-card-backdrop-filter, none));",
  "border: var(--navigation-card-button-border, var(--ha-card-border-width, 1px) solid var(--ha-card-border-color, var(--divider-color, transparent)));",
  "box-shadow: var(--navigation-card-button-box-shadow, var(--ha-card-box-shadow, none));",
  "--ha-card-background: transparent;",
  "--ha-card-backdrop-filter: none;",
  "--ha-card-box-shadow: none;",
  "--ha-card-border-width: 0px;",
].join("\n");
const NAV_BUTTON_ACTIVE_STYLE = "background: var(--navigation-card-button-active-background, var(--navigation-card-button-background, var(--ha-card-background, var(--card-background-color, #1c1c1c))));";

/* A scroller card in a drawer gets the theme's button look unless the configuration sets its own item_style / active_item_style. */
function navDrawerCard(card) {
  if (!navIsObject(card) || card.type !== "custom:horizontal-scroller-card") return card;
  const out = { ...card };
  if (out.item_style === undefined) out.item_style = NAV_BUTTON_STYLE;
  if (out.active_item_style === undefined) out.active_item_style = NAV_BUTTON_ACTIVE_STYLE;
  return out;
}

function navDashboardSegment() {
  return location.pathname.split("/").filter(Boolean)[0] || "";
}

/* A pattern starting with "/" is a full path (or the start of one); anything
 * else is a view name compared with the part after the dashboard. */
function navMatches(pattern, pathname) {
  if (typeof pattern !== "string" || !pattern) return false;
  if (pattern.startsWith("/")) {
    const clean = pattern.replace(/\/+$/, "");
    return pathname === clean || pathname.startsWith(clean + "/");
  }
  const view = pathname.split("/").filter(Boolean)[1];
  return view === pattern;
}

function navAbsolutePath(path) {
  if (path.startsWith("/")) return path;
  return `/${navDashboardSegment()}/${path}`;
}

/* The current page's query string (for example ?kiosk), without Home Assistant's own edit flag. */
function navQuery() {
  const q = location.search.slice(1).split("&").filter((part) => part && part.split("=")[0] !== "edit").join("&");
  return q ? `?${q}` : "";
}

/* A path inside this dashboard that has no query of its own keeps the current query when you navigate to it.
   A path with its own query, and a path on another dashboard, is left as it is. */
function navKeepQuery(path) {
  const query = navQuery();
  if (!query || typeof path !== "string" || !path || path.includes("?")) return path;
  if (navAbsolutePath(path).split("/").filter(Boolean)[0] !== navDashboardSegment()) return path;
  const hash = path.indexOf("#");
  return hash < 0 ? path + query : path.slice(0, hash) + query + path.slice(hash);
}

/* The same for the navigate actions inside a card's configuration (the tiles in a drop-down and the cards in a corner). */
function navKeepQueryInConfig(value) {
  if (Array.isArray(value)) return value.map(navKeepQueryInConfig);
  if (!navIsObject(value)) return value;
  const out = {};
  for (const key of Object.keys(value)) out[key] = navKeepQueryInConfig(value[key]);
  if (out.action === "navigate" && typeof out.navigation_path === "string") out.navigation_path = navKeepQuery(out.navigation_path);
  return out;
}

/* Navigation goes through Home Assistant's own navigate action (the one every card's tap_action uses), so the
   history, the dialogs and the unsaved-changes prompt behave exactly as for any other tap. */
function navNavigate(path, from) {
  (from || window).dispatchEvent(
    new CustomEvent("hass-action", {
      bubbles: true,
      composed: true,
      detail: { config: { tap_action: { action: "navigate", navigation_path: navKeepQuery(path) } }, action: "tap" },
    })
  );
}

function navIsObject(v) {
  return v && typeof v === "object" && !Array.isArray(v);
}

/* Objects merge, everything else (arrays included) is replaced. */
function navMerge(base, over) {
  if (!navIsObject(base) || !navIsObject(over)) return over === undefined ? base : over;
  const out = { ...base };
  for (const key of Object.keys(over)) out[key] = navMerge(base[key], over[key]);
  return out;
}

function navList(value) {
  return Array.isArray(value) ? value : [value];
}

/* Conditions: state, numeric_state, screen, and/or/not, or a list (all must hold). */
function navCondition(cond, hass) {
  if (cond === undefined || cond === null) return true;
  if (Array.isArray(cond)) return cond.every((c) => navCondition(c, hass));
  if (typeof cond !== "object") return true;
  const entityState = () => {
    const s = hass && hass.states && hass.states[cond.entity];
    return s ? s.state : "unavailable";
  };
  switch (cond.condition) {
    case "state": {
      const current = entityState();
      if (cond.state !== undefined && !navList(cond.state).map(String).includes(current)) return false;
      if (cond.state_not !== undefined && navList(cond.state_not).map(String).includes(current)) return false;
      return true;
    }
    case "numeric_state": {
      const n = Number(entityState());
      if (Number.isNaN(n)) return false;
      if (cond.above !== undefined && !(n > Number(cond.above))) return false;
      if (cond.below !== undefined && !(n < Number(cond.below))) return false;
      return true;
    }
    case "screen": {
      const parts = [];
      if (cond.media_query) parts.push(cond.media_query);
      if (cond.min_width !== undefined) parts.push(`(min-width: ${cond.min_width}px)`);
      if (cond.max_width !== undefined) parts.push(`(max-width: ${cond.max_width}px)`);
      return parts.length ? window.matchMedia(parts.join(" and ")).matches : true;
    }
    case "and":
      return navList(cond.conditions || []).every((c) => navCondition(c, hass));
    case "or":
      return navList(cond.conditions || []).some((c) => navCondition(c, hass));
    case "not":
      return !navCondition(cond.conditions, hass);
    default:
      return true;
  }
}

/* Dashboard-level templates are read from the dashboard config once and cached briefly. */
const NAV_CONFIG_CACHE = new Map();

function navDashboardConfig(hass) {
  const segment = navDashboardSegment();
  const urlPath = !segment || segment === "lovelace" ? null : segment;
  const key = String(urlPath);
  const hit = NAV_CONFIG_CACHE.get(key);
  if (hit && Date.now() - hit.at < 5000) return hit.promise;
  const promise = hass.callWS({ type: "lovelace/config", url_path: urlPath });
  NAV_CONFIG_CACHE.set(key, { at: Date.now(), promise });
  promise.catch(() => NAV_CONFIG_CACHE.delete(key));
  return promise;
}

/* Items with a `type` (only `areas` exists) need the dashboard configuration. */
function navHasAreas(config) {
  return navIsObject(config) && Array.isArray(config.items) && config.items.some((item) => navIsObject(item) && item.type !== undefined);
}

/* An item with `type: areas` becomes a normal item whose second row is built from the dashboard's `area_templates`:
 * one card per area that has a `navigation_path`, in the order of the entries, from the item's `card` template. */
function navExpandAreas(config, areaTemplates, areas) {
  if (!navHasAreas(config)) return config;
  const items = config.items.map((item, index) => {
    if (!navIsObject(item) || item.type === undefined) return item;
    const label = `Item ${index + 1}`;
    if (item.type !== "areas") throw new Error(`${label}: 'type' can only be 'areas'`);
    if (item.second_row !== undefined) throw new Error(`${label}: 'type: areas' cannot be combined with 'second_row'`);
    /* Without a container the cards go in a vertical stack. */
    const rawContainer = item.container === undefined || item.container === null ? "vertical-stack" : item.container;
    const container = typeof rawContainer === "string" ? { type: rawContainer } : rawContainer;
    if (!navIsObject(container) || typeof container.type !== "string" || !container.type) {
      throw new Error(`${label}: 'container' needs a card type, for example custom:horizontal-scroller-card`);
    }
    const template = item.card;
    if (!navIsObject(template) || typeof template.type !== "string" || !template.type) {
      throw new Error(`${label}: 'card' needs a card configuration with a 'type'`);
    }
    const entries = navIsObject(areaTemplates) ? areaTemplates : {};
    const cards = [];
    const paths = [];
    for (const [id, entry] of Object.entries(entries)) {
      if (!navIsObject(entry)) continue;
      const path = entry.navigation_path;
      if (typeof path !== "string" || !path.trim()) continue;
      const registered = areas && areas[id];
      /* An area that Home Assistant does not know needs its name and icon from the entry. */
      if (!registered && !(entry.name && entry.icon)) continue;
      const name = entry.name || (registered && registered.name) || id;
      const icon = entry.icon || (registered && registered.icon);
      const injected = { area: id, name, tap_action: { action: "navigate", navigation_path: path }, scroller: { path } };
      if (icon) injected.icon = icon;
      cards.push(navMerge(injected, template));
      paths.push(path);
    }
    if (!cards.length) throw new Error(`${label}: no area in 'area_templates' has a 'navigation_path'`);
    const { type: _t, container: _c, card: _k, ...rest } = item;
    const explicit = item.active_paths === undefined ? [] : navList(item.active_paths);
    return { ...rest, active_paths: [...new Set([...explicit, ...paths])], second_row: { ...container, cards }, _areaPaths: paths };
  });
  return { ...config, items };
}

function navNormalize(config) {
  if (!navIsObject(config)) throw new Error("Invalid configuration");
  const items = config.items === undefined ? [] : config.items;
  if (!Array.isArray(items)) throw new Error("'items' must be a list");
  if (config.mode !== undefined && config.mode !== null && !["bar", "page"].includes(config.mode)) throw new Error("'mode' must be 'bar' or 'page'");
  const duration = config.animation_duration === undefined ? NAV_DEFAULTS.animation_duration : Number(config.animation_duration);
  if (Number.isNaN(duration) || duration < 0) throw new Error("'animation_duration' must be a number of milliseconds");
  for (const side of ["left", "right"]) {
    const date = config[side] && config[side].clock && config[side].clock.date;
    if (typeof date === "string" && date !== "none" && !NAV_DATE_PRESETS[date]) {
      throw new Error(`'${side}.clock.date' must be ${Object.keys(NAV_DATE_PRESETS).concat("none", "false").join(", ")} or Intl options`);
    }
  }
  const normalized = items.map((item, index) => {
    if (!navIsObject(item)) throw new Error(`Item ${index + 1} must be a mapping`);
    const out = { ...item };
    out._variants = [];
    const sr = item.second_row;
    if (sr) {
      const entries = Array.isArray(sr) ? sr : navIsObject(sr) && sr.card && !sr.type ? [sr] : [{ card: sr }];
      out._variants = entries.map((entry, i) => {
        const card = navIsObject(entry) && entry.card && !entry.type ? entry.card : entry;
        if (!navIsObject(card) || !card.type) throw new Error(`Second row ${i + 1} of item ${index + 1} needs a card with a 'type'`);
        return { card, paths: entry.paths, drawer_background: entry.drawer_background };
      });
    }
    return out;
  });
  return {
    ...config,
    items: normalized,
    mode: config.mode === "page" ? "page" : "bar",
    animation_duration: duration,
    overlay: config.overlay === undefined ? NAV_DEFAULTS.overlay : !!config.overlay,
    close_on_navigate: config.close_on_navigate === undefined ? NAV_DEFAULTS.close_on_navigate : !!config.close_on_navigate,
    haptic: config.haptic === undefined ? NAV_DEFAULTS.haptic : !!config.haptic,
  };
}

/* ---------- the card ---------- */

const NAV_DATE_PRESETS = {
  full: { weekday: "long", month: "long", day: "numeric" },
  medium: { weekday: "short", month: "short", day: "numeric" },
  month_day: { month: "long", day: "numeric" },
  short: { month: "numeric", day: "numeric" },
  day: { weekday: "long" },
};

/* clock.date: a preset name, Intl options, or false / "none" to hide. Undefined is the "full" preset. */
function navDateOptions(date) {
  if (date === undefined || date === null) return NAV_DATE_PRESETS.full;
  if (date === false || date === "none") return null;
  if (typeof date === "string") return NAV_DATE_PRESETS[date] || NAV_DATE_PRESETS.full;
  return navIsObject(date) ? date : NAV_DATE_PRESETS.full;
}

class NavigationCard extends HTMLElement {
  static get state() {
    return NAV_STATE;
  }

  static clearTemplateCache() {
    NAV_CONFIG_CACHE.clear();
  }

  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._raw = null;
    this._config = null;
    this._hass = null;
    this._built = false;
    this._decided = false;
    this._resolving = false;
    this._openKey = null;
    this._panes = new Map();
    this._anchorCards = [];
    this._pageCards = [];
    this._path = null;
    this._clockTimer = null;
    this._onLocation = () => this._locationChanged();
    this._onResize = () => {
      this._applyVisible();
      this._update();
    };
  }

  static getConfigElement() {
    return document.createElement("navigation-card-editor");
  }

  /* The picker previews the card with this. The items have no paths, so nothing in the preview goes anywhere. */
  static getStubConfig() {
    return {
      items: [
        { name: "Home", icon: "mdi:home" },
        { name: "More", second_row: { type: "markdown", content: "Second row" } },
      ],
    };
  }

  setConfig(config) {
    if (!navIsObject(config)) throw new Error("Invalid configuration");
    this._raw = config;
    this._config = null;
    this._error = null;
    this._built = false;
    this._panes.clear();
    this._anchorCards = [];
    this._pageCards = [];
    this._openKey = null;
    this._async = !!config.template || navHasAreas(config);
    if (!this._async) {
      this._config = navNormalize(config);
      this._maybeBuild();
    } else if (this._hass) {
      this._resolve();
    } else {
      this._renderStatus("");
    }
  }

  set hass(hass) {
    this._hass = hass;
    this._applyVisible();
    if (this._raw && this._async && !this._config && !this._resolving && !this._error) this._resolve();
    if (this._config && !this._built) this._maybeBuild();
    if (this._built) {
      this._update();
      this._panes.forEach((p) => {
        if (p.card) p.card.hass = hass;
      });
      this._anchorCards.forEach((c) => (c.hass = hass));
      this._pageCards.forEach((c) => (c.hass = hass));
    }
  }

  getCardSize() {
    return 2;
  }

  getGridOptions() {
    return { columns: "full", min_columns: 6, rows: "auto" };
  }

  connectedCallback() {
    window.addEventListener("location-changed", this._onLocation);
    window.addEventListener("popstate", this._onLocation);
    window.addEventListener("resize", this._onResize);
    if (this._built && this._config.mode !== "page") this._tickClock();
  }

  disconnectedCallback() {
    window.removeEventListener("location-changed", this._onLocation);
    window.removeEventListener("popstate", this._onLocation);
    window.removeEventListener("resize", this._onResize);
    clearTimeout(this._clockTimer);
  }

  /* ----- configuration from a dashboard template ----- */

  async _resolve() {
    this._resolving = true;
    const name = this._raw.template;
    try {
      const dashboard = await navDashboardConfig(this._hass);
      let merged = this._raw;
      if (name) {
        const templates = (dashboard && dashboard.navigation_templates) || {};
        const template = templates[name];
        if (!template) throw new Error(`Template '${name}' not found under 'navigation_templates' in this dashboard`);
        const { template: _unused, ...overrides } = this._raw;
        merged = navMerge(template, overrides);
      }
      merged = navExpandAreas(merged, dashboard && dashboard.area_templates, this._hass.areas);
      this._config = navNormalize(merged);
      this._error = null;
    } catch (err) {
      this._error = err && err.message ? err.message : String(err);
    }
    this._resolving = false;
    if (this._error) this._renderStatus(this._error, true);
    else this._maybeBuild();
  }

  /* Replace only our own nodes, so styles injected by card-mod (or anything else) survive a rebuild.
   * Ours go first, so card-mod rules placed after them win. */
  _setContent(html) {
    const root = this.shadowRoot;
    root.querySelectorAll("[data-nav]").forEach((n) => n.remove());
    const tpl = document.createElement("template");
    tpl.innerHTML = html;
    const nodes = [...tpl.content.children];
    nodes.forEach((n) => n.setAttribute("data-nav", ""));
    root.prepend(...nodes);
  }

  _renderStatus(message, isError) {
    this._setContent(`<style>.status{padding:8px 16px;font-size:13px;color:${isError ? "var(--error-color,#db4437)" : "inherit"}}</style><div class="status">${message ? "Navigation card: " + message : ""}</div>`);
  }

  /* ----- building ----- */

  _maybeBuild() {
    if (!this._config || !this._hass || this._built) return;
    this._build();
    this._applyVisible();
  }

  /* `visible`: a condition for the whole card (for example screen width), also from a template. A hidden
     card takes no room. */
  _applyVisible() {
    const shown = !this._config || navCondition(this._config.visible, this._hass);
    this.style.display = shown ? "" : "none";
  }

  /* mode: page. No top row and no drop-down: the cards of each item sit in the page, one under the other. The
     cards of an `areas` item in a vertical stack are laid out here, each one in a box that navigates to its
     path (a tap on something with its own action does that action instead). */
  _buildPage() {
    const cfg = this._config;
    this._built = true;
    this._setContent(`
      <style>
        :host { display: block; }
        .page { display: flex; flex-direction: column; gap: var(--navigation-card-page-gap, 8px); }
        .tile.link { cursor: pointer; border-radius: var(--navigation-card-tile-radius, var(--ha-card-border-radius, 12px)); }
        .tile.link:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
      </style>
      <div class="page"></div>`);
    const page = this.shadowRoot.querySelector(".page");
    cfg.items.forEach((item) => {
      if (!navCondition(item.visible, this._hass)) return;
      const variant = this._pickVariant(item);
      if (variant < 0) return;
      const card = item._variants[variant].card;
      if (item._areaPaths && card.type === "vertical-stack" && Array.isArray(card.cards)) {
        card.cards.forEach((c, i) => this._addTile(page, c, item._areaPaths[i]));
      } else {
        this._addTile(page, card, null);
      }
    });
  }

  _addTile(page, config, path) {
    /* The tile itself navigates (and gives the haptic tick), so the navigate action added to the area card would
       only make its name a separate tap target. A tap_action the template sets for itself is kept. */
    const ta = config.tap_action;
    if (path && ta && ta.action === "navigate" && ta.navigation_path === path) {
      const { tap_action: _t, ...rest } = config;
      config = rest;
    }
    const tile = document.createElement("div");
    tile.className = "tile";
    if (path) {
      tile.classList.add("link");
      tile.tabIndex = 0;
      tile.setAttribute("role", "link");
      tile.addEventListener("click", (ev) => this._tileTap(ev, path));
      tile.addEventListener("keydown", (ev) => {
        if (ev.target === tile && (ev.key === "Enter" || ev.key === " ")) {
          ev.preventDefault();
          navNavigate(navAbsolutePath(path), tile);
        }
      });
    }
    page.appendChild(tile);
    this._createCard(config).then((card) => {
      card.hass = this._hass;
      this._pageCards.push(card);
      tile.appendChild(card);
    });
  }

  /* With `haptic: true`, a tap the card handles itself gives the phone a light tick: Home Assistant's "haptic" event
     on the window, which the Companion app turns into a vibration. */
  _haptic() {
    if (this._config && this._config.haptic) window.dispatchEvent(new CustomEvent("haptic", { detail: "selection", bubbles: true, composed: true }));
  }

  _tileTap(ev, path) {
    if (ev.composedPath().some((el) => el.classList && el.classList.contains("tappable"))) return;
    this._haptic();
    navNavigate(navAbsolutePath(path), ev.currentTarget);
  }

  _build() {
    const cfg = this._config;
    if (cfg.mode === "page") return this._buildPage();
    this._built = true;
    this.style.setProperty("--nav-dur", `${cfg.animation_duration}ms`);
    this._setContent(`
      <style>
        :host {
          display: block;
          position: relative;
          z-index: var(--navigation-card-z-index, 5);
          font-family: var(--navigation-card-font-family), system-ui, -apple-system, "Segoe UI", sans-serif;
          color: var(--navigation-card-text-color, var(--primary-text-color));
        }
        .bar {
          position: relative;
          display: grid;
          grid-template-columns: var(--nav-side, auto) minmax(0, 1fr) var(--nav-side, auto);
          grid-template-rows: auto auto;
          align-items: stretch;
          padding: 0;
          background: var(--navigation-card-background, transparent);
          -webkit-backdrop-filter: var(--navigation-card-backdrop-filter, none);
          backdrop-filter: var(--navigation-card-backdrop-filter, none);
        }
        .anchor { grid-row: 1; box-sizing: border-box; display: flex; flex-direction: column; justify-content: center; min-width: 0; padding-top: var(--nav-pt, 0px); padding-bottom: var(--nav-pb, 0px); }
        .anchor.left { justify-content: flex-end; padding-bottom: max(8px, calc(var(--nav-pb, 0px) + var(--nav-dateh, 0px))); }
        .anchor.left { grid-column: 1; padding-left: var(--nav-pl, 16px); align-items: flex-start; }
        .anchor.right { grid-column: 3; padding-right: var(--nav-pr, 16px); align-items: flex-end; }
        .anchor-text { width: max-content; max-width: 100%; }
        .anchor[hidden] { display: none; }
        .anchor.tappable { cursor: pointer; -webkit-tap-highlight-color: transparent; }
        .anchor-text { font-size: var(--navigation-card-anchor-font-size, 28px); font-weight: var(--navigation-card-anchor-font-weight, 300); display: flex; align-items: center; gap: 8px; }
        .clock, .probe-clock {
          font-family: var(--navigation-card-clock-font-family, var(--navigation-card-font-family)), system-ui, -apple-system, "Segoe UI", sans-serif;
          font-size: var(--navigation-card-clock-size, 60px);
          font-weight: var(--navigation-card-clock-weight, 200);
          line-height: var(--navigation-card-clock-line-height, 1.1);
          letter-spacing: var(--navigation-card-clock-letter-spacing, -1.5px);
          text-align: var(--navigation-card-clock-align, right);
        }
        .date {
          text-align: var(--navigation-card-clock-align, right);
          font-size: var(--navigation-card-date-size, 15px);
          font-weight: var(--navigation-card-date-weight, 200);
          line-height: 1.3;
          margin-top: 4px;
          /* The date sits under the bar line and sizes itself: it never widens the corner, and it never takes taps from the row. */
          white-space: nowrap; width: max-content; pointer-events: none;
        }
        .clock { white-space: nowrap; align-self: stretch; }
        .date { align-self: flex-end; }
        .middle { display: contents; }
        .top { grid-column: 2; grid-row: 1; display: flex; justify-content: center; align-items: stretch; gap: var(--nav-igap, 8px); min-width: 0; overflow: hidden; }
        .item {
          appearance: none; -webkit-appearance: none; background: none; border: 0; color: inherit; font: inherit;
          font-size: var(--nav-fs, var(--navigation-card-item-font-size, 20px));
          font-weight: var(--navigation-card-item-font-weight, 400);
          padding: var(--nav-pt, 0px) var(--nav-ip, 20px) max(8px, calc(var(--nav-pb, 0px) + var(--nav-dateh, 0px)));
          flex: 0 0 auto; white-space: nowrap; cursor: pointer; display: flex; align-items: flex-end; justify-content: center;
          opacity: var(--navigation-card-item-opacity, 0.75); -webkit-tap-highlight-color: transparent;
        }
        .item[hidden] { display: none; }
        .item-inner { position: relative; display: inline-flex; align-items: center; gap: 6px; padding: 8px 0; margin-bottom: -8px; }
        .item.active, .item.selected { opacity: 1; }
        .item.active .item-inner::after, .item.selected .item-inner::after {
          content: ""; position: absolute; left: 0; right: 0; bottom: 0; height: 2px; border-radius: 1px;
          background: var(--navigation-card-selected-color, var(--accent-color, var(--primary-color)));
        }
        .item.active .item-inner::after { background: var(--navigation-card-active-color, var(--primary-color)); }
        .probe { position: absolute; visibility: hidden; pointer-events: none; width: var(--navigation-card-item-min-font-size, 16px);
          padding: var(--navigation-card-padding, 0 16px); font-size: var(--navigation-card-item-font-size, 20px);
          column-gap: var(--navigation-card-item-gap, 48px); row-gap: var(--navigation-card-item-dead-zone, 8px); }
        .probe-clock { position: absolute; visibility: hidden; pointer-events: none; }
        .dot { position: absolute; top: 4px; right: -2px; width: 8px; height: 8px; border-radius: 50%; background: var(--dot-color, #f59e0b); }
        .dot[hidden] { display: none; }
        .drawer {
          display: grid; grid-template-columns: minmax(0, 1fr); grid-template-rows: 0fr;
          transition: grid-template-rows var(--nav-dur) ease;
          background: var(--navigation-card-drawer-background, transparent);
        }
        .drawer { grid-column: 2; grid-row: 2; }
        .overlay .drawer { position: absolute; top: 100%; left: var(--nav-side, 0px); right: var(--nav-side, 0px); }
        .drawer.open { grid-template-rows: 1fr; }
        .no-anim .drawer, .no-anim .pane { transition: none; }
        .drawer-inner { min-height: 0; min-width: 0; overflow: hidden; }
        .panes { display: grid; grid-template-columns: minmax(0, 1fr); }
        /* No opacity on the drawer or the panes: anything with opacity below 1 becomes a "backdrop root",
           and buttons inside it cannot blur the page behind them until the animation ends. */
        .pane { grid-area: 1 / 1; min-width: 0; visibility: hidden; pointer-events: none; }
        .pane.active { visibility: visible; pointer-events: auto; }
        .pane[hidden] { display: none; }
      </style>
      ${cfg.style ? `<style class="user-style">${String(cfg.style).replace(/<\/style/gi, "")}</style>` : ""}
      <div class="bar ${cfg.overlay ? "overlay" : ""}">
        <div class="anchor left" part="left"></div>
        <div class="middle">
          <nav class="top" part="top"></nav>
          <div class="drawer" part="drawer"><div class="drawer-inner"><div class="panes"></div></div></div>
        </div>
        <div class="anchor right" part="right"></div>
        <div class="probe"></div><div class="probe-clock">00:00</div>
      </div>`);
    const root = this.shadowRoot;
    this._barEl = root.querySelector(".bar");
    this._probe = root.querySelector(".probe");
    this._probeClock = root.querySelector(".probe-clock");
    this._top = root.querySelector(".top");
    this._drawer = root.querySelector(".drawer");
    this._panesEl = root.querySelector(".panes");
    this._drawer.inert = true;

    this._buildAnchor(root.querySelector(".left"), cfg.left, "left");
    this._buildAnchor(root.querySelector(".right"), cfg.right, "right");

    this._itemEls = cfg.items.map((item, index) => {
      const btn = document.createElement("button");
      btn.className = "item";
      btn.type = "button";
      const inner = document.createElement("span");
      inner.className = "item-inner";
      btn.appendChild(inner);
      if (item.icon) {
        const icon = document.createElement("ha-icon");
        icon.setAttribute("icon", item.icon);
        inner.appendChild(icon);
      }
      if (item.name !== undefined) {
        const label = document.createElement("span");
        label.textContent = item.name;
        inner.appendChild(label);
      }
      const dot = document.createElement("span");
      dot.className = "dot";
      dot.hidden = true;
      if (item.indicator && item.indicator.color) dot.style.setProperty("--dot-color", item.indicator.color);
      inner.appendChild(dot);
      btn.addEventListener("click", () => this._tap(item, index));
      this._top.appendChild(btn);
      return { btn, dot, item };
    });

    if (!this._decided) {
      this._decided = true;
      this._decideInitial();
    }
    this._path = this._path || location.pathname;
    this._update();
    this._tickClock();
    if (window.ResizeObserver) {
      this._ro = new ResizeObserver(() => {
        const w = this._barEl.clientWidth;
        if (w !== this._lastW) this._fit();
      });
      this._ro.observe(this._barEl);
    }
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(() => this._fit());
  }

  /* ----- sizing: corners, hit boxes, shrink-to-fit ----- */

  _fit() {
    if (!this._built || this._config.mode === "page") return;
    const bar = this._barEl;
    const width = bar.clientWidth;
    this._lastW = width;
    if (!width) return;
    const px = (v) => parseFloat(v) || 0;
    const cs = getComputedStyle(this._probe);
    const pt = px(cs.paddingTop), pr = px(cs.paddingRight), pb = px(cs.paddingBottom), pl = px(cs.paddingLeft);
    const gap = px(cs.columnGap), dead = px(cs.rowGap), fs = px(cs.fontSize);
    const minFs = Math.min(fs, px(cs.width));
    const set = (k, v) => bar.style.setProperty(k, v);
    set("--nav-pt", pt + "px"); set("--nav-pb", pb + "px"); set("--nav-pl", pl + "px"); set("--nav-pr", pr + "px");
    // Both corners get the width of the clock face (or of the widest other content) plus padding.
    set("--nav-side", "max-content");
    let content = 0;
    const clockAnchor = this.shadowRoot.querySelector(".clock") ? this.shadowRoot.querySelector(".right") : null;
    if (clockAnchor && !clockAnchor.hidden) content = this._probeClock.offsetWidth;
    for (const side of ["left", "right"]) {
      const el = this.shadowRoot.querySelector("." + side);
      if (!el._def || el.hidden || el.querySelector(":scope > .clock")) continue;
      const child = el.firstElementChild;
      if (child) content = Math.max(content, child.offsetWidth);
    }
    set("--nav-side", Math.ceil(content + Math.max(pl, pr)) + "px");
    const dateEl = this.shadowRoot.querySelector(".date");
    set("--nav-dateh", (dateEl && !dateEl.hidden ? dateEl.offsetHeight + px(getComputedStyle(dateEl).marginTop) : 0) + "px");
    // The row: hit boxes meet in the middle of each gap, minus the dead zone.
    const items = this._itemEls.map((e) => e.btn).filter((b) => !b.hidden);
    const avail = this.shadowRoot.querySelector(".top").clientWidth;
    const floor = Math.min(gap, dead + 8);
    let g = gap, f = fs;
    const apply = () => {
      set("--nav-igap", Math.min(dead, g) + "px");
      set("--nav-ip", Math.max(0, (g - dead) / 2) + "px");
      set("--nav-fs", f + "px");
    };
    const total = () => items.reduce((n, b) => n + b.offsetWidth, 0) + Math.max(0, items.length - 1) * Math.min(dead, g);
    apply();
    let guard = 200;
    while (items.length && total() > avail + 0.5 && guard-- > 0) {
      if (g > floor) g = Math.max(floor, g - 2);
      else if (f > minFs) f = Math.max(minFs, f - 1);
      else break;
      apply();
    }
  }

  _buildAnchor(el, def, side) {
    if (!def || typeof def !== "object") {
      el.hidden = true;
      return;
    }
    el._def = def;
    const content = def.content || (side === "right" ? "clock" : "text");
    if (content === "card") {
      if (!def.card) throw new Error(`'${side}' with content: card needs a 'card'`);
      this._createCard(def.card).then((card) => {
        card.hass = this._hass;
        this._anchorCards.push(card);
        el.appendChild(card);
      });
      return;
    }
    el.classList.add("tappable");
    if (content === "clock") {
      el.innerHTML = '<div class="clock"></div><div class="date"></div>';
    } else {
      const text = document.createElement("div");
      text.className = "anchor-text";
      if (def.icon) {
        const icon = document.createElement("ha-icon");
        icon.setAttribute("icon", def.icon);
        text.appendChild(icon);
      }
      if (def.name) {
        const span = document.createElement("span");
        span.textContent = def.name;
        text.appendChild(span);
      }
      el.appendChild(text);
    }
    el.addEventListener("click", () => this._tap(def, null));
  }

  async _createCard(config) {
    const helpers = await window.loadCardHelpers();
    return helpers.createCardElement(navKeepQueryInConfig(config));
  }

  /* ----- first display after arriving from a page with an open row ----- */

  _decideInitial() {
    const cur = location.pathname;
    let key = null;
    if (NAV_STATE.pending != null && Date.now() - NAV_STATE.pendingAt < 3000) key = NAV_STATE.pending;
    else if (NAV_STATE.openKey != null && NAV_STATE.path !== cur) key = NAV_STATE.openKey;
    NAV_STATE.pending = null;
    NAV_STATE.openKey = null;
    NAV_STATE.path = cur;
    navSaveState();
    this._path = cur;
    const item = key != null ? this._config.items[key] : null;
    if (item && item._variants.length) {
      this._open(key, true);
      requestAnimationFrame(() => requestAnimationFrame(() => this._close()));
    }
  }

  /* ----- the drop-down ----- */

  _pickVariant(item) {
    const cur = location.pathname;
    let fallback = -1;
    for (let i = 0; i < item._variants.length; i++) {
      const v = item._variants[i];
      if (v.paths === undefined) {
        if (fallback < 0) fallback = i;
      } else if (navList(v.paths).some((p) => navMatches(p, cur))) {
        return i;
      }
    }
    return fallback;
  }

  _ensurePane(index, variant) {
    const key = `${index}:${variant}`;
    let pane = this._panes.get(key);
    if (pane) return pane;
    const el = document.createElement("div");
    el.className = "pane";
    el.hidden = true;
    pane = { key, el, card: null };
    this._panes.set(key, pane);
    this._panesEl.appendChild(el);
    this._createCard(navDrawerCard(this._config.items[index]._variants[variant].card)).then((card) => {
      card.hass = this._hass;
      pane.card = card;
      el.appendChild(card);
    });
    return pane;
  }

  _showPane(pane, instant) {
    this._panes.forEach((p) => {
      if (p !== pane && p.el.classList.contains("active")) {
        p.el.classList.remove("active");
        clearTimeout(p.hideTimer);
        const hide = () => {
          if (!p.el.classList.contains("active")) p.el.hidden = true;
        };
        if (instant) hide();
        else p.hideTimer = setTimeout(hide, this._config.animation_duration + 20);
      }
    });
    clearTimeout(pane.hideTimer);
    pane.el.hidden = false;
    if (instant) pane.el.classList.add("active");
    else {
      void pane.el.offsetHeight;
      pane.el.classList.add("active");
    }
  }

  _open(index, instant) {
    const item = this._config.items[index];
    const variant = this._pickVariant(item);
    if (variant < 0) return;
    const wasOpen = this._openKey !== null;
    if (instant) this._barEl.classList.add("no-anim");
    this._openKey = index;
    NAV_STATE.openKey = index;
    NAV_STATE.path = location.pathname;
    navSaveState();
    const pane = this._ensurePane(index, variant);
    this._applyDrawerBackground(item, item._variants[variant]);
    this._showPane(pane, instant || !wasOpen);
    this._drawer.inert = false;
    this._drawer.classList.add("open");
    if (instant) {
      void this._drawer.offsetHeight;
      this._barEl.classList.remove("no-anim");
    }
    this._update();
  }

  /* The drawer's background: the second row's own, else the item's, else the card's, else the theme's
     --navigation-card-drawer-background (transparent by default). */
  _applyDrawerBackground(item, variant) {
    const bg = [variant && variant.drawer_background, item && item.drawer_background, this._config.drawer_background].find((v) => typeof v === "string" && v.trim() !== "");
    if (bg) this._drawer.style.setProperty("--navigation-card-drawer-background", bg);
    else this._drawer.style.removeProperty("--navigation-card-drawer-background");
  }

  _close() {
    if (this._openKey === null) return;
    this._openKey = null;
    NAV_STATE.openKey = null;
    navSaveState();
    this._drawer.classList.remove("open");
    this._drawer.inert = true;
    this._update();
  }

  /* ----- interaction ----- */

  _tap(def, index) {
    if (!(def.tap_action && def.tap_action.action === "none")) this._haptic();
    if (index !== null && def._variants && def._variants.length) {
      if (this._openKey === index) this._close();
      else this._open(index, false);
      return;
    }
    const action = def.tap_action;
    if (action && action.action && action.action !== "navigate") {
      if (action.action === "none") return;
      if (action.action === "url") {
        window.open(action.url_path, action.new_tab === false ? "_self" : "_blank");
      } else {
        this.dispatchEvent(
          new CustomEvent("hass-action", {
            bubbles: true,
            composed: true,
            detail: { config: { entity: def.entity, ...def, tap_action: action }, action: "tap" },
          })
        );
      }
      return;
    }
    const target = (action && action.navigation_path) || def.path;
    if (!target) return;
    const abs = navAbsolutePath(target);
    if (abs === location.pathname) this._close();
    else navNavigate(abs, this);
  }

  _locationChanged() {
    const cur = location.pathname;
    if (cur === this._path) return;
    this._path = cur;
    if (this._openKey !== null && this._config && this._config.close_on_navigate) {
      if (NAV_STATE.openKey === this._openKey) {
        NAV_STATE.pending = this._openKey;
        NAV_STATE.pendingAt = Date.now();
      }
      this._close();
    }
    NAV_STATE.path = cur;
    navSaveState();
    this._update();
  }

  /* ----- keeping the display current ----- */

  _update() {
    if (!this._built || this._config.mode === "page") return;
    const hass = this._hass;
    const cur = location.pathname;
    for (const side of ["left", "right"]) {
      const el = this.shadowRoot.querySelector("." + side);
      if (el._def) el.hidden = !navCondition(el._def.visible, hass);
    }
    this._itemEls.forEach(({ btn, dot, item }, index) => {
      btn.hidden = !navCondition(item.visible, hass);
      const patterns = [...(item.active_paths ? navList(item.active_paths) : []), ...(item.path ? [item.path] : [])];
      btn.classList.toggle("active", patterns.some((p) => navMatches(p, cur)));
      btn.classList.toggle("selected", this._openKey === index);
      dot.hidden = !(item.indicator && navCondition(item.indicator.conditions, hass));
    });
    this._renderClock();
    this._fit();
  }

  _renderClock() {
    const el = this.shadowRoot.querySelector(".clock");
    if (!el) return;
    const right = this.shadowRoot.querySelector(".right")._def || {};
    const locale = (this._hass && ((this._hass.locale && this._hass.locale.language) || this._hass.language)) || undefined;
    const now = new Date();
    const clock = right.clock || {};
    const time = new Intl.DateTimeFormat(locale, {
      hour: clock.hour12 ? "numeric" : "2-digit",
      minute: "2-digit",
      hourCycle: clock.hour12 ? "h12" : "h23",
    }).format(now);
    el.textContent = time;
    const dateEl = this.shadowRoot.querySelector(".date");
    const options = navDateOptions(clock.date);
    const wasHidden = dateEl.hidden;
    if (!options) {
      dateEl.hidden = true;
    } else {
      dateEl.hidden = false;
      dateEl.textContent = new Intl.DateTimeFormat(locale, options).format(now);
    }
    if (this._barEl && this._lastW && (wasHidden !== dateEl.hidden || !dateEl.hidden)) this._fit();
  }

  _tickClock() {
    clearTimeout(this._clockTimer);
    if (!this.shadowRoot.querySelector(".clock")) return;
    this._renderClock();
    const now = new Date();
    this._clockTimer = setTimeout(() => this._tickClock(), (60 - now.getSeconds()) * 1000 - now.getMilliseconds() + 50);
  }
}

if (!customElements.get("navigation-card")) customElements.define("navigation-card", NavigationCard);

/* ---------- editor ---------- */

const NAV_LABELS = {
  template: "Template",
  mode: "Mode",
  animation_duration: "Animation time (ms)",
  overlay: "Drop-down overlays the page",
  close_on_navigate: "Close the drop-down after navigating",
  haptic: "Haptic feedback on taps",
  drawer_background: "Background of the drop-down",
  style: "Extra CSS",
};

/* What the YAML box edits; the form has the rest. */
const NAV_YAML_KEYS = ["items", "left", "right", "visible"];

const NAV_HELPERS = {
  template: "Name under navigation_templates in the dashboard. Settings below override the template.",
  mode: "Bar is the navigation bar. Page shows the cards of the items in the page itself, with no bar and no drop-downs (for a phone's rooms page).",
  overlay: "Off pushes the content below down instead.",
  close_on_navigate: "The new page shows the row open and slides it closed.",
  haptic: "A light tick on the phone when an item or a tile is tapped (the Home Assistant app turns it into a vibration).",
  style: "CSS added inside the card, for example :host { --navigation-card-font-family: Urbanist; }. Put it in a template and every view that uses the template gets it.",
  drawer_background: "Any CSS background, for example linear-gradient(to bottom, rgba(0, 0, 0, 0.7), rgba(0, 0, 0, 0)) to keep the row readable over a picture. An item or a second row can set its own in YAML.",
};

class NavigationCardEditor extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = { type: "custom:navigation-card" };
    this._hass = null;
    this._built = false;
    this._lastJson = null;
  }

  setConfig(config) {
    this._config = config || { type: "custom:navigation-card" };
    if (!this._built) this._build();
    this._refresh();
  }

  set hass(hass) {
    this._hass = hass;
    if (this._form) this._form.hass = hass;
    if (this._yaml) this._yaml.hass = hass;
  }

  _schema() {
    const group = (name, title, icon, schema) => ({ type: "expandable", name, title, icon, flatten: true, schema });
    return [
      { name: "template", selector: { text: {} } },
      { name: "mode", selector: { select: { mode: "dropdown", options: [{ value: "bar", label: "Bar with drop-downs" }, { value: "page", label: "Page of cards" }] } } },
      group("behavior", "Behavior", "mdi:tune-variant", [
        { name: "animation_duration", selector: { number: { min: 0, max: 2000, mode: "box", unit_of_measurement: "ms" } } },
        { name: "overlay", selector: { boolean: {} } },
        { name: "close_on_navigate", selector: { boolean: {} } },
        { name: "haptic", selector: { boolean: {} } },
      ]),
      group("appearance", "Appearance", "mdi:palette-outline", [
        { name: "drawer_background", selector: { text: {} } },
        { name: "style", selector: { text: { multiline: true } } },
      ]),
    ];
  }

  _build() {
    this._built = true;
    this.shadowRoot.innerHTML = `
      <style>
        .section { margin-top: 16px; }
        .title { font-weight: 500; margin-bottom: 4px; }
        .help { color: var(--secondary-text-color); font-size: 12px; margin-bottom: 8px; }
        textarea { width: 100%; min-height: 200px; box-sizing: border-box; font-family: monospace; }
        .error { color: var(--error-color, #db4437); font-size: 12px; }
      </style>
      <ha-form></ha-form>
      <div class="section">
        <div class="title">Items, anchors and visibility</div>
        <div class="help">YAML for <code>items</code>, <code>left</code>, <code>right</code> and <code>visible</code> (see the README).</div>
        <div id="yaml"></div>
        <div class="error" id="error"></div>
      </div>`;
    this._form = this.shadowRoot.querySelector("ha-form");
    this._form.computeLabel = (s) => NAV_LABELS[s.name] || s.name;
    this._form.computeHelper = (s) => {
      const h = NAV_HELPERS[s.name];
      const d = NAV_DEFAULTS[s.name];
      if (d === undefined) return h;
      return h ? `${h} (Default: ${d === "" ? "none" : d})` : `Default: ${d === "" ? "none" : d}`;
    };
    this._form.addEventListener("value-changed", (ev) => this._formChanged(ev));
    if (this._hass) this._form.hass = this._hass;
    const holder = this.shadowRoot.querySelector("#yaml");
    if (customElements.get("ha-yaml-editor")) {
      this._yaml = document.createElement("ha-yaml-editor");
      this._yaml.addEventListener("value-changed", (ev) => this._yamlChanged(ev));
      if (this._hass) this._yaml.hass = this._hass;
      holder.appendChild(this._yaml);
    } else {
      this._area = document.createElement("textarea");
      this._area.addEventListener("change", () => {
        try {
          this._yamlChanged({ stopPropagation() {}, detail: { value: JSON.parse(this._area.value) } });
        } catch (err) {
          this.shadowRoot.querySelector("#error").textContent = "Must be valid JSON here.";
        }
      });
      holder.appendChild(this._area);
    }
  }

  _rest() {
    const rest = {};
    for (const key of NAV_YAML_KEYS) if (this._config[key] !== undefined) rest[key] = this._config[key];
    return rest;
  }

  _refresh() {
    const data = {};
    for (const key of Object.keys(NAV_DEFAULTS)) {
      const v = this._config[key];
      data[key] = v === undefined || v === null ? NAV_DEFAULTS[key] : v;
    }
    this._form.data = data;
    this._form.schema = this._schema();
    const rest = this._rest();
    const json = JSON.stringify(rest);
    if (json !== this._lastJson) {
      this._lastJson = json;
      if (this._yaml) this._yaml.defaultValue = rest;
      if (this._area) this._area.value = JSON.stringify(rest, null, 2);
    }
  }

  _formChanged(ev) {
    ev.stopPropagation();
    const value = ev.detail && ev.detail.value;
    if (!value) return;
    const out = { ...this._config };
    for (const key of Object.keys(NAV_DEFAULTS)) delete out[key];
    for (const key of Object.keys(NAV_DEFAULTS)) {
      const v = value[key];
      if (v !== undefined && v !== null && v !== "" && v !== NAV_DEFAULTS[key]) out[key] = v;
    }
    this._fire(out);
  }

  _yamlChanged(ev) {
    ev.stopPropagation();
    const detail = ev.detail || {};
    if (detail.isValid === false) return;
    const value = detail.value;
    const error = this.shadowRoot.querySelector("#error");
    if (!navIsObject(value)) {
      error.textContent = "Must be a mapping with items, left, right and visible.";
      return;
    }
    error.textContent = "";
    this._lastJson = JSON.stringify(value);
    const out = { ...this._config };
    for (const key of NAV_YAML_KEYS) delete out[key];
    this._fire({ ...out, ...value });
  }

  _fire(config) {
    this._config = config;
    this.dispatchEvent(new CustomEvent("config-changed", { detail: { config }, bubbles: true, composed: true }));
    this._refresh();
  }
}

if (!customElements.get("navigation-card-editor")) customElements.define("navigation-card-editor", NavigationCardEditor);

window.customCards = window.customCards || [];
if (!window.customCards.some((c) => c.type === "navigation-card")) {
  window.customCards.push({
    type: "navigation-card",
    name: "Navigation Card",
    description: "A top bar with anchors, a centered row of items and a drop-down second row that can hold any card.",
    preview: true,
    documentationURL: "https://github.com/wmandra/lovelace-navigation-card",
  });
}

console.info(
  `%c NAVIGATION-CARD %c v${NAV_VERSION} `,
  "color: white; background: #3b82f6; font-weight: 700;",
  "color: #3b82f6; background: white; font-weight: 700;"
);
