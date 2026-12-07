/**
 * Linux DNAT Bridge — Native Connectivity Dashboard.
 * No external dependencies, credentials or write operations.
 */

const UNKNOWN = new Set([
  "unknown", "unavailable", "", undefined, null
]);

function value(entity) {
  return entity && !UNKNOWN.has(entity.state)
    ? entity.state
    : null;
}

function numeric(entity) {
  const raw = value(entity);
  if (raw === null) return null;

  const number = Number(raw);

  return Number.isFinite(number)
    ? number
    : null;
}

function display(entity, unit = "") {
  const number = numeric(entity);

  if (number === null) return "—";

  return `${number.toLocaleString(undefined, {
    maximumFractionDigits: 2
  })}${unit}`;
}

function discover(states = {}) {
  const hosts = new Map();

  for (const [entityId, entity] of Object.entries(states)) {
    const attributes = entity.attributes || {};

    const hostId = attributes.dnat_bridge_host_id;
    const metric = attributes.dnat_bridge_metric;
    const redirect = attributes.dnat_bridge_redirect;

    if (
      typeof hostId !== "string" ||
      !/^[0-9a-f-]{36}$/i.test(hostId) ||
      typeof metric !== "string"
    ) continue;

    if (!hosts.has(hostId)) {
      hosts.set(hostId, {
        id: hostId,
        metrics: Object.create(null),
        redirects: new Map()
      });
    }

    const host = hosts.get(hostId);

    const measurement = {
      ...entity,
      entity_id: entity.entity_id || entityId
    };

    if (redirect === null) {
      host.metrics[metric] = measurement;
      continue;
    }

    if (typeof redirect !== "string") continue;

    if (!host.redirects.has(redirect)) {
      host.redirects.set(
        redirect,
        Object.create(null)
      );
    }

    host.redirects.get(redirect)[metric] = measurement;
  }

  return hosts;
}

function hostStatus(host) {
  const status = value(host.metrics.health);

  if (status === "healthy") return "healthy";
  if (status === "degraded") return "degraded";
  if (status === "stale") return "stale";

  return "unknown";
}

function redirectStatus(metrics, host) {
  if (
    hostStatus(host) === "stale" ||
    hostStatus(host) === "unknown"
  ) return "unknown";

  const status = value(metrics.status);

  if (status === "unsupported_udp") {
    return "unsupported";
  }

  if (!status) return "unknown";

  if (
    status === "alias_unreachable" ||
    status === "direct_unreachable" ||
    status === "both_unreachable"
  ) return "degraded";

  if (status !== "both_reachable") {
    return "unknown";
  }

  if (value(metrics.flapping) === "on") {
    return "unstable";
  }

  return "healthy";
}

function statusText(status, german) {
  const labels = german ? {
    healthy: "Betriebsbereit",
    degraded: "Verbindungsproblem",
    stale: "Veraltete Daten",
    unknown: "Unbekannt",
    unstable: "Instabil",
    unsupported: "Nicht unterstützt"
  } : {
    healthy: "Operational",
    degraded: "Connectivity problem",
    stale: "Stale observations",
    unknown: "Unknown",
    unstable: "Unstable",
    unsupported: "Unsupported"
  };

  return labels[status] || labels.unknown;
}

function element(tag, text, className) {
  const node = document.createElement(tag);

  if (text !== undefined) {
    node.textContent = String(text);
  }

  if (className) {
    node.className = className;
  }

  return node;
}

const STYLES = `
  :host {
    display: block;
    color: var(--primary-text-color);
  }

  ha-card {
    padding: 18px;
    box-sizing: border-box;
    overflow: hidden;
  }

  h2, h3, p {
    margin: 0;
  }

  h2 {
    font-size: 19px;
    line-height: 1.4;
  }

  h3 {
    font-size: 15px;
  }

  .header, .heading, .endpoint {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
  }

  .muted {
    color: var(--secondary-text-color);
    font-size: 12px;
    line-height: 1.5;
  }

  .badge {
    display: inline-flex;
    align-items: center;
    gap: 6px;
    font-size: 12px;
    font-weight: 600;
    padding: 5px 9px;
    border-radius: 12px;
    background: var(--secondary-background-color);
  }

  .healthy {
    color: var(--success-color, #388e3c);
  }

  .degraded {
    color: var(--error-color, #d32f2f);
  }

  .unstable {
    color: var(--warning-color, #d97706);
  }

  .stale, .unknown, .unsupported {
    color: var(--secondary-text-color);
  }

  select {
    width: 100%;
    margin: 16px 0;
    padding: 10px;
    color: var(--primary-text-color);
    background: var(--card-background-color);
    border: 1px solid var(--divider-color);
    border-radius: 8px;
    font: inherit;
  }

  .grid {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
    margin: 14px 0;
  }

  .metric {
    padding: 13px;
    border: 1px solid var(--divider-color);
    border-radius: 10px;
    min-width: 0;
  }

  .metric-value {
    font-size: 23px;
    font-weight: 650;
    line-height: 1.5;
    overflow-wrap: anywhere;
  }

  .notice {
    padding: 12px;
    border: 1px solid var(--divider-color);
    border-left: 4px solid var(--warning-color, #d97706);
    border-radius: 7px;
    margin: 12px 0;
    line-height: 1.5;
  }

  .section {
    margin-top: 20px;
  }

  details {
    border-bottom: 1px solid var(--divider-color);
    padding: 13px 0;
  }

  summary {
    cursor: pointer;
    overflow-wrap: anywhere;
  }

  summary:focus-visible, select:focus-visible {
    outline: 2px solid var(--primary-color);
    outline-offset: 3px;
  }

  .details {
    display: grid;
    grid-template-columns: 1fr auto;
    gap: 8px 12px;
    font-size: 13px;
    margin: 14px 0 2px;
  }

  .details span {
    overflow-wrap: anywhere;
  }

  .footer {
    margin-top: 18px;
    padding-top: 12px;
    border-top: 1px solid var(--divider-color);
  }

  @media (max-width: 380px) {
    ha-card {
      padding: 12px;
    }

    .header {
      align-items: flex-start;
      flex-direction: column;
    }

    .metric-value {
      font-size: 20px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    * {
      animation: none !important;
      transition: none !important;
    }
  }
`;

class LinuxDnatBridgeCard extends HTMLElement {
  constructor() {
    super();

    this.attachShadow({ mode: "open" });

    this._config = {};
    this._hosts = new Map();
    this._selected = null;
    this._open = new Set();
    this._signature = null;
  }

  static getStubConfig() {
    return {
      title: "Connectivity Intelligence"
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("Invalid configuration");
    }

    this._config = { ...config };
    this._signature = null;
    this.render();
  }

  set hass(hass) {
    this._hass = hass;

    const hosts = discover(hass.states);

    const signature = JSON.stringify([
      hass.language,
      Array.from(hosts.values()).map(host => [
        host.id,
        Object.entries(host.metrics).map(
          ([key, state]) => [key, state.state]
        ),
        Array.from(host.redirects.entries()).map(
          ([name, metrics]) => [
            name,
            Object.entries(metrics).map(
              ([key, state]) => [key, state.state]
            )
          ]
        )
      ])
    ]);

    this._hosts = hosts;

    if (signature !== this._signature) {
      this._signature = signature;
      this.render();
    }
  }

  getCardSize() {
    return 6;
  }

  getGridOptions() {
    return {
      columns: 12,
      min_columns: 6,
      rows: "auto"
    };
  }

  render() {
    if (!this.shadowRoot) return;

    const german = (
      this._hass?.language || ""
    ).startsWith("de");

    const t = (en, de) => german ? de : en;

    const style = element("style", STYLES);
    const card = element("ha-card");

    const hosts = this._hosts;

    const header = element("div", undefined, "header");
    const title = element("div");

    title.append(
      element(
        "h2",
        this._config.title || "Connectivity Intelligence"
      ),
      element("p", "Linux DNAT Bridge", "muted")
    );

    header.append(title);
    card.append(header);

    if (hosts.size === 0) {
      card.append(element(
        "p",
        t(
          "No Linux DNAT Bridge entities discovered. Configure the integration first.",
          "Keine Linux DNAT Bridge-Entitäten gefunden. Richte zuerst die Integration ein."
        ),
        "notice"
      ));

      this.shadowRoot.replaceChildren(style, card);
      return;
    }

    const configuredHost = this._config.host_id;

    if (
      configuredHost &&
      !hosts.has(configuredHost)
    ) {
      card.append(element(
        "p",
        t(
          "The configured host is not available.",
          "Der konfigurierte Host ist nicht verfügbar."
        ),
        "notice"
      ));

      this.shadowRoot.replaceChildren(style, card);
      return;
    }

    if (configuredHost) {
      this._selected = configuredHost;
    }

    if (!hosts.has(this._selected)) {
      this._selected = hosts.keys().next().value;
    }

    const host = hosts.get(this._selected);
    const status = hostStatus(host);

    const fresh = (
      status === "healthy" ||
      status === "degraded"
    );

    header.append(element(
      "span",
      statusText(status, german),
      `badge ${status}`
    ));

    if (hosts.size > 1 && !configuredHost) {
      const selector = element("select");

      selector.setAttribute(
        "aria-label",
        t("Monitored host", "Überwachter Host")
      );

      for (const candidate of hosts.values()) {
        const option = element(
          "option",
          `DNAT Bridge · ${candidate.id.slice(0, 8)}`
        );

        option.value = candidate.id;
        selector.append(option);
      }

      selector.value = this._selected;

      selector.addEventListener("change", event => {
        this._selected = event.target.value;
        this.render();

        this.shadowRoot
          .querySelector("select")
          ?.focus();
      });

      card.append(selector);
    }

    const metrics = host.metrics;
    const grid = element("div", undefined, "grid");

    const monitored = display(metrics.monitored_count);
    const healthy = display(metrics.healthy_count);

    const tiles = [
      [
        t("Healthy redirects", "Erreichbare Weiterleitungen"),
        fresh ? `${healthy} / ${monitored}` : "—"
      ],
      [
        t("Failed redirects", "Fehlerhafte Weiterleitungen"),
        fresh ? display(metrics.failed_count) : "—"
      ],
      [
        t("Configured redirects", "Beobachtete Weiterleitungen"),
        fresh ? display(metrics.redirect_count) : "—"
      ],
      [
        t("Snapshot age", "Datenalter"),
        display(metrics.snapshot_age_seconds, " s")
      ]
    ];

    for (const [label, measurement] of tiles) {
      const tile = element("div", undefined, "metric");

      tile.append(
        element("div", label, "muted"),
        element("div", measurement, "metric-value")
      );

      grid.append(tile);
    }

    card.append(grid);

    if (!fresh) {
      card.append(element(
        "p",
        t(
          "Current connectivity cannot be established from the available observations.",
          "Aus den verfügbaren Beobachtungen lässt sich die aktuelle Erreichbarkeit nicht bestimmen."
        ),
        "notice"
      ));
    } else if (status === "degraded") {
      card.append(element(
        "p",
        t(
          "One or more endpoint pairs are not fully reachable. Expand an affected redirect for details.",
          "Mindestens ein Endpunktpaar ist nicht vollständig erreichbar. Öffne eine betroffene Weiterleitung für Details."
        ),
        "notice"
      ));
    }

    const section = element(
      "section", undefined, "section"
    );

    section.append(element(
      "h3",
      t("Monitored endpoints", "Überwachte Endpunkte")
    ));

    const rank = {
      degraded: 0,
      unstable: 1,
      unknown: 2,
      unsupported: 3,
      healthy: 4
    };

    const redirects = Array.from(
      host.redirects.entries()
    ).sort((a, b) => {
      const delta =
        rank[redirectStatus(a[1], host)] -
        rank[redirectStatus(b[1], host)];

      return delta || a[0].localeCompare(b[0]);
    });

    for (const [name, data] of redirects) {
      const details = element("details");

      const key = `${host.id}:${name}`;

      details.open = this._open.has(key);

      details.addEventListener("toggle", () => {
        if (details.open) this._open.add(key);
        else this._open.delete(key);
      });

      const health = redirectStatus(data, host);

      const summary = element("summary");
      const heading = element("span");

      heading.append(
        element("strong", name),
        document.createTextNode(" · "),
        element(
          "span",
          statusText(health, german),
          health
        )
      );

      summary.append(heading);
      details.append(summary);

      const rows = element(
        "div", undefined, "details"
      );

      const available = fresh && health !== "unknown";

      const endpoint = metric => {
        if (!available) return "—";

        const state = value(metric);

        if (state === "on") {
          return t("Reachable", "Erreichbar");
        }

        if (state === "off") {
          return t("Unreachable", "Nicht erreichbar");
        }

        return "—";
      };

      const values = [
        [
          t("Direct endpoint", "Direkter Endpunkt"),
          endpoint(data.direct_reachable)
        ],
        [
          t("Redirected endpoint", "Umgeleiteter Endpunkt"),
          endpoint(data.alias_reachable)
        ],
        [
          t("Direct latency", "Direkte Latenz"),
          available ? display(data.direct_latency, " ms") : "—"
        ],
        [
          t("Redirected latency", "Umgeleitete Latenz"),
          available ? display(data.alias_latency, " ms") : "—"
        ],
        [
          t("Sample success rate", "Messwert-Erfolgsquote"),
          available
            ? display(data.sample_success_rate_percent, " %")
            : "—"
        ],
        [
          t("Observations", "Beobachtungen"),
          available ? display(data.sample_count) : "—"
        ],
        [
          t("Transitions last hour", "Zustandswechsel letzte Stunde"),
          available
            ? display(data.transitions_last_hour)
            : "—"
        ],
        [
          t("Observed outage", "Beobachteter Ausfall"),
          available
            ? display(data.observed_outage_seconds, " s")
            : "—"
        ],
        [
          t("Recovery observed", "Wiederherstellung beobachtet"),
          available && value(data.recovery) === "on"
            ? t("Yes", "Ja")
            : available && value(data.recovery) === "off"
              ? t("No", "Nein")
              : "—"
        ]
      ];

      for (const [label, measurement] of values) {
        rows.append(
          element("span", label, "muted"),
          element("span", measurement)
        );
      }

      details.append(rows);
      section.append(details);
    }

    if (redirects.length === 0) {
      section.append(element(
        "p",
        t(
          "No redirect entities available.",
          "Keine Weiterleitungsentitäten verfügbar."
        ),
        "muted"
      ));
    }

    card.append(section);

    const footer = element(
      "div", undefined, "footer muted"
    );

    footer.append(
      element(
        "p",
        t(
          "Read-only monitoring · Local-first",
          "Lesendes Monitoring · Local-first"
        )
      ),
      element(
        "p",
        `${t("History", "Historie")}: ${
          value(metrics.history_status) || "—"
        }`
      ),
      element(
        "p",
        t(
          "Sample success rate is not continuous uptime. TCP reachability does not prove NAT ownership.",
          "Die Messwert-Erfolgsquote entspricht keiner kontinuierlichen Verfügbarkeit. TCP-Erreichbarkeit beweist keine NAT-Regelzuordnung."
        )
      )
    );

    card.append(footer);

    this.shadowRoot.replaceChildren(style, card);
  }
}

if (!customElements.get("linux-dnat-bridge-card")) {
  customElements.define(
    "linux-dnat-bridge-card",
    LinuxDnatBridgeCard
  );
}

window.customCards = window.customCards || [];

if (!window.customCards.some(
  card => card.type === "linux-dnat-bridge-card"
)) {
  window.customCards.push({
    type: "linux-dnat-bridge-card",
    name: "Linux DNAT Bridge",
    description: "Multi-host connectivity intelligence",
    preview: true
  });
}

export {
  discover,
  hostStatus,
  redirectStatus,
  numeric,
  display
};
