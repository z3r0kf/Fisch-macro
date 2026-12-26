"""Optional Discord webhook notifications with Windows Credential Manager storage.

Webhook URLs are secrets. They are never written to settings, logs or source files.
Only standard HTTPS Discord webhook endpoints are accepted.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any
from urllib.parse import urlsplit

SERVICE_NAME = "ZeroClient"
ACCOUNT_NAME = "discord-webhook-url"


class DiscordConfigurationError(RuntimeError):
    pass


class DiscordDeliveryError(RuntimeError):
    pass


def validate_webhook_url(value: str) -> str:
    if not isinstance(value, str):
        raise DiscordConfigurationError("Discord webhook URL must be text.")
    value = value.strip()
    try:
        parsed = urlsplit(value)
        port = parsed.port
        parts = [part for part in parsed.path.split("/") if part]
    except ValueError as exc:
        raise DiscordConfigurationError("Discord webhook URL is invalid.") from exc
    if (
        parsed.scheme != "https"
        or parsed.hostname not in {"discord.com", "discordapp.com"}
        or parsed.username is not None
        or parsed.password is not None
        or port not in (None, 443)
        or parsed.query
        or parsed.fragment
        or len(parts) != 4
        or parts[:2] != ["api", "webhooks"]
        or not parts[2]
        or not parts[3]
    ):
        raise DiscordConfigurationError(
            "Use a standard HTTPS Discord webhook URL from discord.com."
        )
    return value


class DiscordWebhookStore:
    """Secure store that fails closed unless Windows Credential Manager is active."""

    def __init__(self, keyring_module: Any = None):
        self._keyring = keyring_module

    def _backend(self):
        if self._keyring is None:
            try:
                import keyring
                self._keyring = keyring
            except ImportError as exc:
                raise DiscordConfigurationError(
                    "Secure credential storage is unavailable."
                ) from exc
        try:
            backend = self._keyring.get_keyring()
            priority = getattr(backend, "priority", 0)
            module = backend.__class__.__module__
            if priority <= 0 or not (
                module.startswith("keyring.backends.Windows")
                or backend.__class__.__name__ == "WinVaultKeyring"
            ):
                raise DiscordConfigurationError(
                    "Zero Client requires Windows Credential Manager. No secure Windows credential backend is active."
                )
        except DiscordConfigurationError:
            raise
        except Exception as exc:
            raise DiscordConfigurationError(
                "Could not access Windows Credential Manager."
            ) from exc
        return self._keyring

    def save(self, webhook_url: str) -> None:
        value = validate_webhook_url(webhook_url)
        try:
            self._backend().set_password(SERVICE_NAME, ACCOUNT_NAME, value)
        except DiscordConfigurationError:
            raise
        except Exception as exc:
            raise DiscordConfigurationError(
                "The Discord webhook could not be saved securely."
            ) from exc

    def get(self) -> str | None:
        try:
            value = self._backend().get_password(SERVICE_NAME, ACCOUNT_NAME)
            return validate_webhook_url(value) if value else None
        except DiscordConfigurationError:
            raise
        except Exception as exc:
            raise DiscordConfigurationError(
                "The saved Discord webhook could not be read securely."
            ) from exc

    def delete(self) -> None:
        try:
            self._backend().delete_password(SERVICE_NAME, ACCOUNT_NAME)
        except DiscordConfigurationError:
            raise
        except Exception as exc:
            if "not found" not in str(exc).lower() and "credential" not in str(exc).lower():
                raise DiscordConfigurationError(
                    "The Discord webhook could not be removed securely."
                ) from exc


class DiscordWebhookClient:
    def __init__(self, store: DiscordWebhookStore | None = None, opener=urllib.request.urlopen):
        self.store = store or DiscordWebhookStore()
        self.opener = opener

    def send(self, content: str, timeout: int = 10) -> int:
        if not isinstance(content, str) or not content.strip() or len(content) > 2000:
            raise DiscordDeliveryError("Discord message must contain 1–2000 characters.")
        webhook = self.store.get()
        if not webhook:
            raise DiscordConfigurationError("Configure a Discord webhook before sending notifications.")
        request = urllib.request.Request(
            webhook,
            data=json.dumps({"content": content.strip(), "allowed_mentions": {"parse": []}}).encode("utf-8"),
            headers={"Content-Type": "application/json", "User-Agent": "ZeroClient"},
            method="POST",
        )
        try:
            with self.opener(request, timeout=timeout) as response:
                return int(getattr(response, "status", 204))
        except urllib.error.HTTPError as exc:
            if exc.code == 429:
                raise DiscordDeliveryError("Discord rate-limited the notification. Try again later.") from exc
            if exc.code in (401, 403, 404):
                raise DiscordDeliveryError(
                    "Discord rejected the webhook. Check the saved URL and regenerate it if it was revoked."
                ) from exc
            raise DiscordDeliveryError(
                f"Discord notification failed with HTTP {exc.code}."
            ) from exc
        except (OSError, TimeoutError) as exc:
            raise DiscordDeliveryError("Could not reach Discord. Check your connection and try again.") from exc
