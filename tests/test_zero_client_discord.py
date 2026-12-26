import json
import unittest

from zero_client_discord import (
    DiscordConfigurationError, DiscordDeliveryError, DiscordWebhookClient,
    DiscordWebhookStore, validate_webhook_url,
)


VALID = "https://discord.com/api/webhooks/123456789012345678/abcdefghijklmnopqrstuvwxyz"


class Backend:
    __module__ = "keyring.backends.Windows"

    def __init__(self):
        self.values = {}

    @property
    def priority(self):
        return 1

    def set_password(self, service, account, value):
        self.values[(service, account)] = value

    def get_password(self, service, account):
        return self.values.get((service, account))

    def delete_password(self, service, account):
        self.values.pop((service, account), None)


class Keyring:
    def __init__(self):
        self.backend = Backend()

    def get_keyring(self):
        return self.backend

    def set_password(self, *args):
        self.backend.set_password(*args)

    def get_password(self, *args):
        return self.backend.get_password(*args)

    def delete_password(self, *args):
        return self.backend.delete_password(*args)


class Response:
    status = 204

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return False


class DiscordWebhookTests(unittest.TestCase):
    def test_accepts_standard_discord_webhook_url(self):
        self.assertEqual(validate_webhook_url(VALID), VALID)

    def test_rejects_non_discord_and_insecure_urls(self):
        for value in (
            "http://discord.com/api/webhooks/1/token",
            "https://evil.example/api/webhooks/1/token",
            "https://discord.com.evil.example/api/webhooks/1/token",
            "https://user:pass@discord.com/api/webhooks/1/token",
            "https://discord.com/api/webhooks/1/token?x=1",
            "https://discord.com:invalid/api/webhooks/1/token",
        ):
            with self.subTest(value=value), self.assertRaises(DiscordConfigurationError):
                validate_webhook_url(value)

    def test_secret_is_stored_in_keyring_not_plain_text(self):
        keyring = Keyring()
        store = DiscordWebhookStore(keyring)
        store.save(VALID)
        self.assertEqual(store.get(), VALID)
        self.assertEqual(keyring.backend.values[("ZeroClient", "discord-webhook-url")], VALID)

    def test_send_posts_safe_payload_without_allowed_mentions(self):
        keyring = Keyring()
        store = DiscordWebhookStore(keyring)
        store.save(VALID)
        captured = {}

        def opener(request, timeout):
            captured["url"] = request.full_url
            captured["payload"] = json.loads(request.data.decode("utf-8"))
            captured["timeout"] = timeout
            return Response()

        client = DiscordWebhookClient(store, opener=opener)
        self.assertEqual(client.send("Catch detected"), 204)
        self.assertEqual(captured["url"], VALID)
        self.assertEqual(captured["payload"]["content"], "Catch detected")
        self.assertEqual(captured["payload"]["allowed_mentions"], {"parse": []})

    def test_rejects_empty_or_oversized_messages(self):
        client = DiscordWebhookClient(DiscordWebhookStore(Keyring()))
        with self.assertRaises(DiscordDeliveryError):
            client.send("")
        with self.assertRaises(DiscordDeliveryError):
            client.send("x" * 2001)


if __name__ == "__main__":
    unittest.main()
