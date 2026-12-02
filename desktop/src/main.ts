import {
  app,
  BrowserWindow,
  dialog,
  ipcMain,
  Menu,
  nativeImage,
  shell,
  Tray
} from "electron";
import type { IpcMainEvent } from "electron";
import { spawn } from "node:child_process";
import type { ChildProcess } from "node:child_process";
import { randomBytes } from "node:crypto";
import { createServer } from "node:net";
import fs from "node:fs/promises";
import path from "node:path";
import { pathToFileURL } from "node:url";
import type { ChatRequest, ChatStreamEvent, DesktopCommand, ProviderEditorInput, ProviderSummary } from "./types";

declare const MAIN_WINDOW_VITE_DEV_SERVER_URL: string;
declare const MAIN_WINDOW_VITE_NAME: string;

const APP_ID = "com.erdoschn.studyagent";
const DEFAULT_PORT = 8001;
const MAX_FILE_BYTES = 48 * 1024 * 1024;
const MAX_FILE_COUNT = 8;
const MAX_MESSAGES = 80;

// Keep the development app separate from the installed app's settings,
// credentials, chat history, logs, and model cache.
if (!app.isPackaged) {
  const devUserData = process.env.STUDY_AGENT_DEV_USER_DATA_DIR?.trim()
    || path.join(app.getPath("appData"), "Study Agent Dev");
  app.setPath("userData", path.resolve(devUserData));
}

let mainWindow: BrowserWindow | null = null;
let tray: Tray | null = null;
let backendProcess: ChildProcess | null = null;
let backendReady = false;
let backendStarting: Promise<void> | null = null;
let backendKey = "";
let backendPort = DEFAULT_PORT;
let apiBaseUrl = "http://127.0.0.1:" + DEFAULT_PORT;
let configDir = "";
let dataDir = "";
let logFile = "";
let providersFile = "";
let workspaceRegistryFile = "";
let uiPreferencesFile = "";
let workspaceRegistry: Record<string, string> = {};
let uiZoomFactor = 1;
let isQuitting = false;
const activeRequests = new Map<string, AbortController>();

const sleep = (ms: number) => new Promise((resolve) => setTimeout(resolve, ms));

function repoRoot(): string {
  return path.resolve(app.getAppPath(), "..");
}

function emitCommand(command: DesktopCommand): void {
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.send("desktop:command", command);
    mainWindow.show();
    mainWindow.focus();
  }
}

async function ensureUserDirectories(): Promise<void> {
  const userData = app.getPath("userData");
  configDir = path.join(userData, "config");
  dataDir = path.join(userData, "data");
  const logsDir = path.join(userData, "logs");
  logFile = path.join(logsDir, "backend.log");
  providersFile = path.join(configDir, "providers.json");
  workspaceRegistryFile = path.join(dataDir, "conversation-workspaces.json");
  uiPreferencesFile = path.join(configDir, "ui-preferences.json");
  await Promise.all([
    fs.mkdir(configDir, { recursive: true }),
    fs.mkdir(dataDir, { recursive: true }),
    fs.mkdir(logsDir, { recursive: true })
  ]);

  try {
    const raw = await fs.readFile(workspaceRegistryFile, "utf-8");
    const parsed: unknown = JSON.parse(raw);
    if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
      workspaceRegistry = Object.fromEntries(
        Object.entries(parsed).filter(([key, value]) =>
          typeof key === "string" && typeof value === "string" && value.length <= 4096
        )
      );
    }
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code !== "ENOENT") {
      appendBackendLog("[desktop] workspace registry could not be loaded; existing data was left untouched.\\n");
    }
  }
  try {
    const raw = await fs.readFile(uiPreferencesFile, "utf-8");
    const parsed = JSON.parse(raw);
    const value = Number(parsed?.zoomFactor);
    if (Number.isFinite(value)) uiZoomFactor = Math.max(0.8, Math.min(1.5, Math.round(value * 10) / 10));
  } catch {
    // First launch uses the default 100% zoom.
  }

  // A development checkout may already contain the old runtime databases.
  // Copy them once, and only when the desktop data folder is still empty.
  if (!app.isPackaged) {
    try {
      const [sourceEntries, targetEntries] = await Promise.all([
        fs.readdir(path.join(repoRoot(), "data")),
        fs.readdir(dataDir)
      ]);
      if (sourceEntries.length && targetEntries.length === 0) {
        await fs.cp(path.join(repoRoot(), "data"), dataDir, {
          recursive: true,
          errorOnExist: false,
          force: false
        });
      }
    } catch (error) {
      appendBackendLog("[desktop] previous data migration skipped: " + String(error) + "\n");
    }
  }

  try {
    await fs.access(providersFile);
  } catch {
    let copied = false;
    if (!app.isPackaged) {
      const developmentConfig = path.join(repoRoot(), "config", "providers.json");
      try {
        await fs.copyFile(developmentConfig, providersFile);
        copied = true;
      } catch {
        // A missing local secret file is normal on a clean checkout.
      }
    }
    if (!copied) {
      const initialConfig = {
        debug: false,
        web_model_enabled: false,
        providers: {},
        models: {}
      };
      await fs.writeFile(providersFile, JSON.stringify(initialConfig, null, 2) + "\n", {
        encoding: "utf-8",
        flag: "wx"
      }).catch(async (error: NodeJS.ErrnoException) => {
        if (error.code !== "EEXIST") throw error;
      });
    }
  }
}

async function findFreePort(): Promise<number> {
  return new Promise((resolve, reject) => {
    const server = createServer();
    server.once("error", reject);
    server.listen(0, "127.0.0.1", () => {
      const address = server.address();
      if (!address || typeof address === "string") {
        server.close();
        reject(new Error("无法分配本机 API 端口。"));
        return;
      }
      const port = address.port;
      server.close((error) => error ? reject(error) : resolve(port));
    });
  });
}

function appendBackendLog(data: Buffer | string): void {
  const text = Buffer.isBuffer(data) ? data.toString("utf-8") : String(data);
  void fs.appendFile(logFile, text).catch(() => undefined);
}

function backendExecutable(): { command: string; args: string[]; cwd: string } {
  if (app.isPackaged) {
    const folder = path.join(process.resourcesPath, "study-agent-backend");
    const executable = path.join(
      folder,
      process.platform === "win32" ? "study-agent-backend.exe" : "study-agent-backend"
    );
    return { command: executable, args: [], cwd: folder };
  }
  const root = repoRoot();
  const command = process.env.STUDY_AGENT_PYTHON || (process.platform === "win32" ? "python" : "python3");
  return {
    command,
    args: ["-m", "examples.study_agent_unified_api"],
    cwd: root
  };
}

async function startBackend(): Promise<void> {
  if (backendReady) return;
  if (backendStarting) return backendStarting;

  backendStarting = (async () => {
    await ensureUserDirectories();
    backendPort = await findFreePort();
    apiBaseUrl = "http://127.0.0.1:" + backendPort;
    backendKey = randomBytes(32).toString("hex");
    const target = backendExecutable();
    const environment = {
      ...process.env,
      PYTHONUNBUFFERED: "1",
      STUDY_AGENT_WEB_HOST: "127.0.0.1",
      STUDY_AGENT_WEB_PORT: String(backendPort),
      STUDY_AGENT_WEB_API_KEY: backendKey,
      STUDY_AGENT_WEB_MODEL_ENABLED: "0",
      STUDY_AGENT_CONFIG_DIR: configDir,
      STUDY_AGENT_DATA_DIR: dataDir,
      STUDY_AGENT_INSTALL_ROOT: app.isPackaged ? path.dirname(process.resourcesPath) : repoRoot(),
      STUDY_AGENT_USER_DATA_ROOT: app.getPath("userData"),
      STUDY_AGENT_DEFAULT_USERNAME: "local"
    };

    const child = spawn(target.command, target.args, {
      cwd: target.cwd,
      env: environment,
      stdio: ["ignore", "pipe", "pipe"],
      windowsHide: true
    });
    backendProcess = child;
    const spawnState: { error: Error | null } = { error: null };
    child.once("error", (error) => {
      spawnState.error = error;
      appendBackendLog("\n[desktop] backend spawn error: " + error.message + "\n");
    });
    child.stdout?.on("data", appendBackendLog);
    child.stderr?.on("data", appendBackendLog);
    child.once("exit", (code, signal) => {
      if (backendProcess === child) {
        backendProcess = null;
        backendReady = false;
      }
      if (!isQuitting) {
        appendBackendLog("\n[desktop] backend exited: code=" + code + " signal=" + signal + "\n");
        if (mainWindow && !mainWindow.isDestroyed()) {
          mainWindow.webContents.send("backend:stopped", { code, signal });
        }
      }
    });

    const deadline = Date.now() + 60000;
    let lastError = "后端尚未就绪";
    try {
      while (Date.now() < deadline) {
        if (spawnState.error) {
          throw new Error("无法启动 Python 后端：" + spawnState.error.message);
        }
        if (child.exitCode !== null) {
          throw new Error("Python 后端提前退出。请检查日志：" + logFile);
        }
        try {
          const response = await fetch(apiBaseUrl + "/health", {
            headers: { Authorization: "Bearer " + backendKey },
            signal: AbortSignal.timeout(1500),
            cache: "no-store"
          });
          if (response.status === 200) {
            const health = await response.json().catch(() => null) as { agent?: string; status?: string } | null;
            if (health?.status === "ok" && health.agent === "StudyAgent") {
              backendReady = true;
              if (mainWindow && !mainWindow.isDestroyed()) {
                mainWindow.webContents.send("backend:ready");
              }
              return;
            }
            throw new Error("检测到端口冲突：响应端点不是本次启动的 Study Agent 服务。");
          }
          if (response.status === 401 || response.status === 403) {
            throw new Error("本机 API 端口发生冲突或认证失败。");
          }
          lastError = "健康检查返回 HTTP " + response.status;
        } catch (error) {
          if (error instanceof Error &&
              (error.message.includes("端口发生冲突") || error.message.includes("端口冲突"))) {
            throw error;
          }
          lastError = error instanceof Error ? error.message : String(error);
        }
        await sleep(400);
      }
      throw new Error("Python 后端启动超时：" + lastError + "。详细日志：" + logFile);
    } catch (error) {
      if (backendProcess === child) stopBackend();
      throw error;
    }
  })();

  try {
    await backendStarting;
  } finally {
    backendStarting = null;
  }
}

function stopBackend(): void {
  for (const controller of activeRequests.values()) controller.abort();
  activeRequests.clear();
  const child = backendProcess;
  backendProcess = null;
  backendReady = false;
  if (!child || child.killed) return;
  if (process.platform === "win32" && child.pid) {
    const killer = spawn("taskkill", ["/pid", String(child.pid), "/t", "/f"], {
      stdio: "ignore",
      windowsHide: true
    });
    killer.unref();
  } else {
    child.kill("SIGTERM");
  }
}

function authHeaders(): Record<string, string> {
  return { Authorization: "Bearer " + backendKey };
}

async function backendJson(pathname: string, method = "GET"): Promise<any> {
  if (!backendReady) throw new Error("Study Agent 后端尚未就绪。");
  const response = await fetch(apiBaseUrl + pathname, {
    method,
    headers: authHeaders(),
    cache: "no-store",
    signal: AbortSignal.timeout(30000)
  });
  const text = await response.text();
  let payload: any = {};
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    throw new Error("后端返回了无效 JSON（HTTP " + response.status + "）。");
  }
  if (!response.ok) {
    const message = payload?.error?.message || payload?.error || ("HTTP " + response.status);
    throw new Error(String(message));
  }
  return payload;
}

function assertTrustedSender(event: IpcMainEvent): void {
  if (!mainWindow || event.sender !== mainWindow.webContents || event.senderFrame !== event.sender.mainFrame) {
    throw new Error("拒绝来自非应用窗口的 IPC 请求。");
  }
}

function sendChatEvent(sender: Electron.WebContents, payload: ChatStreamEvent): void {
  if (!sender.isDestroyed()) sender.send("chat:event", payload);
}

function emitSseFrame(
  frame: string,
  requestId: string,
  sender: Electron.WebContents,
  appendContent?: (text: string) => void,
  observeStatus?: (text: string) => void
): boolean {
  const data = frame
    .split(/\r?\n/)
    .filter((line) => line.startsWith("data:"))
    .map((line) => line.slice(5).trim())
    .join("\n");
  if (!data) return false;
  if (data === "[DONE]") return true;

  let payload: any;
  try {
    payload = JSON.parse(data);
  } catch {
    return false;
  }
  const choice = payload?.choices?.[0] || {};
  const delta = choice.delta || {};
  if (typeof delta.reasoning_content === "string" && delta.reasoning_content) {
    sendChatEvent(sender, { requestId, type: "status", text: delta.reasoning_content });
    observeStatus?.(delta.reasoning_content);
  }
  if (typeof delta.content === "string" && delta.content) {
    sendChatEvent(sender, { requestId, type: "delta", text: delta.content });
    appendContent?.(delta.content);
  }
  // Treat a provider/backend finish_reason as terminal too. This avoids
  // waiting indefinitely for a separate [DONE] frame or TCP close.
  return choice.finish_reason !== undefined && choice.finish_reason !== null;
}

async function runChat(
  event: IpcMainEvent,
  request: ChatRequest
): Promise<{ content: string; error?: string }> {
  assertTrustedSender(event);
  if (!backendReady) throw new Error("Study Agent 后端尚未就绪。");
  if (!request || typeof request !== "object") throw new Error("聊天请求无效。");
  if (!/^[\p{L}\p{N}._-]{1,64}$/u.test(String(request.username || ""))) {
    throw new Error("用户名只允许字母、数字、点、下划线和连字符，长度不超过 64。");
  }
  if (!request.requestId || request.requestId.length > 128) throw new Error("请求 ID 无效。");
  if (!request.taskId || request.taskId.length > 128) throw new Error("任务 ID 无效。");
  if (!Array.isArray(request.messages) || request.messages.length < 1 || request.messages.length > MAX_MESSAGES) {
    throw new Error("消息数量无效。");
  }
  if (activeRequests.has(request.requestId)) throw new Error("相同的聊天请求正在执行。");
  const files = Array.isArray(request.files) ? request.files : [];
  if (files.length > MAX_FILE_COUNT) throw new Error("单次最多上传 " + MAX_FILE_COUNT + " 个文件。");
  if (files.some((file) =>
    !file ||
    typeof file.name !== "string" ||
    !file.name.trim() ||
    !(file.bytes instanceof ArrayBuffer)
  )) {
    throw new Error("附件数据格式无效。");
  }
  const totalBytes = files.reduce((sum, file) => sum + file.bytes.byteLength, 0);
  if (totalBytes > MAX_FILE_BYTES) throw new Error("附件总大小超过 48 MiB。");
  const lastUser = [...request.messages].reverse().find((message) => message.role === "user");
  if (!lastUser || !String(lastUser.content || "").trim()) throw new Error("请先输入问题。");
  const workspacePath = await getConversationWorkspacePath(request.username, request.taskId);
  if (files.length && !workspacePath) {
    throw new Error("上传课件前，请先为当前对话设置工作区。");
  }
  const controller = new AbortController();
  activeRequests.set(request.requestId, controller);
  let collectedContent = "";

  const bodyPayload = {
    username: request.username,
    task_id: request.taskId,
    ...(workspacePath ? { workspace_path: workspacePath } : {}),
    model: request.model,
    allow_unknown_cost: Boolean(request.allowUnknownCost),
    messages: request.messages,
    stream: true
  };

  try {
    let body: any;
    const headers: Record<string, string> = {
      ...authHeaders(),
      Accept: "text/event-stream"
    };
    if (files.length) {
      const form = new FormData();
      form.append("request", new Blob([JSON.stringify(bodyPayload)], { type: "application/json" }));
      for (const file of files) {
        form.append("file", new Blob([file.bytes], { type: file.type || "application/octet-stream" }), file.name);
      }
      body = form;
    } else {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(bodyPayload);
    }

    const response = await fetch(apiBaseUrl + "/v1/chat/completions", {
      method: "POST",
      headers,
      body,
      signal: controller.signal
    });
    if (!response.ok) {
      const text = await response.text();
      let message = "HTTP " + response.status;
      try {
        const payload = JSON.parse(text);
        message = String(payload?.error?.message || payload?.error || message);
      } catch {
        if (text) message = text.slice(0, 500);
      }
      throw new Error(message);
    }
    if (!response.body) throw new Error("后端没有返回流式响应。");

    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let buffer = "";
    let streamDone = false;
    let agentCompletedAt = 0;
    const observeStatus = (text: string) => {
      if (text.includes("Agent 完成") && !agentCompletedAt) {
        agentCompletedAt = Date.now();
      }
    };
    while (!streamDone) {
      const remainingWatchdogMs = agentCompletedAt
        ? 30_000 - (Date.now() - agentCompletedAt)
        : 5 * 60_000;
      if (remainingWatchdogMs <= 0) {
        throw new Error("Agent 已完成，但 Python 后端未返回最终结束帧。请重启 Python backend 后重试。");
      }
      let watchdog: ReturnType<typeof setTimeout> | undefined;
      let result: ReadableStreamReadResult<Uint8Array>;
      try {
        result = await Promise.race([
          reader.read(),
          new Promise<never>((_resolve, reject) => {
            watchdog = setTimeout(() => reject(new Error(
              agentCompletedAt
                ? "Agent 已完成，但最终响应流没有结束。请重启 Python backend 后重试。"
                : "等待 Agent 响应超时。请检查 Python backend 日志或重试。"
            )), remainingWatchdogMs);
          })
        ]);
      } finally {
        if (watchdog) clearTimeout(watchdog);
      }
      if (result.done) break;
      buffer = (buffer + decoder.decode(result.value, { stream: true })).replace(/\r\n/g, "\n");
      let boundary = buffer.indexOf("\n\n");
      while (boundary >= 0) {
        const frame = buffer.slice(0, boundary);
        buffer = buffer.slice(boundary + 2);
        if (emitSseFrame(
          frame,
          request.requestId,
          event.sender,
          (text) => { collectedContent += text; },
          observeStatus
        )) streamDone = true;
        if (streamDone) break;
        boundary = buffer.indexOf("\n\n");
      }
    }
    buffer = (buffer + decoder.decode()).replace(/\r\n/g, "\n");
    if (buffer.trim()) {
      emitSseFrame(
        buffer,
        request.requestId,
        event.sender,
        (text) => { collectedContent += text; },
        observeStatus
      );
    }
    if (controller.signal.aborted) throw new Error("请求已取消。");
    sendChatEvent(event.sender, { requestId: request.requestId, type: "done" });
    return { content: collectedContent };
  } catch (error) {
    if (controller.signal.aborted) {
      throw error;
    }
    const message = error instanceof Error ? error.message : String(error);
    controller.abort();
    return { content: collectedContent, error: message };
  } finally {
    activeRequests.delete(request.requestId);
  }
}

function buildMenu(): void {
  const menu = Menu.buildFromTemplate([
    {
      label: "文件",
      submenu: [
        { label: "新建对话", accelerator: "CmdOrCtrl+N", click: () => emitCommand("new-chat") },
        { label: "设置", accelerator: "CmdOrCtrl+,", click: () => emitCommand("open-settings") },
        { type: "separator" },
        { label: "退出 Study Agent", accelerator: "Alt+F4", click: () => app.quit() }
      ]
    },
    {
      label: "视图",
      submenu: [
        { role: "reload" },
        { role: "resetZoom" },
        { role: "zoomIn" },
        { role: "zoomOut" },
        { type: "separator" },
        { role: "togglefullscreen" },
        ...(app.isPackaged ? [] : [{ role: "toggleDevTools" as const }])
      ]
    },
    {
      label: "帮助",
      submenu: [
        {
          label: "打开配置文件夹",
          click: () => { void shell.openPath(configDir); }
        },
        {
          label: "查看后端日志",
          click: () => { void shell.openPath(logFile); }
        }
      ]
    }
  ]);
  Menu.setApplicationMenu(menu);
}

function createTray(): void {
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32" viewBox="0 0 32 32"><rect x="1" y="1" width="30" height="30" rx="8" fill="#6578f5"/><path d="M22 9H12a4 4 0 0 0 0 8h8a3 3 0 0 1 0 6H10" fill="none" stroke="#fff" stroke-width="2.8" stroke-linecap="round"/></svg>';
  const icon = nativeImage.createFromDataURL("data:image/svg+xml;base64," + Buffer.from(svg).toString("base64"));
  tray = new Tray(icon.resize({ width: 16, height: 16 }));
  tray.setToolTip("Study Agent");
  tray.setContextMenu(Menu.buildFromTemplate([
    { label: "显示 Study Agent", click: () => { mainWindow?.show(); mainWindow?.focus(); } },
    { label: "新建对话", click: () => emitCommand("new-chat") },
    { label: "设置", click: () => emitCommand("open-settings") },
    { type: "separator" },
    { label: "重启 Python 后端", click: () => { void restartBackend(); } },
    { label: "退出", click: () => app.quit() }
  ]));
  tray.on("double-click", () => { mainWindow?.show(); mainWindow?.focus(); });
}

async function restartBackend(): Promise<void> {
  stopBackend();
  await sleep(300);
  await startBackend();
}


function isPlainRecord(value: unknown): value is Record<string, any> {
  return Boolean(value) && typeof value === "object" && !Array.isArray(value);
}

async function readProvidersDocument(): Promise<Record<string, any>> {
  const raw = await fs.readFile(providersFile, "utf-8");
  const value: unknown = JSON.parse(raw);
  if (!isPlainRecord(value)) throw new Error("providers.json 顶层必须是 JSON 对象。");
  if (value.providers !== undefined && !isPlainRecord(value.providers)) {
    throw new Error("providers.json 的 providers 必须是对象。");
  }
  if (value.models !== undefined && !isPlainRecord(value.models)) {
    throw new Error("providers.json 的 models 必须是对象。");
  }
  return value;
}

async function writeProvidersDocument(value: Record<string, any>): Promise<void> {
  const temporary = providersFile + ".tmp-" + randomBytes(6).toString("hex");
  const content = JSON.stringify(value, null, 2) + "\n";
  try {
    await fs.writeFile(temporary, content, { encoding: "utf-8", mode: 0o600, flag: "wx" });
    await fs.rename(temporary, providersFile);
  } catch (error) {
    await fs.rm(temporary, { force: true }).catch(() => undefined);
    throw error;
  }
}

function summarizeProvider(id: string, provider: Record<string, any>): ProviderSummary {
  const headers = isPlainRecord(provider.headers) ? provider.headers : {};
  const inferredHeader = Object.keys(headers).find((name) =>
    ["api-key", "x-api-key"].includes(name.toLowerCase())
  ) || "Authorization";
  return {
    id,
    displayName: String(provider.display_name || id),
    type: String(provider.type || "openai_compatible"),
    baseUrl: String(provider.base_url || ""),
    enabled: provider.enabled !== false,
    apiKeyConfigured: Boolean(
      (typeof provider.api_key === "string" && provider.api_key.length > 0) ||
      Object.entries(headers).some(([name, value]) =>
        ["authorization", "api-key", "x-api-key"].includes(name.toLowerCase()) &&
        typeof value === "string" && value.length > 0
      )
    ),
    apiKeyHeader: String(provider.api_key_header || inferredHeader)
  };
}

async function listProviderSummaries(): Promise<ProviderSummary[]> {
  const document = await readProvidersDocument();
  const providers = isPlainRecord(document.providers) ? document.providers : {};
  return Object.entries(providers)
    .filter((entry): entry is [string, Record<string, any>] => isPlainRecord(entry[1]))
    .map(([id, provider]) => summarizeProvider(id, provider))
    .sort((a, b) => a.displayName.localeCompare(b.displayName));
}

function validateProviderInput(input: ProviderEditorInput): {
  id: string; displayName: string; baseUrl: string; apiKey: string; apiKeyHeader: string;
} {
  const id = String(input.id || "").trim();
  if (!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,63}$/.test(id)) {
    throw new Error("Provider ID 必须以字母或数字开头，且只能包含字母、数字、点、下划线和连字符（最多 64 位）。");
  }
  const displayName = String(input.displayName || id).trim().slice(0, 80) || id;
  const baseUrl = String(input.baseUrl || "").trim().replace(/\/+$/, "");
  let parsed: URL;
  try { parsed = new URL(baseUrl); } catch { throw new Error("API Base URL 不是有效的网址。"); }
  if (!["http:", "https:"].includes(parsed.protocol) || parsed.username || parsed.password || parsed.search || parsed.hash) {
    throw new Error("API Base URL 只允许 HTTP(S)，不能包含账号、密码、查询参数或片段。");
  }
  const apiKey = String(input.apiKey || "");
  if (apiKey.length > 4096 || /[\r\n]/.test(apiKey)) throw new Error("API Key 格式无效。");
  const apiKeyHeader = String(input.apiKeyHeader || "Authorization").trim();
  if (!/^[!#$%&'*+.^_`|~0-9A-Za-z-]{1,64}$/.test(apiKeyHeader)) {
    throw new Error("API Key Header 名称无效。");
  }
  return { id, displayName, baseUrl, apiKey, apiKeyHeader };
}

async function saveProviderConfig(input: ProviderEditorInput): Promise<void> {
  const validated = validateProviderInput(input);
  const document = await readProvidersDocument();
  const providers = isPlainRecord(document.providers) ? document.providers : {};
  const existing = providers[validated.id];
  if (existing && (!isPlainRecord(existing) || String(existing.type || "openai_compatible").toLowerCase() !== "openai_compatible")) {
    throw new Error("该 Provider 属于内置集成，不能通过通用编辑器修改。");
  }
  const provider: Record<string, any> = isPlainRecord(existing) ? { ...existing } : {};
  const headers: Record<string, any> = isPlainRecord(provider.headers) ? { ...provider.headers } : {};
  const oldHeader = String(provider.api_key_header || Object.keys(headers).find((name) =>
    ["api-key", "x-api-key"].includes(name.toLowerCase())
  ) || "Authorization");
  const existingHeaderEntry = Object.entries(headers).find(([name]) =>
    name.toLowerCase() === oldHeader.toLowerCase()
  );
  const existingHeaderName = existingHeaderEntry?.[0] || oldHeader;
  const existingHeaderValue = existingHeaderEntry?.[1];
  const hasStoredKey = Boolean(
    String(provider.api_key || "") ||
    (typeof existingHeaderValue === "string" && existingHeaderValue.length > 0)
  );
  const effectiveKey = input.clearApiKey ? "" : (validated.apiKey || String(provider.api_key || ""));
  if (validated.apiKeyHeader !== oldHeader && !validated.apiKey && hasStoredKey) {
    throw new Error("修改 API Key Header 时，请重新输入 API Key，以避免丢失原有认证信息。");
  }
  if (input.clearApiKey) {
    delete provider.api_key;
    delete headers[existingHeaderName];
    for (const name of Object.keys(headers)) {
      if (["authorization", "api-key", "x-api-key"].includes(name.toLowerCase())) delete headers[name];
    }
    delete provider.api_key_header;
  } else if (validated.apiKey) {
    provider.api_key = validated.apiKey;
  }
  if (validated.apiKeyHeader !== "Authorization") {
    if (effectiveKey) headers[validated.apiKeyHeader] = effectiveKey;
    provider.api_key_header = validated.apiKeyHeader;
    if (oldHeader.toLowerCase() !== validated.apiKeyHeader.toLowerCase()) delete headers[existingHeaderName];
  } else {
    delete provider.api_key_header;
    if (oldHeader.toLowerCase() !== "authorization") delete headers[existingHeaderName];
  }
  provider.type = "openai_compatible";
  provider.base_url = validated.baseUrl;
  provider.display_name = validated.displayName;
  provider.enabled = Boolean(input.enabled);
  if (Object.keys(headers).length) provider.headers = headers;
  else delete provider.headers;
  if (!effectiveKey && !input.clearApiKey) delete provider.api_key;
  providers[validated.id] = provider;
  document.providers = providers;
  if (!isPlainRecord(document.models)) document.models = {};
  await writeProvidersDocument(document);
}

async function removeProviderConfig(providerId: string): Promise<void> {
  const id = String(providerId || "").trim();
  const document = await readProvidersDocument();
  const providers = isPlainRecord(document.providers) ? document.providers : {};
  const provider = providers[id];
  if (!isPlainRecord(provider)) throw new Error("找不到该 Provider。");
  if (String(provider.type || "openai_compatible").toLowerCase() !== "openai_compatible") {
    throw new Error("内置 Provider 不能通过通用编辑器删除。");
  }
  delete providers[id];
  document.providers = providers;
  const models = isPlainRecord(document.models) ? document.models : {};
  for (const [name, model] of Object.entries(models)) {
    if (isPlainRecord(model) && String(model.provider || "") === id) delete models[name];
  }
  document.models = models;
  await writeProvidersDocument(document);
}

function workspaceRegistryKey(username: string, taskId: string): string {
  const user = String(username || "").trim().toLowerCase();
  const task = String(taskId || "").trim();
  if (!/^[\p{L}\p{N}._-]{1,64}$/u.test(user) || !task || task.length > 128 || /[\x00-\x1f]/.test(task)) {
    throw new Error("对话工作区标识无效。");
  }
  return user + "\u0000" + task;
}

function containsPath(parent: string, child: string): boolean {
  const relative = path.relative(parent, child);
  return relative === "" || (
    relative !== ".." &&
    !relative.startsWith(".." + path.sep) &&
    !path.isAbsolute(relative)
  );
}

async function validateWorkspaceDirectory(value: string): Promise<string> {
  const resolved = await fs.realpath(value);
  const stat = await fs.stat(resolved);
  if (!stat.isDirectory()) throw new Error("所选工作区不是文件夹。");

  const installRoot = await fs.realpath(
    app.isPackaged ? path.dirname(process.resourcesPath) : repoRoot()
  );
  const userDataRoot = await fs.realpath(app.getPath("userData"));
  for (const protectedRoot of [installRoot, userDataRoot]) {
    if (containsPath(protectedRoot, resolved) || containsPath(resolved, protectedRoot)) {
      throw new Error("工作区不能位于 Study Agent 安装目录或应用数据目录内，也不能包含这些受保护目录。请选择独立的课程文件夹。");
    }
  }
  return resolved;
}

async function persistWorkspaceRegistry(): Promise<void> {
  const temporary = workspaceRegistryFile + ".tmp-" + randomBytes(6).toString("hex");
  try {
    await fs.writeFile(temporary, JSON.stringify(workspaceRegistry, null, 2) + "\n", {
      encoding: "utf-8",
      mode: 0o600,
      flag: "wx"
    });
    await fs.rename(temporary, workspaceRegistryFile);
  } catch (error) {
    await fs.rm(temporary, { force: true }).catch(() => undefined);
    throw error;
  }
}

async function getConversationWorkspacePath(username: string, taskId: string): Promise<string | null> {
  const key = workspaceRegistryKey(username, taskId);
  const stored = workspaceRegistry[key];
  if (!stored) return null;
  try {
    const resolved = await validateWorkspaceDirectory(stored);
    if (resolved !== stored) {
      workspaceRegistry[key] = resolved;
      await persistWorkspaceRegistry();
    }
    return resolved;
  } catch {
    delete workspaceRegistry[key];
    await persistWorkspaceRegistry();
    return null;
  }
}

async function setConversationWorkspace(username: string, taskId: string): Promise<string | null> {
  const key = workspaceRegistryKey(username, taskId);
  const result = await dialog.showOpenDialog(mainWindow!, {
    title: "选择当前对话的工作区",
    buttonLabel: "使用此文件夹",
    properties: ["openDirectory", "createDirectory"]
  });
  if (result.canceled || !result.filePaths[0]) return null;
  const resolved = await validateWorkspaceDirectory(result.filePaths[0]);
  workspaceRegistry[key] = resolved;
  await persistWorkspaceRegistry();
  return resolved;
}

async function clearConversationWorkspace(username: string, taskId: string): Promise<void> {
  const key = workspaceRegistryKey(username, taskId);
  delete workspaceRegistry[key];
  await persistWorkspaceRegistry();
}

function clampZoomFactor(value: unknown): number {
  const numeric = Number(value);
  if (!Number.isFinite(numeric)) throw new Error("缩放比例无效。");
  return Math.max(0.8, Math.min(1.5, Math.round(numeric * 10) / 10));
}

async function saveZoomFactor(value: unknown): Promise<number> {
  const nextZoomFactor = clampZoomFactor(value);
  const temporary = uiPreferencesFile + ".tmp-" + randomBytes(6).toString("hex");
  try {
    await fs.writeFile(temporary, JSON.stringify({ zoomFactor: nextZoomFactor }, null, 2) + "\n", {
      encoding: "utf-8",
      mode: 0o600,
      flag: "wx"
    });
    await fs.rename(temporary, uiPreferencesFile);
  } catch (error) {
    await fs.rm(temporary, { force: true }).catch(() => undefined);
    throw error;
  }
  uiZoomFactor = nextZoomFactor;
  if (mainWindow && !mainWindow.isDestroyed()) {
    mainWindow.webContents.setZoomFactor(uiZoomFactor);
  }
  return uiZoomFactor;
}

function registerIpc(): void {
  ipcMain.handle("app:get-info", (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return {
      version: app.getVersion(),
      configDir,
      configFile: providersFile,
      dataDir,
      logFile,
      apiBaseUrl,
      packaged: app.isPackaged
    };
  });
  ipcMain.handle("workspace:get", async (event, username: string, taskId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    return getConversationWorkspacePath(username, taskId);
  });
  ipcMain.handle("workspace:select", async (event, username: string, taskId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    return setConversationWorkspace(username, taskId);
  });
  ipcMain.handle("workspace:clear", async (event, username: string, taskId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    await clearConversationWorkspace(username, taskId);
  });
  ipcMain.handle("workspace:open", async (event, username: string, taskId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    const target = await getConversationWorkspacePath(username, taskId);
    if (!target) throw new Error("当前对话尚未设置工作区。");
    const error = await shell.openPath(target);
    if (error) throw new Error(error);
  });
  ipcMain.handle("ui:get-zoom", (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return uiZoomFactor;
  });
  ipcMain.handle("ui:set-zoom", async (event, value: number) => {
    assertTrustedSender(event as IpcMainEvent);
    return saveZoomFactor(value);
  });
  ipcMain.handle("backend:health", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    if (!backendReady) return { status: "starting" };
    try {
      return await backendJson("/health");
    } catch (error) {
      return { status: "error", error: error instanceof Error ? error.message : String(error) };
    }
  });
  ipcMain.handle("backend:models", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    const payload = await backendJson("/v1/models");
    return Array.isArray(payload?.data) ? payload.data : [];
  });
  ipcMain.handle("providers:list", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return listProviderSummaries();
  });
  ipcMain.handle("providers:save", async (event, input: ProviderEditorInput) => {
    assertTrustedSender(event as IpcMainEvent);
    await saveProviderConfig(input);
  });
  ipcMain.handle("providers:delete", async (event, providerId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    await removeProviderConfig(providerId);
  });
  ipcMain.handle("backend:refresh-models", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return backendJson("/v1/models/refresh", "POST");
  });
  ipcMain.handle("backend:cache-info", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return backendJson("/v1/cache");
  });
  ipcMain.handle("backend:clear-cache", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    return backendJson("/v1/cache", "DELETE");
  });
  ipcMain.handle("backend:restart", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    await restartBackend();
  });
  ipcMain.handle("chat:start", async (event, request: ChatRequest) => runChat(event as IpcMainEvent, request));
  ipcMain.handle("chat:cancel", (event, requestId: string) => {
    assertTrustedSender(event as IpcMainEvent);
    activeRequests.get(String(requestId || ""))?.abort();
  });
  ipcMain.handle("app:open-location", async (event, location: string) => {
    assertTrustedSender(event as IpcMainEvent);
    const paths: Record<string, string> = {
      config: configDir,
      data: dataDir,
      logs: path.dirname(logFile),
      "config-file": providersFile
    };
    const target = paths[String(location)];
    if (!target) throw new Error("不支持的文件夹位置。");
    const result = await shell.openPath(target);
    return result;
  });
  ipcMain.handle("app:export-history", async (event, payload: string) => {
    assertTrustedSender(event as IpcMainEvent);
    if (typeof payload !== "string" || payload.length > 50 * 1024 * 1024) {
      throw new Error("导出内容无效或超过 50 MiB。");
    }
    const result = await dialog.showSaveDialog(mainWindow!, {
      title: "导出 Study Agent 对话历史",
      defaultPath: "study-agent-history.json",
      filters: [{ name: "JSON", extensions: ["json"] }]
    });
    if (result.canceled || !result.filePath) return { cancelled: true };
    await fs.writeFile(result.filePath, payload, { encoding: "utf-8", flag: "w" });
    return { cancelled: false, path: result.filePath };
  });
  ipcMain.handle("app:import-history", async (event) => {
    assertTrustedSender(event as IpcMainEvent);
    const result = await dialog.showOpenDialog(mainWindow!, {
      title: "导入 Study Agent 对话历史",
      properties: ["openFile"],
      filters: [{ name: "JSON", extensions: ["json"] }]
    });
    if (result.canceled || !result.filePaths[0]) return { cancelled: true };
    const stat = await fs.stat(result.filePaths[0]);
    if (stat.size > 50 * 1024 * 1024) throw new Error("历史文件超过 50 MiB。");
    return { cancelled: false, content: await fs.readFile(result.filePaths[0], "utf-8") };
  });
}

console.log("[startup] main process entry reached");
process.on("uncaughtException", (error) => {
  console.error("[startup] uncaught exception:", error);
  try {
    dialog.showErrorBox(
      "Study Agent 主进程异常",
      error instanceof Error ? (error.stack || error.message) : String(error)
    );
  } catch {
    // Electron may already be shutting down.
  }
});
process.on("unhandledRejection", (reason) => {
  console.error("[startup] unhandled rejection:", reason);
});

console.log("[startup] requesting single-instance lock");
const gotLock = app.requestSingleInstanceLock();
console.log("[startup] single-instance lock acquired:", gotLock);

if (!gotLock) {
  const message = "Study Agent 检测到另一个实例正在运行，因此本次启动已退出。请检查系统托盘或任务管理器。";
  console.error("[startup] " + message);
  dialog.showErrorBox("Study Agent 未启动", message);
  app.quit();
} else {
  app.on("second-instance", () => {
    console.log("[startup] second-instance event received");
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.show();
      mainWindow.focus();
    }
  });

  void app.whenReady().then(async () => {
    console.log("[startup] app.whenReady resolved");
    try {
      app.setName("Study Agent");
      app.setAppUserModelId(APP_ID);
      await ensureUserDirectories();
      console.log("[startup] user directories ready:", app.getPath("userData"));
      registerIpc();
      buildMenu();
      console.log("[startup] IPC and application menu ready");

      mainWindow = new BrowserWindow({
        width: 1420,
        height: 920,
        minWidth: 900,
        minHeight: 640,
        show: true,
        title: "Study Agent",
        backgroundColor: "#0c0f16",
        webPreferences: {
          preload: path.join(__dirname, "preload.cjs"),
          contextIsolation: true,
          nodeIntegration: false,
          sandbox: true
        }
      });
      console.log("[startup] BrowserWindow created");
      mainWindow.on("ready-to-show", () => {
        console.log("[startup] window ready-to-show");
        mainWindow?.show();
        mainWindow?.focus();
      });
      mainWindow.on("unresponsive", () => {
        console.error("[startup] renderer became unresponsive");
      });
      mainWindow.webContents.on("did-fail-load", (_event, errorCode, errorDescription, validatedURL, isMainFrame) => {
        console.error("[startup] did-fail-load:", {
          errorCode,
          errorDescription,
          validatedURL,
          isMainFrame
        });
      });
      mainWindow.webContents.on("render-process-gone", (_event, details) => {
        console.error("[startup] renderer process gone:", details);
      });

      mainWindow.webContents.setWindowOpenHandler(() => ({ action: "deny" }));
      const packagedRendererUrl = pathToFileURL(
        path.join(__dirname, "../renderer", MAIN_WINDOW_VITE_NAME, "index.html")
      ).toString();
      mainWindow.webContents.on("will-navigate", (event, url) => {
        const trusted = app.isPackaged
          ? url === packagedRendererUrl
          : Boolean(MAIN_WINDOW_VITE_DEV_SERVER_URL) && url.startsWith(MAIN_WINDOW_VITE_DEV_SERVER_URL);
        if (trusted) return;
        event.preventDefault();
        try {
          const parsed = new URL(url);
          if (parsed.protocol === "https:" || parsed.protocol === "http:") void shell.openExternal(url);
        } catch {
          // Reject malformed and non-web navigation targets.
        }
      });
      mainWindow.on("close", (event) => {
        if (!isQuitting) {
          event.preventDefault();
          mainWindow?.hide();
        }
      });
      mainWindow.on("closed", () => {
        console.log("[startup] BrowserWindow closed");
        mainWindow = null;
      });

      // Show the native window before loading the renderer. A renderer load failure
      // should be visible and diagnosable instead of leaving an invisible process.
      mainWindow.show();
      if (MAIN_WINDOW_VITE_DEV_SERVER_URL) {
        console.log("[startup] loading Vite renderer:", MAIN_WINDOW_VITE_DEV_SERVER_URL);
        await mainWindow.loadURL(MAIN_WINDOW_VITE_DEV_SERVER_URL);
      } else {
        const rendererPath = path.join(__dirname, "../renderer", MAIN_WINDOW_VITE_NAME, "index.html");
        console.log("[startup] loading packaged renderer:", rendererPath);
        await mainWindow.loadFile(rendererPath);
      }
      console.log("[startup] renderer load completed");
      mainWindow.webContents.setZoomFactor(uiZoomFactor);
      mainWindow.show();
      createTray();
      console.log("[startup] tray created; desktop window is visible");

      void startBackend().catch((error) => {
        console.error("[startup] Python backend failed to start:", error);
        dialog.showErrorBox(
          "Study Agent 后端启动失败",
          (error instanceof Error ? error.message : String(error)) + "\n\n请检查 Python 环境、Provider 配置和日志文件。"
        );
      });
    } catch (error) {
      console.error("[startup] application initialization failed:", error);
      dialog.showErrorBox(
        "Study Agent 启动失败",
        (error instanceof Error ? (error.stack || error.message) : String(error)) +
          "\n\n请把终端中的 [startup] 日志发给开发人员。"
      );
      app.quit();
    }
  }).catch((error) => {
    console.error("[startup] app.whenReady chain rejected:", error);
    dialog.showErrorBox(
      "Study Agent 启动失败",
      error instanceof Error ? (error.stack || error.message) : String(error)
    );
    app.quit();
  });

  app.on("before-quit", () => {
    console.log("[startup] before-quit event");
    isQuitting = true;
    stopBackend();
    tray?.destroy();
    tray = null;
  });

  app.on("will-quit", () => {
    console.log("[startup] will-quit event");
  });

  app.on("quit", (_event, exitCode) => {
    console.log("[startup] quit event; exit code:", exitCode);
  });

  app.on("activate", () => {
    console.log("[startup] activate event");
    if (mainWindow) {
      mainWindow.show();
      mainWindow.focus();
    }
  });
}
