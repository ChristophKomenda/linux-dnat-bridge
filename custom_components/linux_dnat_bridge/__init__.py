"""Native Home Assistant integration for Linux DNAT Bridge."""

from homeassistant.helpers.aiohttp_client import (
    async_get_clientsession,
)

from .api import BridgeClient
from .const import CONF_TOKEN, CONF_URL, PLATFORMS
from .coordinator import BridgeCoordinator
from .frontend import async_register_frontend


async def async_setup_entry(hass, entry):
    client = BridgeClient(
        async_get_clientsession(hass),
        entry.data[CONF_URL],
        entry.data[CONF_TOKEN],
        host_id=entry.unique_id,
    )

    coordinator = BridgeCoordinator(
        hass,
        entry,
        client,
    )

    await coordinator.async_config_entry_first_refresh()

    await async_register_frontend(hass)

    entry.runtime_data = coordinator

    await hass.config_entries.async_forward_entry_setups(
        entry,
        PLATFORMS,
    )

    entry.async_on_unload(
        entry.add_update_listener(async_reload_entry)
    )

    return True


async def async_reload_entry(hass, entry):
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass, entry):
    return await hass.config_entries.async_unload_platforms(
        entry,
        PLATFORMS,
    )
