"""Optional OpenAI Responses API assistant for Zero Client.

API credentials are stored in the operating-system credential store through keyring,
never in the application settings JSON or logs. The feature is entirely optional.
"""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any

SERVICE_NAME = "ZeroClient"
ACCOUNT_NAME = "openai-api-key"
API_URL = "https://api.openai.com/v1/responses"
DEFAULT_MODEL = "gpt-6.3-astra"


class AIConfigurationError(RuntimeError):
    pass


class AIRequestError(RuntimeError):
    pass


class AIKeyStore:
    """Small keyring wrapper. Fails closed if no secure backend is available."""

    def __init__(self, keyring_module: Any = None):
        self._keyring = keyring_module

    def _backend(self):
        if self._keyring is None:
            try:
                import keyring
                self._keyring = keyring
            except ImportError as exc:
                raise AIConfigurationError(
                    "Secure credential storage is unavailable. Install the app's requirements."
                ) from exc
        try:
            backend = self._keyring.get_keyring()
            priority = getattr(backend, "priority", 0)
            backend_module = backend.__class__.__module__
            if priority <= 0 or not (backend_module.startswith("keyring.backends.Windows") or backend.__class__.__name__ == "WinVaultKeyring"):
                raise AIConfigurationError(
                    "Zero Client requires Windows Credential Manager. No secure Windows credential backend is active."
                )
        except AIConfigurationError:
            raise
        except Exception as exc:
            raise AIConfigurationError("Could not access the secure credential store.") from exc
        return self._keyring

    def save(self, api_key: str) -> None:
        value = api_key.strip()
        if not value or not value.startswith("sk-"):
            raise AIConfigurationError("Enter a valid-looking OpenAI API key beginning with sk-.")
        try:
            self._backend().set_password(SERVICE_NAME, ACCOUNT_NAME, value)
        except AIConfigurationError:
            raise
        except Exception as exc:
            raise AIConfigurationError("The API key could not be saved securely.") from exc

    def get(self) -> str | None:
        try:
            return self._backend().get_password(SERVICE_NAME, ACCOUNT_NAME)
        except AIConfigurationError:
            raise
        except Exception as exc:
            raise AIConfigurationError("The saved API key could not be read securely.") from exc

    def delete(self) -> None:
        try:
            self._backend().delete_password(SERVICE_NAME, ACCOUNT_NAME)
        except AIConfigurationError:
            raise
        except Exception as exc:
            # keyring raises when no entry exists; removal remains idempotent.
            if "not found" not in str(exc).lower() and "credential" not in str(exc).lower():
                raise AIConfigurationError("The saved API key could not be removed securely.") from exc


class OpenAIAssistant:
    """General-purpose assistant using OpenAI web search for current information."""

    def __init__(self, key_store: AIKeyStore | None = None, model: str = DEFAULT_MODEL,
                 opener=urllib.request.urlopen):
        self.key_store = key_store or AIKeyStore()
        self.model = model
        self.opener = opener

    def ask(self, history: list[dict[str, str]], question: str,
            timeout: int = 75) -> dict[str, Any]:
        api_key = self.key_store.get()
        if not api_key:
            raise AIConfigurationError("AI is not configured. Add an API key in Settings to enable it.")
        clean_history = []
        for item in history[-12:]:
            role = item.get("role")
            content = item.get("content", "")
            if role in ("user", "assistant") and isinstance(content, str):
                clean_history.append({"role": role, "content": content[:12000]})
        clean_history.append({"role": "user", "content": question[:12000]})
        payload = {
            "model": self.model,
            "instructions": (
                "You are Zero Client's helpful, friendly assistant. Answer general questions, "
                "not only Fisch questions. For current or factual questions, use web search, "
                "prefer reliable sources, cite sources in your answer, and distinguish facts "
                "from uncertainty. Never claim to have performed actions you did not perform."
            ),
            "tools": [{"type": "web_search", "search_context_size": "high"}],
            "max_tool_calls": 4,
            "reasoning": {"effort": "high"},
            "input": clean_history,
        }
        request = urllib.request.Request(
            API_URL,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": "Bearer " + api_key,
                "Content-Type": "application/json",
                "User-Agent": "ZeroClient",
            },
            method="POST",
        )
        try:
            with self.opener(request, timeout=timeout) as response:
                data = json.loads(response.read().decode("utf-8"))
        except urllib.error.HTTPError as exc:
            # Do not include request headers or credentials in error messages.
            if exc.code in (401, 403):
                raise AIConfigurationError(
                    "The API key was rejected. Check it in Settings or replace it."
                ) from None
            if exc.code == 429:
                raise AIRequestError(
                    "The AI provider reported a usage limit or billing restriction."
                ) from None
            raise AIRequestError(f"The AI provider returned HTTP {exc.code}.") from None
        except (urllib.error.URLError, TimeoutError, OSError):
            raise AIRequestError("Could not reach the AI provider. Check your internet connection.") from None
        except (json.JSONDecodeError, UnicodeDecodeError):
            raise AIRequestError("The AI provider returned an unreadable response.") from None

        answer_parts: list[str] = []
        sources: list[dict[str, str]] = []
        for item in data.get("output", []):
            if item.get("type") != "message":
                continue
            for part in item.get("content", []):
                if part.get("type") == "output_text":
                    answer_parts.append(part.get("text", ""))
                    for annotation in part.get("annotations", []):
                        if annotation.get("type") == "url_citation":
                            url = annotation.get("url", "")
                            title = annotation.get("title") or url
                            if url.startswith(("https://", "http://")):
                                sources.append({"title": title, "url": url})
        answer = "\n".join(part for part in answer_parts if part).strip()
        if not answer:
            raise AIRequestError("The assistant returned no readable answer. Please try again.")
        # Preserve order while deduplicating URLs.
        unique_sources = []
        seen = set()
        for source in sources:
            if source["url"] not in seen:
                seen.add(source["url"])
                unique_sources.append(source)
        return {"answer": answer, "sources": unique_sources}
