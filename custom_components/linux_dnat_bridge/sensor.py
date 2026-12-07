"""Linux DNAT Bridge sensors."""

from homeassistant.components.sensor import (
    SensorEntity,
    SensorStateClass,
)

from homeassistant.const import EntityCategory

from .api import is_number
from .entity import BridgeEntity


HOST_SENSORS = (
    ("health", "Health", None),
    ("redirect_count", "Redirect count", None),
    ("monitored_count", "Monitored redirects", None),
    ("healthy_count", "Healthy redirects", None),
    ("failed_count", "Failed redirects", None),
    ("unsupported_count", "Unsupported redirects", None),
    ("snapshot_age_seconds", "Snapshot age", "s"),
    ("history_status", "History status", None),
    ("software_version", "Software version", None),
)

REDIRECT_SENSORS = (
    ("status", "Connectivity status", None),
    ("direct_latency", "Direct latency", "ms"),
    ("alias_latency", "Redirected latency", "ms"),
    ("intelligence_health", "Connectivity health", None),
    ("sample_count", "Observation count", None),
    ("sample_success_rate_percent", "Sample success rate", "%"),
    ("transitions_last_hour", "Transitions last hour", None),
    ("observed_outage_seconds", "Observed outage duration", "s"),
)


class BridgeSensor(BridgeEntity, SensorEntity):

    def __init__(
        self,
        coordinator,
        key,
        name,
        unit,
        redirect=None,
    ):
        super().__init__(
            coordinator,
            key,
            name,
            redirect,
        )

        self._attr_native_unit_of_measurement = unit

        if unit is not None:
            self._attr_state_class = (
                SensorStateClass.MEASUREMENT
            )

        if key in (
            "software_version",
            "snapshot_age_seconds",
            "history_status",
            "sample_count",
        ):
            self._attr_entity_category = (
                EntityCategory.DIAGNOSTIC
            )

    @property
    def native_value(self):
        data = self.coordinator.data

        if self.redirect is None:
            if self.key == "health":
                return data["health"]["status"]

            if self.key == "history_status":
                return data["history_status"]

            if self.key == "software_version":
                return data["info"].get("software_version")

            if (
                data["health"]["status"] == "stale"
                and self.key != "snapshot_age_seconds"
            ):
                return None

            return data["health"].get(self.key)

        if self.key == "status":
            return self.redirect_data.get("status")

        if self.key in ("direct_latency", "alias_latency"):
            side = self.key.split("_")[0]

            return self.redirect_data.get(
                side,
                {},
            ).get("latency_ms")

        if self.key == "intelligence_health":
            return self.intelligence_data.get("health")

        value = self.intelligence_data.get(self.key)

        return value if is_number(value) else None


async def async_setup_entry(
    hass,
    entry,
    async_add_entities,
):
    coordinator = entry.runtime_data

    async_add_entities([
        BridgeSensor(coordinator, *description)
        for description in HOST_SENSORS
    ])

    known = set()

    def add_redirects():
        new = set(
            coordinator.data["redirects"]
        ) - known

        known.update(new)

        async_add_entities([
            BridgeSensor(
                coordinator,
                *description,
                redirect=redirect,
            )
            for redirect in sorted(new)
            for description in REDIRECT_SENSORS
        ])

    add_redirects()

    entry.async_on_unload(
        coordinator.async_add_listener(add_redirects)
    )
