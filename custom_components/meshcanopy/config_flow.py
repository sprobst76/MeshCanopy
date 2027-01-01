"""Config flow for the MeshCanopy integration."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.helpers.selector import (
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_DRIVER, DOMAIN, DRIVER_TENDA_NOVA
from .drivers.base import (
    MeshAddressError,
    MeshAuthError,
    MeshError,
    MeshProtocolError,
)
from .drivers.tenda_nova import TendaNovaDriver, is_valid_token

TOKEN_SELECTOR = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD))
USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_HOST): str, vol.Required(CONF_TOKEN): TOKEN_SELECTOR}
)
REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_TOKEN): TOKEN_SELECTOR})
RECONFIGURE_SCHEMA = vol.Schema(
    {vol.Required(CONF_HOST): str, vol.Optional(CONF_TOKEN): TOKEN_SELECTOR}
)


class MeshCanopyConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle setup, reauthentication and reconfiguration.

    Forms never suggest a token, so none is ever sent back to the browser.
    """

    VERSION = 1

    async def _async_try(self, host: str, token: str) -> dict[str, str]:
        """Read the mesh once and return form errors.

        Without errors, the id of the main node becomes the unique id of the flow.
        """
        if not is_valid_token(token):
            return {CONF_TOKEN: "invalid_token_format"}
        try:
            driver = TendaNovaDriver(host, token)
            nodes = await self.hass.async_add_executor_job(driver.fetch)
        except MeshAddressError:
            # Shown as a general error because the reauth form has no host field.
            return {"base": "invalid_host"}
        except MeshAuthError:
            return {CONF_TOKEN: "invalid_auth"}
        except MeshProtocolError:
            return {"base": "unsupported_response"}
        except MeshError:
            return {"base": "cannot_connect"}
        main = next((node.id for node in nodes.values() if node.is_main), None)
        if main is None:
            # Without it there is nothing to recognize the mesh by.
            return {"base": "unsupported_response"}
        # Another open flow for this mesh, such as a reauth, must not block this one.
        await self.async_set_unique_id(main, raise_on_progress=False)
        return {}

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for the address of the main node and the token."""
        errors: dict[str, str] = {}
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            token = user_input[CONF_TOKEN].strip()
            self._async_abort_entries_match({CONF_HOST: host})
            errors = await self._async_try(host, token)
            if not errors:
                data = {
                    CONF_DRIVER: DRIVER_TENDA_NOVA,
                    CONF_HOST: host,
                    CONF_TOKEN: token,
                }
                # Adding the same mesh again updates its address.
                self._abort_if_unique_id_configured(updates=data)
                return self.async_create_entry(title="Tenda Nova", data=data)
        suggested = {CONF_HOST: user_input[CONF_HOST]} if user_input else {}
        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, suggested),
            errors=errors,
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Start reauthentication after the router rejected the token."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for a new token."""
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None:
            token = user_input[CONF_TOKEN].strip()
            errors = await self._async_try(entry.data[CONF_HOST], token)
            if not errors:
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_TOKEN: token}
                )
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"host": entry.data[CONF_HOST]},
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change the address and optionally the token."""
        errors: dict[str, str] = {}
        entry = self._get_reconfigure_entry()
        if user_input is not None:
            host = user_input[CONF_HOST].strip()
            token = user_input.get(CONF_TOKEN, "").strip() or entry.data[CONF_TOKEN]
            errors = await self._async_try(host, token)
            if not errors:
                self._abort_if_unique_id_mismatch()
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_HOST: host, CONF_TOKEN: token}
                )
        host = (user_input or entry.data)[CONF_HOST]
        return self.async_show_form(
            step_id="reconfigure",
            data_schema=self.add_suggested_values_to_schema(
                RECONFIGURE_SCHEMA, {CONF_HOST: host}
            ),
            errors=errors,
        )
