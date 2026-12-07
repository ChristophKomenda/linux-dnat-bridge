"""Register the bundled read-only dashboard resource."""

import asyncio

from pathlib import Path

from homeassistant.components.http import StaticPathConfig

from .const import DOMAIN


RESOURCE_URL = (
    "/linux_dnat_bridge/frontend/"
    "linux-dnat-bridge-card.js"
)


async def async_register_frontend(hass):
    """Register one static resource across all config entries."""

    state = hass.data.setdefault(
        f"{DOMAIN}_frontend",
        {"lock": asyncio.Lock(), "registered": False},
    )

    async with state["lock"]:
        if state["registered"]:
            return

        path = (
            Path(__file__).parent
            / "frontend"
            / "linux-dnat-bridge-card.js"
        )

        await hass.http.async_register_static_paths([
            StaticPathConfig(
                RESOURCE_URL,
                str(path),
                False,
            )
        ])

        state["registered"] = True
