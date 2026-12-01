"""Official Sign in with ChatGPT (SIWC) connection for the local Study Agent.

This module uses the documented OAuth authorization-code + PKCE flow and the
public Responses API. It is deliberately not exposed through the generic
localhost model gateway.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import re
import secrets
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from typing import Any

from .credential_store import CredentialStore, CredentialStoreError


OPENID_CONFIGURATION_URL = "https://auth.openai.com/.well-known/openid-configuration"
AUTHORIZATION_ENDPOINT = "https://auth.openai.com/api/accounts/authorize"
TOKEN_ENDPOINT = "https://auth.openai.com/api/accounts/oauth/token"
ISSUER = "https://auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
AUTHORIZATION_CLIENT_ID = "dynamic_agent_client"
CREDENTIAL_NAME = "openai_siwc_account"
REGISTRATION_NAME = "openai_siwc_registration"
PENDING_CLIENT_ID_NAME = "openai_siwc_pending_client_id"
HOST_ID_NAME = "openai_siwc_host_id"
REQUIRED_SCOPES = {
    "openid",
    "profile",
    "email",
    "offline_access",
    "resource.invoke",
    "chatgpt.tokens.use.direct",
}
_REFRESH_LOCK = threading.Lock()


def _b64url(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode("ascii")


def _post_form(url: str, values: dict[str, str], timeout: int = 30) -> dict[str, Any]:
    request = urllib.request.Request(
        url,
        data=urllib.parse.urlencode(values).encode("ascii"),
        headers={"Content-Type": "application/x-www-form-urlencoded", "Accept": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read(1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        # OAuth error codes/descriptions are useful for diagnosing rejected grants.
        # Parse only the standard error fields and redact token/code-like values;
        # never print the raw response body.
        try:
            error_payload = json.loads(exc.read(64 * 1024).decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError, OSError):
            error_payload = {}
        detail_parts = []
        if isinstance(error_payload, dict):
            error_code = error_payload.get("error")
            if isinstance(error_code, str) and re.fullmatch(r"[A-Za-z0-9_.-]{1,64}", error_code):
                detail_parts.append(error_code)
            description = error_payload.get("error_description")
            if isinstance(description, str):
                description = re.sub(
                    r"(?i)\\b(access_token|refresh_token|id_token|client_secret|code_verifier|authorization_code)\\b\\s*[:=]\\s*[^\\s,;]+",
                    r"\\1=[redacted]",
                    description,
                )
                description = re.sub(r"\\b[A-Za-z0-9_-]{48,}\\b", "[redacted]", description)
                description = " ".join(description.split())[:240]
                if description:
                    detail_parts.append(description)
        detail = f" ({': '.join(detail_parts)})" if detail_parts else ""
        raise RuntimeError(
            f"OpenAI OAuth request failed with HTTP {exc.code}{detail}."
        ) from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"OpenAI OAuth request failed: {type(exc).__name__}.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("OpenAI OAuth returned an invalid response.")
    return payload


def _get_json(url: str, token: str | None = None, timeout: int = 30) -> dict[str, Any]:
    headers = {"Accept": "application/json"}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    request = urllib.request.Request(url, headers=headers, method="GET")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            payload = json.loads(response.read(2 * 1024 * 1024).decode("utf-8"))
    except urllib.error.HTTPError as exc:
        raise RuntimeError(f"OpenAI request failed with HTTP {exc.code}.") from exc
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as exc:
        raise RuntimeError(f"OpenAI request failed: {type(exc).__name__}.") from exc
    if not isinstance(payload, dict):
        raise RuntimeError("OpenAI returned an invalid JSON object.")
    return payload


class ChatGPTCredentialManager:
    """Owns one local ChatGPT account connection and its rotating tokens."""

    def __init__(self, store: CredentialStore | None = None) -> None:
        self.store = store or CredentialStore()

    def _host_id(self) -> str:
        existing = self.store.get_secret(HOST_ID_NAME)
        if existing:
            return existing
        host_id = f"urn:uuid:{uuid.uuid4()}"
        self.store.set_secret(HOST_ID_NAME, host_id)
        return host_id

    def account(self) -> dict[str, Any] | None:
        return self.store.get_json(CREDENTIAL_NAME)

    def registration(self) -> dict[str, Any] | None:
        return self.store.get_json(REGISTRATION_NAME)

    def status(self) -> dict[str, Any]:
        account = self.account()
        registration = self.registration()
        if not account:
            return {
                "connected": False,
                "registered": bool(registration),
                "email": (registration or {}).get("email"),
            }
        scopes = set(account.get("scopes", []))
        return {
            "connected": True,
            "email": account.get("email"),
            "client_id": account.get("client_id"),
            "expires_at": account.get("expires_at"),
            "plan_usage_enabled": "chatgpt.tokens.use.direct" in scopes,
        }

    def _openid_configuration(self) -> dict[str, Any]:
        return _get_json(OPENID_CONFIGURATION_URL)

    def connect(self, *, timeout_seconds: int = 300) -> dict[str, Any]:
        """Open the system browser, handle the loopback callback, validate and save."""
        account = self.account()
        registration = self.registration()
        pending_client_id = self.store.get_secret(PENDING_CLIENT_ID_NAME)
        discovery = self._openid_configuration()
        issuer = discovery.get("issuer")
        if issuer != ISSUER:
            raise RuntimeError("OpenAI OIDC discovery returned an unexpected issuer.")
        authorization_endpoint = AUTHORIZATION_ENDPOINT
        token_endpoint = TOKEN_ENDPOINT

        state = secrets.token_urlsafe(32)
        nonce = secrets.token_urlsafe(32)
        verifier = _b64url(secrets.token_bytes(48))
        challenge = _b64url(hashlib.sha256(verifier.encode("ascii")).digest())
        host_id = self._host_id()
        is_new_registration = not (account or registration or pending_client_id)
        requested_client_id = (
            AUTHORIZATION_CLIENT_ID
            if is_new_registration
            else str(
                (account or registration or {}).get("client_id")
                or pending_client_id
            )
        )
        callback_result: dict[str, str] = {}

        class CallbackHandler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 - stdlib handler contract
                parsed = urllib.parse.urlparse(self.path)
                if parsed.path != "/auth/callback":
                    self.send_error(404)
                    return
                if self.headers.get("Host") != f"127.0.0.1:{server.server_port}":
                    self.send_error(400, "Invalid callback Host header")
                    return
                values = urllib.parse.parse_qs(parsed.query, keep_blank_values=True)
                callback_state = values.get("state", [""])[0]
                if callback_state != state:
                    self.send_error(400, "OAuth state validation failed")
                    return
                callback_result.update({
                    key: entries[0] for key, entries in values.items() if entries
                })
                page = (
                    "<!doctype html><html><head><meta charset='utf-8'></head>"
                    "<body><h2>Study Agent sign-in callback received.</h2>"
                    "<p>Return to the Study Agent terminal to finish validation.</p></body></html>"
                ).encode("utf-8")
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(page)))
                self.send_header("Cache-Control", "no-store")
                self.end_headers()
                self.wfile.write(page)

            def log_message(self, _format, *_args):
                return

        server = HTTPServer(("127.0.0.1", 0), CallbackHandler)
        server.timeout = 0.5
        redirect_uri = f"http://127.0.0.1:{server.server_port}/auth/callback"
        params = {
            "client_id": requested_client_id,
            "response_type": "code",
            "redirect_uri": redirect_uri,
            "scope": " ".join(sorted(REQUIRED_SCOPES)),
            "resource": RESOURCE,
            "state": state,
            "nonce": nonce,
            "code_challenge_method": "S256",
            "code_challenge": challenge,
            "ext_agent_host_id": host_id,
        }
        if is_new_registration:
            params["agent_name_hint"] = "Study Agent"
        else:
            if account and account.get("id_token"):
                params["id_token_hint"] = str(account["id_token"])
            email_hint = (account or registration or {}).get("email")
            if email_hint:
                params["login_hint"] = str(email_hint)
        authorization_url = authorization_endpoint + "?" + urllib.parse.urlencode(params)
        try:
            if not webbrowser.open(authorization_url):
                print("Could not open the browser automatically. Open this URL manually:")
                print(authorization_url)
            deadline = time.monotonic() + max(30, int(timeout_seconds))
            while not callback_result and time.monotonic() < deadline:
                server.handle_request()
            if not callback_result:
                raise TimeoutError("Timed out waiting for the OpenAI sign-in callback.")
        finally:
            server.server_close()

        if callback_result.get("state") != state:
            raise RuntimeError("OpenAI OAuth state validation failed.")
        if callback_result.get("error"):
            error = callback_result["error"]
            raise RuntimeError(f"OpenAI sign-in was not completed ({error}).")
        code = callback_result.get("code", "")
        if not code:
            raise RuntimeError("OpenAI sign-in callback did not contain an authorization code.")

        issued_client_id = callback_result.get("client_id") or requested_client_id
        if is_new_registration and issued_client_id == AUTHORIZATION_CLIENT_ID:
            raise RuntimeError("OpenAI did not issue a registered client ID.")
        if not is_new_registration and issued_client_id != requested_client_id:
            raise RuntimeError("OpenAI callback changed the existing client registration.")

        if is_new_registration:
            # Retain the issued ID immediately so an expired/invalid one-time code
            # can be retried without registering a duplicate client.
            self.store.set_secret(PENDING_CLIENT_ID_NAME, issued_client_id)

        tokens = _post_form(token_endpoint, {
            "grant_type": "authorization_code",
            "client_id": issued_client_id,
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": redirect_uri,
            "resource": RESOURCE,
        })
        return self._validate_and_save(
            tokens,
            issuer=str(issuer),
            client_id=issued_client_id,
            nonce=nonce,
            host_id=host_id,
            previous=account,
            previous_registration=registration,
        )

    def _validate_and_save(
        self,
        tokens: dict[str, Any],
        *,
        issuer: str,
        client_id: str,
        nonce: str,
        host_id: str,
        previous: dict[str, Any] | None,
        previous_registration: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        access_token = tokens.get("access_token")
        refresh_token = tokens.get("refresh_token") or (previous or {}).get("refresh_token")
        id_token = tokens.get("id_token")
        if not all(isinstance(value, str) and value for value in (access_token, refresh_token, id_token)):
            raise RuntimeError("OpenAI token response is missing required token fields.")
        scopes_raw = tokens.get("scope", "")
        scopes = set(str(scopes_raw).split()) if scopes_raw else set((previous or {}).get("scopes", []))
        if not REQUIRED_SCOPES.issubset(scopes):
            missing = sorted(REQUIRED_SCOPES - scopes)
            raise RuntimeError("ChatGPT plan usage was not authorized; missing scopes: " + ", ".join(missing))

        try:
            import jwt
            discovery = self._openid_configuration()
            jwks_uri = discovery.get("jwks_uri")
            if not isinstance(jwks_uri, str) or not jwks_uri.startswith("https://"):
                raise RuntimeError("OpenAI OIDC discovery has no valid JWKS endpoint.")
            jwks = jwt.PyJWKClient(jwks_uri)
            signing_key = jwks.get_signing_key_from_jwt(id_token)
            claims = jwt.decode(
                id_token,
                signing_key.key,
                algorithms=discovery.get("id_token_signing_alg_values_supported", ["RS256"]),
                audience=client_id,
                issuer=issuer,
                options={"require": ["exp", "iat", "iss", "sub", "aud"]},
            )
        except ImportError as exc:
            raise RuntimeError("Install PyJWT[crypto] to validate the OpenAI ID token.") from exc
        except Exception as exc:
            if isinstance(exc, RuntimeError):
                raise
            raise RuntimeError(f"OpenAI ID-token validation failed: {type(exc).__name__}.") from exc
        if claims.get("nonce") != nonce:
            raise RuntimeError("OpenAI ID-token nonce validation failed.")
        subject = str(claims.get("sub", ""))
        if not subject:
            raise RuntimeError("OpenAI ID token has no subject.")
        expected_subject = (previous or previous_registration or {}).get("subject")
        if expected_subject and str(expected_subject) != subject:
            raise RuntimeError("The newly authorized ChatGPT account does not match the selected account.")

        now = int(time.time())
        expires_in = int(tokens.get("expires_in", 3600))
        credential = {
            "issuer": issuer,
            "subject": subject,
            "email": claims.get("email"),
            "client_id": client_id,
            "ext_agent_host_id": host_id,
            "id_token": id_token,
            "access_token": access_token,
            "refresh_token": refresh_token,
            "token_type": tokens.get("token_type", "Bearer"),
            "expires_at": now + max(60, expires_in),
            "earliest_refresh_at": (
                int(tokens["earliest_refresh_at"])
                if isinstance(tokens.get("earliest_refresh_at"), (int, float))
                and not isinstance(tokens.get("earliest_refresh_at"), bool)
                else None
            ),
            "scopes": sorted(scopes),
            "saved_at": now,
        }
        self.store.set_json(CREDENTIAL_NAME, credential)
        self.store.set_json(REGISTRATION_NAME, {
            "client_id": client_id,
            "subject": subject,
            "email": claims.get("email"),
        })
        self.store.delete_secret(PENDING_CLIENT_ID_NAME)
        return self.status()

    def access_token(self, *, refresh_margin_seconds: int = 120) -> str:
        with _REFRESH_LOCK:
            account = self.account()
            if not account:
                raise RuntimeError("ChatGPT is not connected. Run: python -m integrations.openai_siwc connect")
            scopes = set(account.get("scopes", []))
            if "chatgpt.tokens.use.direct" not in scopes:
                raise RuntimeError("The saved ChatGPT connection does not grant plan usage.")
            now = int(time.time())
            expires_at = int(account.get("expires_at", 0))
            earliest_refresh_at = account.get("earliest_refresh_at")
            earliest_refresh_at = (
                int(earliest_refresh_at)
                if isinstance(earliest_refresh_at, (int, float))
                and not isinstance(earliest_refresh_at, bool)
                else 0
            )
            refresh_at = max(expires_at - refresh_margin_seconds, earliest_refresh_at)
            if now >= min(refresh_at, expires_at):
                account = self._refresh(account)
            token = account.get("access_token")
            if not isinstance(token, str) or not token:
                raise RuntimeError("The saved ChatGPT access token is unavailable.")
            return token

    def _refresh(self, account: dict[str, Any]) -> dict[str, Any]:
        endpoint = TOKEN_ENDPOINT
        refresh_token = account.get("refresh_token")
        if not isinstance(refresh_token, str) or not refresh_token:
            raise RuntimeError("ChatGPT session cannot be refreshed; sign in again.")
        try:
            tokens = _post_form(endpoint, {
                "grant_type": "refresh_token",
                "client_id": str(account["client_id"]),
                "refresh_token": refresh_token,
                "resource": RESOURCE,
            })
        except RuntimeError as exc:
            raise RuntimeError("ChatGPT session refresh failed; sign in again if the session expired.") from exc
        new_access = tokens.get("access_token")
        if not isinstance(new_access, str) or not new_access:
            raise RuntimeError("OpenAI refresh response did not contain an access token.")
        now = int(time.time())
        updated = dict(account)
        updated["access_token"] = new_access
        updated["refresh_token"] = tokens.get("refresh_token") or refresh_token
        updated["id_token"] = tokens.get("id_token") or account.get("id_token")
        updated["expires_at"] = now + max(60, int(tokens.get("expires_in", 3600)))
        updated["earliest_refresh_at"] = (
            int(tokens["earliest_refresh_at"])
            if isinstance(tokens.get("earliest_refresh_at"), (int, float))
            and not isinstance(tokens.get("earliest_refresh_at"), bool)
            else account.get("earliest_refresh_at")
        )
        updated["saved_at"] = now
        if tokens.get("scope"):
            scopes = set(str(tokens["scope"]).split())
            if "chatgpt.tokens.use.direct" not in scopes:
                raise RuntimeError("Refreshed ChatGPT session no longer grants plan usage.")
            updated["scopes"] = sorted(scopes)
        self.store.set_json(CREDENTIAL_NAME, updated)
        return updated

    def list_models(self) -> list[dict[str, str]]:
        payload = _get_json(RESOURCE + "/models", self.access_token())
        entries = payload.get("models", [])
        if not isinstance(entries, list):
            raise RuntimeError("OpenAI model catalog response is invalid.")
        return [
            {"id": str(item["slug"]), "name": str(item.get("display_name", item["slug"]))}
            for item in entries
            if isinstance(item, dict)
            and item.get("visibility") == "list"
            and isinstance(item.get("slug"), str)
        ]

    def disconnect(self) -> None:
        account = self.account()
        if not account:
            return
        revocation_error = None
        try:
            discovery = self._openid_configuration()
            endpoint = discovery.get("revocation_endpoint")
            if isinstance(endpoint, str) and account.get("refresh_token"):
                request = urllib.request.Request(
                    endpoint,
                    data=urllib.parse.urlencode({
                        "token": str(account["refresh_token"]),
                        "token_type_hint": "refresh_token",
                        "client_id": str(account["client_id"]),
                    }).encode("ascii"),
                    headers={"Content-Type": "application/x-www-form-urlencoded"},
                    method="POST",
                )
                # The documented revocation endpoint returns an empty HTTP 200 body.
                with urllib.request.urlopen(request, timeout=30) as response:
                    if response.status != 200:
                        raise RuntimeError(f"HTTP {response.status}")
        except Exception as exc:
            revocation_error = type(exc).__name__
        finally:
            # Always remove local credentials, even when remote revocation cannot be confirmed.
            self.store.delete_secret(CREDENTIAL_NAME)
        if revocation_error:
            raise RuntimeError(
                "Local ChatGPT credentials were cleared, but remote session revocation "
                f"was not confirmed ({revocation_error}). You can disconnect the app in ChatGPT Settings."
            )


class OpenAISiwcClient:
    """ModelClient-compatible wrapper over the SIWC Responses streaming API."""

    def __init__(self, *, model: str, usage_recorder=None, timeout: int = 180) -> None:
        self.model = model
        self.usage_recorder = usage_recorder
        self.timeout = max(10, int(timeout))
        self.credentials = ChatGPTCredentialManager()

    def _record_usage(self, status: str, usage: dict[str, Any] | None, started: float, error: str | None = None) -> None:
        if self.usage_recorder is None:
            return
        try:
            from core.context_management import current_context
            context = current_context()
            self.usage_recorder.record(
                provider="openai_siwc",
                model=self.model,
                status=status,
                usage=usage,
                elapsed_seconds=max(0.0, time.perf_counter() - started),
                error_type=error,
                role_id=context.role_id if context else None,
                user_id=context.user_id if context else None,
                task_id=context.task_id if context else None,
            )
        except Exception:
            # Telemetry is best-effort and must not fail the inference request.
            return

    def generate(
        self,
        system_prompt: str,
        user_prompt: str,
        json_mode: bool = False,
        reasoning_effort: str | None = None,
    ) -> str:
        started = time.perf_counter()
        access_token = self.credentials.access_token()
        payload: dict[str, Any] = {
            "model": self.model,
            "instructions": str(system_prompt or ""),
            "input": [{"role": "user", "content": str(user_prompt or "")}],
            "store": False,
            "stream": True,
        }
        if json_mode:
            payload["text"] = {"format": {"type": "json_object"}}
        if reasoning_effort:
            payload["reasoning"] = {"effort": reasoning_effort}
        request = urllib.request.Request(
            RESOURCE + "/responses",
            data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Accept": "text/event-stream",
                "Authorization": f"Bearer {access_token}",
            },
            method="POST",
        )
        output: list[str] = []
        usage: dict[str, Any] | None = None
        completed = False
        try:
            with urllib.request.urlopen(request, timeout=self.timeout) as response:
                for raw_line in response:
                    line = raw_line.decode("utf-8", errors="replace").strip()
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if not data or data == "[DONE]":
                        continue
                    try:
                        event = json.loads(data)
                    except json.JSONDecodeError:
                        continue
                    if not isinstance(event, dict):
                        continue
                    event_type = event.get("type")
                    if event_type == "response.output_text.delta":
                        delta = event.get("delta")
                        if isinstance(delta, str):
                            output.append(delta)
                    elif event_type == "response.completed":
                        completed = True
                        response_data = event.get("response", {})
                        if isinstance(response_data, dict) and isinstance(response_data.get("usage"), dict):
                            usage = response_data["usage"]
                    elif event_type in {"response.failed", "response.incomplete", "error"}:
                        error_data = event.get("response", {}).get("error", {}) if isinstance(event.get("response"), dict) else {}
                        code = error_data.get("code") if isinstance(error_data, dict) else None
                        message = str(code or event_type)
                        raise RuntimeError(f"ChatGPT inference did not complete ({message}).")
        except urllib.error.HTTPError as exc:
            self._record_usage("error", None, started, "HTTPError")
            raise RuntimeError(f"ChatGPT inference failed with HTTP {exc.code}.") from exc
        except (urllib.error.URLError, TimeoutError) as exc:
            self._record_usage("error", None, started, type(exc).__name__)
            raise RuntimeError(f"ChatGPT inference failed: {type(exc).__name__}.") from exc
        except Exception as exc:
            self._record_usage("error", None, started, type(exc).__name__)
            raise
        if not completed:
            self._record_usage("incomplete", None, started, "IncompleteStream")
            raise RuntimeError("ChatGPT stream ended before response.completed.")
        self._record_usage("success", usage, started)
        return "".join(output)


def main() -> int:
    parser = argparse.ArgumentParser(description="Manage the local Sign in with ChatGPT connection.")
    parser.add_argument("command", choices=("connect", "status", "models", "disconnect", "test"))
    parser.add_argument("--model", default=None, help="Model slug for the test command.")
    args = parser.parse_args()
    manager = ChatGPTCredentialManager()
    if args.command == "connect":
        result = manager.connect()
        print(f"Connected: {result.get('email') or 'ChatGPT account'}")
        print("ChatGPT plan usage scope: enabled")
    elif args.command == "status":
        print(json.dumps(manager.status(), ensure_ascii=False, indent=2))
    elif args.command == "models":
        print(json.dumps(manager.list_models(), ensure_ascii=False, indent=2))
    elif args.command == "disconnect":
        manager.disconnect()
        print("Local ChatGPT connection removed (remote revocation attempted).")
    elif args.command == "test":
        models = manager.list_models()
        model = args.model or (models[0]["id"] if models else None)
        if not model:
            raise RuntimeError("No models are available to this ChatGPT account.")
        answer = OpenAISiwcClient(model=model).generate(
            "You are a concise connection test.",
            "Reply with exactly: Study Agent SIWC connection OK.",
        )
        print(answer)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
