"""Privacy-conscious Home Assistant diagnostic export."""


async def async_get_config_entry_diagnostics(hass, entry):
    coordinator = entry.runtime_data
    data = coordinator.data

    # Deliberately exclude credentials, URLs, host UUIDs,
    # redirect names, raw server payloads and endpoint addresses.

    health = data["health"]

    return {
        "api_version": 1,
        "read_only": True,
        "last_update_success": (
            coordinator.last_update_success
        ),
        "software_version": (
            data["info"].get("software_version")
        ),
        "history_status": data["history_status"],
        "health": {
            key: health.get(key)
            for key in (
                "status",
                "redirect_count",
                "monitored_count",
                "healthy_count",
                "failed_count",
                "unsupported_count",
                "snapshot_age_seconds",
            )
        },
        "redirects": [
            {
                "status": redirect.get("status"),
            }
            for redirect in data["redirects"].values()
        ],
    }
