"""OS-backed secret storage for local Study Agent integrations."""
from __future__ import annotations

import json
from typing import Any


SERVICE_NAME = "StudyAgent"


class CredentialStoreError(RuntimeError):
    """Raised when a secure operating-system credential store is unavailable."""


class CredentialStore:
    """Small wrapper around Python keyring; never falls back to plaintext files."""

    def __init__(self, backend: Any | None = None) -> None:
        if backend is None:
            try:
                import keyring
            except ImportError as exc:
                raise CredentialStoreError(
                    "Secure credential storage is unavailable. Install requirements.txt."
                ) from exc
            try:
                selected = keyring.get_keyring()
                backend_type = type(selected)
                backend_module = backend_type.__module__.casefold()
                backend_name = backend_type.__name__.casefold()
                known_os_backend = (
                    "winvaultkeyring" in backend_name
                    or "keyring.backends.windows" in backend_module
                    or "keychain" in backend_name
                    or "keyring.backends.macos" in backend_module
                    or "keyring.backends.secretservice" in backend_module
                    or "kwallet" in backend_module
                )
                if float(getattr(selected, "priority", 0)) <= 0 or not known_os_backend:
                    raise CredentialStoreError(
                        "No supported secure OS credential backend is configured. "
                        "Use Windows Credential Manager, macOS Keychain, KDE Wallet, or Secret Service. "
                        "Plaintext and fallback keyring backends are not accepted."
                    )
            except CredentialStoreError:
                raise
            except Exception as exc:
                raise CredentialStoreError(
                    f"Could not initialize the OS credential store: {type(exc).__name__}"
                ) from exc
            backend = keyring
        self._backend = backend

    def get_secret(self, name: str) -> str | None:
        try:
            value = self._backend.get_password(SERVICE_NAME, name)
        except Exception as exc:
            raise CredentialStoreError(
                f"Could not read credential {name!r}: {type(exc).__name__}"
            ) from exc
        return value if isinstance(value, str) and value else None

    def set_secret(self, name: str, value: str) -> None:
        if not isinstance(value, str) or not value:
            raise ValueError("Credential value must be a non-empty string.")
        try:
            self._backend.set_password(SERVICE_NAME, name, value)
        except Exception as exc:
            raise CredentialStoreError(
                f"Could not save credential {name!r}: {type(exc).__name__}"
            ) from exc

    def delete_secret(self, name: str) -> None:
        try:
            self._backend.delete_password(SERVICE_NAME, name)
        except Exception as exc:
            # keyring raises when the entry does not exist; absence is harmless.
            if type(exc).__name__ not in {"PasswordDeleteError", "KeyringError"}:
                raise CredentialStoreError(
                    f"Could not delete credential {name!r}: {type(exc).__name__}"
                ) from exc

    def get_json(self, name: str) -> dict[str, Any] | None:
        raw = self.get_secret(name)
        if raw is None:
            return None
        try:
            value = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise CredentialStoreError(
                f"Stored credential {name!r} is not valid JSON."
            ) from exc
        if not isinstance(value, dict):
            raise CredentialStoreError(
                f"Stored credential {name!r} must be a JSON object."
            )
        return value

    def set_json(self, name: str, value: dict[str, Any]) -> None:
        self.set_secret(name, json.dumps(value, ensure_ascii=False, separators=(",", ":")))
