"""Linux DNAT Bridge binary sensors."""

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)

from .entity import BridgeEntity


HOST_SENSORS = (
    (
        "snapshot_stale",
        "Snapshot stale",
        BinarySensorDeviceClass.PROBLEM,
    ),
    (
        "bridge_problem",
        "Connectivity problem",
        BinarySensorDeviceClass.PROBLEM,
    ),
)

REDIRECT_SENSORS = (
    (
        "direct_reachable",
        "Direct endpoint",
        BinarySensorDeviceClass.CONNECTIVITY,
    ),
    (
        "alias_reachable",
        "Redirected endpoint",
        BinarySensorDeviceClass.CONNECTIVITY,
    ),
    (
        "flapping",
        "Connection instability",
        BinarySensorDeviceClass.PROBLEM,
    ),
    (
        "recovery",
        "Recovery observed",
        None,
    ),
)


class BridgeBinarySensor(
    BridgeEntity,
    BinarySensorEntity,
):

    def __init__(
        self,
        coordinator,
        key,
        name,
        device_class,
        redirect=None,
    ):
        super().__init__(
            coordinator,
            key,
            name,
            redirect,
        )

        self._attr_device_class = device_class

    @property
    def is_on(self):
        if self.redirect is None:
            status = self.coordinator.data["health"]["status"]

            if self.key == "snapshot_stale":
                return status == "stale"

            if status in ("stale", "unknown"):
                return None

            return status == "degraded"

        if self.key in (
            "direct_reachable",
            "alias_reachable",
        ):
            side = self.key.split("_")[0]
            endpoint = self.redirect_data.get(side)

            if endpoint is None:
                return None

            return endpoint.get("status") == "reachable"

        key = {
            "flapping": "flapping_detected",
            "recovery": "recovery_observed",
        }[self.key]

        value = self.intelligence_data.get(key)

        return value if type(value) is bool else None


async def async_setup_entry(
    hass,
    entry,
    async_add_entities,
):
    coordinator = entry.runtime_data

    async_add_entities([
        BridgeBinarySensor(
            coordinator,
            *description,
        )
        for description in HOST_SENSORS
    ])

    known = set()

    def add_redirects():
        new = set(
            coordinator.data["redirects"]
        ) - known

        known.update(new)

        async_add_entities([
            BridgeBinarySensor(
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
