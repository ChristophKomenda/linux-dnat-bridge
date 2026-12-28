"""Configuration flows for Linux DNAT Bridge."""

import voluptuous as vol

from homeassistant import config_entries
from homeassistant.core import callback
from homeassistant.helpers.aiohttp_client import (
    async_get_clientsession,
)
from homeassistant.helpers import selector

from .api import (
    AuthenticationError,
    BridgeClient,
    ConnectionError,
    ProtocolError,
)

from .const import (
    CONF_SCAN_INTERVAL,
    CONF_TOKEN,
    CONF_URL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    MAX_SCAN_INTERVAL,
    MIN_SCAN_INTERVAL,
)


def connection_schema(url=""):
    return vol.Schema({
        vol.Required(
            CONF_URL,
            default=url,
        ): str,
        vol.Required(CONF_TOKEN): selector.TextSelector(
            selector.TextSelectorConfig(
                type=selector.TextSelectorType.PASSWORD
            )
        ),
    })


class BridgeConfigFlow(
    config_entries.ConfigFlow,
    domain=DOMAIN,
):
    VERSION = 1

    async def validate(self, user_input):
        client = BridgeClient(
            async_get_clientsession(self.hass),
            user_input[CONF_URL],
            user_input[CONF_TOKEN],
        )

        await client.info()
        await client.diagnostics()

        return client

    async def connection_step(self, step_id, user_input):
        errors = {}
        existing = None

        if step_id == "reauth_confirm":
            existing = self._get_reauth_entry()
        elif step_id == "reconfigure":
            existing = self._get_reconfigure_entry()

        if user_input is not None:
            try:
                client = await self.validate(user_input)

            except AuthenticationError:
                errors["base"] = "invalid_auth"

            except ConnectionError:
                errors["base"] = "cannot_connect"

            except ProtocolError:
                errors["base"] = "invalid_api"

            else:
                await self.async_set_unique_id(client.host_id)

                data = {
                    CONF_URL: client.url,
                    CONF_TOKEN: user_input[CONF_TOKEN],
                }

                if existing is not None:
                    if existing.unique_id != client.host_id:
                        return self.async_abort(
                            reason="wrong_host"
                        )

                    return self.async_update_reload_and_abort(
                        existing,
                        data_updates=data,
                    )

                self._abort_if_unique_id_configured()

                return self.async_create_entry(
                    title=f"Linux DNAT Bridge ({client.host_id[:8]})",
                    data=data,
                )

        url = (
            existing.data.get(CONF_URL, "")
            if existing is not None else ""
        )

        if user_input is not None:
            url = user_input.get(CONF_URL, url)

        return self.async_show_form(
            step_id=step_id,
            data_schema=connection_schema(url),
            errors=errors,
        )

    async def async_step_user(self, user_input=None):
        return await self.connection_step(
            "user",
            user_input,
        )

    async def async_step_reauth(self, entry_data):
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self,
        user_input=None,
    ):
        return await self.connection_step(
            "reauth_confirm",
            user_input,
        )

    async def async_step_reconfigure(
        self,
        user_input=None,
    ):
        return await self.connection_step(
            "reconfigure",
            user_input,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry):
        return BridgeOptionsFlow()


class BridgeOptionsFlow(config_entries.OptionsFlowWithReload):

    async def async_step_init(self, user_input=None):
        if user_input is not None:
            return self.async_create_entry(
                title="",
                data=user_input,
            )

        schema = vol.Schema({
            vol.Required(
                CONF_SCAN_INTERVAL,
                default=self.config_entry.options.get(
                    CONF_SCAN_INTERVAL,
                    DEFAULT_SCAN_INTERVAL,
                ),
            ): vol.All(
                vol.Coerce(int),
                vol.Range(
                    min=MIN_SCAN_INTERVAL,
                    max=MAX_SCAN_INTERVAL,
                ),
            ),
        })

        return self.async_show_form(
            step_id="init",
            data_schema=schema,
        )
