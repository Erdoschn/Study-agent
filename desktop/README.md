# Study Agent Desktop (Electron + React + TypeScript)

This directory contains the Windows desktop client. Electron owns the desktop window and starts the existing Python Study Agent API as a managed sidecar. The Agent core remains Python; the interface is React and TypeScript.

## Requirements

- Windows 10/11 x64
- Node.js 24 LTS (or newer)
- Python 3.11 or newer for development and packaging
- A configured OpenAI-compatible Provider for model requests

## Development

For normal feature testing, use the development app rather than rebuilding or downloading the installer after every change.

Run from the repository root:

```powershell
py -3.12 -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip install -r desktop/requirements-build.txt
```

Install the frontend dependencies once, then launch the development app:

```powershell
cd desktop
npm install
npm run typecheck
npm run dev
```

Electron Forge + Vite serves the React renderer with hot reload. Renderer changes usually appear without rebuilding an installer. Electron main/preload changes are rebuilt by Forge; restart the Electron process when a main-process change is not picked up. Python changes are loaded from the source checkout, not a PyInstaller executable; use **Settings → Restart Python backend** after changing Python code.

Development mode uses a separate user-data directory: `%APPDATA%\\Study Agent Dev`. The installed app continues to use `%APPDATA%\\Study Agent`. To override the development directory, set `STUDY_AGENT_DEV_USER_DATA_DIR` before launching. This keeps test chat history, Provider credentials, logs and caches separate from the installed app.

Provider configuration is separate between the two profiles. Add a Provider once in the development app's Settings before testing; do not copy or overwrite the installed app's configuration.

The development Electron main process starts `examples.study_agent_unified_api` using the active Python environment. The packaged app instead starts the PyInstaller backend executable. Both run the same Python source, but packaging-specific behavior still requires a packaged smoke test.

## Conversation workspaces and display scaling

Each conversation can be bound to its own user-selected folder from the folder control in the chat header. The binding is stored by Profile + conversation ID and restored when the conversation is reopened.

- Uploaded course materials are copied into the workspace's `materials/` folder.
- The Agent can list the workspace, read text/PDF/Office documents, create subfolders, and write text files through restricted tools.
- Generated notes, handouts, and code should be saved under `outputs/` by default.
- Tool paths are relative to the selected workspace. Absolute paths, parent traversal, `.git`, and paths escaping through symlinks are rejected. Shell and arbitrary code execution are not exposed.
- Choosing another workspace does not move or delete the previous folder. Clearing a binding also leaves the files untouched.

The `A− / percentage / A+` controls in the chat header scale the entire desktop interface, including text, Markdown, code blocks, and dialogs. The 80%–150% setting is saved in the current Electron user profile and restored on the next launch.

## Windows workspace and ACL safety

The Windows development commands run a read-only ACL preflight before Electron starts or the Windows package is built:

```powershell
npm run preflight:windows
npm start
```

The check inspects the repository checkout, desktop directory, Electron executable (when installed), and Node executable for a Low Mandatory Integrity label. If one is found, startup stops before Electron is launched. This avoids the silent `EXCEPTION_BREAKPOINT` failure seen when an external `workspace-write` sandbox labels a development checkout as Low Integrity. The preflight never edits ACLs, removes SIDs, or resets permissions.

The Squirrel.Windows installer keeps the installed application under a separate per-user `%LOCALAPPDATA%\StudyAgent` directory; application settings and runtime data stay under `%APPDATA%\Study Agent`. Do not choose either location, or a parent directory containing them, as a Coder workspace. The Electron process passes these protected roots to the Python sidecar, and Coder rejects overlapping workspace paths.

Coder's Docker sandbox creates its disposable staging copy under the operating system's temporary directory, outside the selected workspace, and bind-mounts that copy read-only. If the configured temporary directory is itself inside the workspace, secure execution is refused instead of creating sandbox artifacts in the project. No Windows ACL changes are needed for normal Coder execution.

For a checkout already marked Low Integrity by another application, use that application's supported workspace repair process or move to a clean checkout outside the managed workspace. Study Agent deliberately does not try to repair third-party ACLs automatically because inherited deny rules and custom SIDs cannot safely be inferred or removed by a generic installer.

Squirrel.Windows uses the user's Local AppData directory for per-user installation: [Squirrel.Windows installation process](https://github.com/Squirrel/Squirrel.Windows/blob/develop/docs/using/install-process.md).

## Configure a model Provider

On first launch the app creates a per-user `providers.json`. Open **Settings → Open config file** and add your Provider and Model. Example:

```json
{
  "debug": false,
  "web_model_enabled": false,
  "providers": {
    "my-provider": {
      "type": "openai_compatible",
      "base_url": "https://api.example.com/v1",
      "api_key": "YOUR_API_KEY",
      "enabled": true
    }
  },
  "models": {
    "my-model": {
      "provider": "my-provider",
      "model": "MODEL_ID_FROM_PROVIDER",
      "enabled": true,
      "paid": false
    }
  }
}
```

Replace the example endpoint, API key and upstream model ID with the actual values from your Provider. Save the file, then click **Restart Python backend** and **Refresh model list** in the desktop app. Provider settings are read at backend startup. The desktop runtime defaults to API-only mode and does not start browser automation.

User configuration and runtime data are stored in Electron's per-user application data directory (normally `%APPDATA%\Study Agent\`). The settings panel opens the exact config, data and log paths. The local API key used between Electron and Python is temporary and is not written to disk.

## Build the Windows installer

Activate the Python virtual environment and install the build requirements once:

```powershell
python -m pip install -r desktop/requirements-build.txt
```

Then run from the repository root. Node.js 24 LTS is recommended because the current Electron 45 release embeds Node 24:

```powershell
cd desktop
npm install
npm run make:win
```

This runs PyInstaller first to create an onedir Python sidecar, then Electron Forge creates the Windows installer and ZIP package. Build outputs are written under `desktop/out/make/`. The Squirrel installer is normally under `desktop/out/make/squirrel.windows/x64/`.

For a packaged application directory without creating the installer:

```powershell
npm run build:backend
npm run package:win
```

## Runtime behavior

- Closing the main window hides the application to the system tray. Use the tray menu's **Quit** command to stop Python and exit.
- The Python API binds to `127.0.0.1` on a dynamically selected port.
- Provider credentials are read by Python from the per-user `providers.json`; they are not passed to the Renderer.
- Chat history is stored in Electron's local application storage and partitioned by local username.
- Knowledge graphs and model capability cache are stored in the configured data directory.
- API-only document attachments are extracted locally. Image attachments are not supported as visual input in API-only mode.
- The old browser UI remains in the repository for development and compatibility, but the desktop build uses its own bundled React interface.

## Import existing browser chat history

Before moving to the desktop app, start the old local browser UI and use **Export current user history** in its left sidebar. In the desktop app, open **Settings → Import history** and select the downloaded JSON file. The import is merged into the currently selected local Profile.

## Troubleshooting

1. Open **Settings → Logs** and inspect `backend.log`.
2. Confirm the active Python environment has all packages from `requirements.txt`.
3. Confirm `providers.json` contains an enabled Provider and Model.
4. For automatically discovered models with unknown pricing, the app requires an explicit cost confirmation before sending a request.