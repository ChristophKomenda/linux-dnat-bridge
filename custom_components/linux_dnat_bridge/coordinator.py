"""Central polling coordinator."""

import logging

from datetime import timedelta

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import (
    DataUpdateCoordinator,
    UpdateFailed,
)

from .api import AuthenticationError, BridgeError
from .const import (
    CONF_SCAN_INTERVAL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
)

_LOGGER = logging.getLogger(__name__)


class BridgeCoordinator(DataUpdateCoordinator):
    """Coordinate all polling through one runtime instance."""

    def __init__(self, hass, entry, client):
        self.client = client

        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            config_entry=entry,
            update_interval=timedelta(
                seconds=entry.options.get(
                    CONF_SCAN_INTERVAL,
                    DEFAULT_SCAN_INTERVAL,
                )
            ),
        )

    async def _async_update_data(self):
        try:
            info = await self.client.info()
            diagnostics = await self.client.diagnostics()
            intelligence = await self.client.intelligence()

        except AuthenticationError:
            raise ConfigEntryAuthFailed(
                "Linux DNAT Bridge credentials rejected"
            ) from None

        except BridgeError as exc:
            raise UpdateFailed(str(exc)) from None

        health = diagnostics["health"]

        redirects = {
            redirect["name"]: redirect
            for redirect in diagnostics["redirects"]
        }

        # Separate HTTP requests can observe different snapshots.
        # Do not combine intelligence with a newer observation.
        matching = (
            intelligence.get("observed_at")
            == health["observed_at"]
        )

        intelligence_by_name = {}

        if matching:
            for redirect in intelligence["redirects"]:
                if not isinstance(redirect, dict):
                    continue

                name = redirect.get("name")

                if (
                    isinstance(name, str)
                    and name in redirects
                    and redirect.get("status")
                    == redirects[name]["status"]
                ):
                    intelligence_by_name[name] = redirect

        return {
            "info": info,
            "health": health,
            "redirects": redirects,
            "intelligence": intelligence_by_name,
            "history_status": (
                intelligence.get("history_status")
                if matching else "snapshot_mismatch"
            ),
        }
