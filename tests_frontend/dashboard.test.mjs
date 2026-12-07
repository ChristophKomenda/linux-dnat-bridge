import assert from "node:assert/strict";
import { readFile } from "node:fs/promises";
import test from "node:test";

globalThis.HTMLElement = class {};

const registered = new Map();

globalThis.customElements = {
  get: name => registered.get(name),
  define: (name, value) => registered.set(name, value)
};

globalThis.window = {};

const source = await readFile(
  new URL(
    "../custom_components/linux_dnat_bridge/frontend/linux-dnat-bridge-card.js",
    import.meta.url
  ),
  "utf8"
);

const api = await import(
  "data:text/javascript;base64," +
  Buffer.from(source).toString("base64")
);

const A = "00000000-0000-0000-0000-000000000001";
const B = "00000000-0000-0000-0000-000000000002";

function state(host, metric, value, redirect = null) {
  return {
    state: value,
    attributes: {
      dnat_bridge_host_id: host,
      dnat_bridge_metric: metric,
      dnat_bridge_redirect: redirect
    }
  };
}

test("register custom card", () => {
  assert.ok(
    registered.has("linux-dnat-bridge-card")
  );
});

test("empty discovery", () => {
  assert.equal(api.discover({}).size, 0);
});

test("ignore unrelated entities", () => {
  assert.equal(api.discover({
    "sensor.other": {
      state: "42",
      attributes: {}
    }
  }).size, 0);
});

test("discover host metrics", () => {
  const hosts = api.discover({
    "sensor.health": state(A, "health", "healthy")
  });

  assert.equal(hosts.size, 1);
  assert.equal(api.hostStatus(hosts.get(A)), "healthy");
});

test("multi-host isolation", () => {
  const hosts = api.discover({
    "sensor.a": state(A, "health", "healthy"),
    "sensor.b": state(B, "health", "degraded")
  });

  assert.equal(hosts.size, 2);
  assert.equal(api.hostStatus(hosts.get(A)), "healthy");
  assert.equal(api.hostStatus(hosts.get(B)), "degraded");
});

test("redirect discovery", () => {
  const hosts = api.discover({
    "sensor.health": state(A, "health", "healthy"),
    "sensor.redirect": state(
      A, "status", "both_reachable", "heating"
    )
  });

  const host = hosts.get(A);

  assert.equal(host.redirects.size, 1);
  assert.equal(api.redirectStatus(
    host.redirects.get("heating"), host
  ), "healthy");
});

test("failed redirect takes precedence", () => {
  const host = {
    metrics: {health: {state: "degraded"}}
  };

  assert.equal(api.redirectStatus({
    status: {state: "alias_unreachable"},
    flapping: {state: "on"}
  }, host), "degraded");
});

test("detect unstable redirect", () => {
  const host = {
    metrics: {health: {state: "healthy"}}
  };

  assert.equal(api.redirectStatus({
    status: {state: "both_reachable"},
    flapping: {state: "on"}
  }, host), "unstable");
});

test("stale host invalidates redirect", () => {
  assert.equal(api.redirectStatus({
    status: {state: "both_reachable"}
  }, {
    metrics: {health: {state: "stale"}}
  }), "unknown");
});

test("unavailable host is unknown", () => {
  assert.equal(api.hostStatus({
    metrics: {health: {state: "unavailable"}}
  }), "unknown");
});

test("unsupported UDP is not healthy", () => {
  assert.equal(api.redirectStatus({
    status: {state: "unsupported_udp"}
  }, {
    metrics: {health: {state: "healthy"}}
  }), "unsupported");
});

test("missing status is unknown", () => {
  assert.equal(api.redirectStatus({}, {
    metrics: {health: {state: "healthy"}}
  }), "unknown");
});

test("unknown status fails safely", () => {
  assert.equal(api.redirectStatus({
    status: {state: "unexpected"}
  }, {
    metrics: {health: {state: "healthy"}}
  }), "unknown");
});

test("zero is a valid observation", () => {
  assert.equal(api.numeric({state: "0"}), 0);
});

test("missing data is not zero", () => {
  assert.equal(api.numeric(undefined), null);
  assert.equal(api.numeric({state: "unknown"}), null);
  assert.equal(api.numeric({state: "unavailable"}), null);
});

test("reject nonfinite numeric values", () => {
  assert.equal(api.numeric({state: "Infinity"}), null);
  assert.equal(api.numeric({state: "NaN"}), null);
});

test("ignore invalid host identity", () => {
  assert.equal(api.discover({
    "sensor.invalid": state("invalid", "health", "healthy")
  }).size, 0);
});

test("dynamic content does not use innerHTML", () => {
  assert.ok(!source.includes("innerHTML"));
});
