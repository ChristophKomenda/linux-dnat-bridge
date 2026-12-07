"""Shared coordinator entities and stable device identities."""

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import (
    CoordinatorEntity,
)

from .const import DOMAIN


class BridgeEntity(CoordinatorEntity):

    _attr_has_entity_name = True

    def __init__(
        self,
        coordinator,
        key,
        name,
        redirect=None,
    ):
        super().__init__(coordinator)

        self.key = key
        self.redirect = redirect

        host_id = coordinator.client.host_id

        self._attr_name = name

        if redirect is None:
            self._attr_unique_id = (
                f"{host_id}:host:{key}"
            )

            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, host_id)},
                name="Linux DNAT Bridge",
                manufacturer="Christoph Komenda",
                model="Linux DNAT Bridge",
                sw_version=coordinator.data["info"].get(
                    "software_version"
                ),
            )

        else:
            device_id = f"{host_id}:redirect:{redirect}"

            self._attr_unique_id = f"{device_id}:{key}"

            self._attr_device_info = DeviceInfo(
                identifiers={(DOMAIN, device_id)},
                name=redirect,
                manufacturer="Christoph Komenda",
                model="DNAT Redirect",
                via_device=(DOMAIN, host_id),
            )

    @property
    def extra_state_attributes(self):
        """Stable, non-secret dashboard discovery metadata."""
        return {
            "dnat_bridge_host_id": self.coordinator.client.host_id,
            "dnat_bridge_redirect": self.redirect,
            "dnat_bridge_metric": self.key,
        }

    @property
    def available(self):
        if not super().available:
            return False

        if self.redirect is None:
            return True

        return (
            self.redirect
            in self.coordinator.data["redirects"]
            and self.coordinator.data["health"]["status"]
            != "stale"
        )

    @property
    def redirect_data(self):
        return self.coordinator.data["redirects"].get(
            self.redirect,
            {},
        )

    @property
    def intelligence_data(self):
        return self.coordinator.data["intelligence"].get(
            self.redirect,
            {},
        )
