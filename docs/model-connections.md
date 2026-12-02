# Local model connections

This experimental integration adds two separate routes:

- OpenAI Sign in with ChatGPT (SIWC) is an in-process Study Agent model provider. It uses the documented OAuth authorization-code + PKCE flow and public Responses API. It is never exposed through the generic local gateway.
- DeepSeek API Gateway is an OpenAI-compatible, loopback-only proxy backed only by the user's own DeepSeek API account. Other local clients can use it with a separate gateway key.

## Install

    python -m pip install -r requirements.txt

Credentials are stored through Python keyring in the operating system credential manager. There is no plaintext-file fallback. On Windows this should use Windows Credential Manager. PyJWT validates the OpenAI ID token against the published JWKS.

## Connect ChatGPT to Study Agent

1. Run:

       python -m integrations.openai_siwc connect

2. Complete authorization in the system browser. The callback listens on 127.0.0.1. The integration validates OAuth state, PKCE, ID-token signature, issuer, audience, expiry, nonce, and the chatgpt.tokens.use.direct scope before saving the connection.
3. Inspect the connection and account-specific model catalog:

       python -m integrations.openai_siwc status
       python -m integrations.openai_siwc models
       python -m integrations.openai_siwc test

4. In your ignored local config/providers.json, enable providers.openai_siwc and the openai-chatgpt-plan model. Set the model field to an exact slug returned by the models command. The checked-in example keeps this provider disabled by default.
5. The existing Study Agent ModelRouter can then select this provider.

Each SIWC inference request uses store=false and stream=true. A call succeeds only after response.completed. Expiring access tokens are refreshed with the rotating refresh token. The credential record remains in the OS credential manager. No SIWC token is exposed through the local Gateway.

To disconnect:

    python -m integrations.openai_siwc disconnect

## Start the DeepSeek localhost Gateway

Configure credentials:

    python -m integrations.deepseek_gateway configure

Enter your DeepSeek API key when prompted. The command stores it in the OS credential manager, generates a separate local Gateway key, and displays that key. To show it again:

    python -m integrations.deepseek_gateway show-key

Start the Gateway:

    python -m integrations.deepseek_gateway run

Default endpoints:

- Base URL: http://127.0.0.1:8003/v1
- Chat Completions: POST /v1/chat/completions
- Models: GET /v1/models
- Health: GET /health
- Allowed models: deepseek-flash and deepseek-v4-pro

Use this client configuration:

    Base URL: http://127.0.0.1:8003/v1
    API Key:  <the local Gateway key>
    Model:    deepseek-flash

The Gateway forwards JSON and SSE streaming requests to the official DeepSeek API. It requests usage metadata for streamed calls and records upstream token counts in the configured token-usage log. It does not pool accounts or create a virtual subscription balance.

## Security and scope

- The server refuses non-loopback bind addresses.
- It requires a Gateway Bearer key separate from the upstream DeepSeek API key.
- It accepts only the two allowlisted DeepSeek model IDs.
- It rejects arbitrary upstream URLs and never accepts ChatGPT credentials.
- It does not enable browser CORS.
- Request and response sizes are bounded; prompts and authorization headers are not logged.
- This is a single-user local development gateway, not a multi-user or internet-facing service.
- The Gateway does not expose ChatGPT SIWC tokens or act as an OpenAI subscription proxy.

Optional environment overrides: DEEPSEEK_API_KEY, STUDY_AGENT_GATEWAY_API_KEY, STUDY_AGENT_GATEWAY_HOST (loopback only), STUDY_AGENT_GATEWAY_PORT (default 8003), and STUDY_AGENT_GATEWAY_TIMEOUT (default 180 seconds).

## Current limitations

- The SIWC model client consumes the required upstream stream and returns completed text through the existing synchronous ModelClient interface.
- The Gateway is DeepSeek-only and single-key. It does not yet implement customer accounts, per-client quotas, billing, or account pools.
- DeepSeek usage is taken from upstream usage fields; it is not a conversion of ChatGPT subscription use into Token credits.
