import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import type { DragEvent, KeyboardEvent } from "react";
import {
  Activity, AlertCircle, ArrowDown, Check, Clipboard, Cloud, File, FileText,
  Folder, FolderOpen, GraduationCap, HardDrive, LoaderCircle, MessageSquare, Paperclip,
  PanelLeft, Plus, RefreshCw, Send, Settings2, ShieldCheck, Sparkles, Square, Trash2,
  Upload, X
} from "lucide-react";
import { MarkdownContent } from "./components/MarkdownContent";
import { ProviderManager } from "./components/ProviderManager";
import type { AppInfo, ChatStreamEvent, ModelRecord, ProviderEditorInput, ProviderSummary } from "./types";

const STORAGE_PREFIX = "study-agent.desktop.v1.";
const MAX_FILE_COUNT = 8;
const MAX_FILE_BYTES = 48 * 1024 * 1024;
const MAX_INPUT_LENGTH = 20000;

interface LocalMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: number;
  attachments?: string[];
  statuses?: string[];
  done?: boolean;
}

interface LocalConversation {
  id: string;
  title: string;
  createdAt: number;
  messages: LocalMessage[];
  workspacePath?: string;
}

function storageKey(username: string): string {
  return STORAGE_PREFIX + encodeURIComponent(username);
}

function createConversation(): LocalConversation {
  return { id: crypto.randomUUID(), title: "新对话", createdAt: Date.now(), messages: [] };
}

function readConversations(username: string): { conversations: LocalConversation[]; activeId: string | null } {
  try {
    const raw = localStorage.getItem(storageKey(username));
    const value = raw ? JSON.parse(raw) : null;
    if (value && Array.isArray(value.conversations)) {
      const conversations = value.conversations.filter((item: any) =>
        item && typeof item.id === "string" && Array.isArray(item.messages)
      ) as LocalConversation[];
      const activeId = conversations.some((item) => item.id === value.activeId)
        ? value.activeId
        : conversations[0]?.id || null;
      return { conversations: conversations.length ? conversations : [createConversation()], activeId };
    }
  } catch {
    // Corrupt browser storage should not prevent the desktop app from opening.
  }
  const first = createConversation();
  return { conversations: [first], activeId: first.id };
}

function normalizeUsername(value: string): string {
  const normalized = value.normalize("NFKC").trim().toLowerCase();
  if (!normalized || normalized.length > 64 || !/^[\p{L}\p{N}._-]+$/u.test(normalized) || normalized === "." || normalized === "..") {
    throw new Error("用户名不能为空，且只能包含字母、数字、点、下划线和连字符（最多 64 个字符）。");
  }
  return normalized;
}

function messageTitle(value: string): string {
  const compact = value.replace(/\s+/g, " ").trim();
  return compact.length > 30 ? compact.slice(0, 30) + "…" : (compact || "新对话");
}

function formatBytes(value: number): string {
  if (value < 1024) return value + " B";
  if (value < 1024 * 1024) return (value / 1024).toFixed(1) + " KB";
  return (value / 1024 / 1024).toFixed(1) + " MB";
}

function isImageFile(file: File): boolean {
  return file.type.startsWith("image/") || /\.(png|jpe?g|gif|webp|bmp|svg|heic)$/i.test(file.name);
}

function sanitizeImportedConversation(value: any): LocalConversation | null {
  if (!value || typeof value !== "object" || !Array.isArray(value.messages)) return null;
  const messages = value.messages
    .filter((item: any) => item && (item.role === "user" || item.role === "assistant"))
    .map((item: any) => ({
      id: typeof item.id === "string" ? item.id : crypto.randomUUID(),
      role: item.role,
      content: String(item.content || ""),
      createdAt: Number(item.createdAt) || Date.now(),
      attachments: Array.isArray(item.attachments) ? item.attachments.map(String).slice(0, 8) : [],
      statuses: Array.isArray(item.statuses) ? item.statuses.map(String).slice(-40) : [],
      done: item.done !== false
    })) as LocalMessage[];
  return {
    id: typeof value.id === "string" ? value.id : crypto.randomUUID(),
    title: messageTitle(String(value.title || messages.find((m) => m.role === "user")?.content || "导入的对话")),
    createdAt: Number(value.createdAt) || Date.now(),
    messages
  };
}

export default function App() {
  const initial = useMemo(() => readConversations("local"), []);
  const [username, setUsername] = useState("local");
  const [profileDraft, setProfileDraft] = useState("local");
  const [conversations, setConversations] = useState<LocalConversation[]>(initial.conversations);
  const [activeId, setActiveId] = useState<string | null>(initial.activeId);
  const [models, setModels] = useState<ModelRecord[]>([]);
  const [providers, setProviders] = useState<ProviderSummary[]>([]);
  const [selectedProvider, setSelectedProvider] = useState("");
  const [selectedModel, setSelectedModel] = useState("");
  const [health, setHealth] = useState<"starting" | "online" | "offline">("starting");
  const [healthMessage, setHealthMessage] = useState("正在连接本地 Python 服务…");
  const [zoomFactor, setZoomFactor] = useState(1);
  const [running, setRunning] = useState(false);
  const [prompt, setPrompt] = useState("");
  const [files, setFiles] = useState<File[]>([]);
  const [settingsOpen, setSettingsOpen] = useState(false);
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [appInfo, setAppInfo] = useState<AppInfo | null>(null);
  const [refreshingModels, setRefreshingModels] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [showProfileMenu, setShowProfileMenu] = useState(false);
  const [storageWarning, setStorageWarning] = useState("");
  const activeRequest = useRef<string | null>(null);
  const activeConversation = useRef<string | null>(activeId);
  const messagesEnd = useRef<HTMLDivElement | null>(null);
  const inputRef = useRef<HTMLTextAreaElement | null>(null);
  const fileInputRef = useRef<HTMLInputElement | null>(null);

  const currentConversation = conversations.find((item) => item.id === activeId) || null;
  const currentWorkspacePath = currentConversation?.workspacePath || "";
  const workspaceLabel = currentWorkspacePath.split(/[\\/]/).filter(Boolean).at(-1) || "设置工作区";
  const selectedModelRecord = models.find((item) => item.id === selectedModel);
  const providerOptions = useMemo(() => {
    const items = new Map<string, string>();
    for (const provider of providers) items.set(provider.id, provider.displayName || provider.id);
    for (const model of models) {
      if (model.provider && !items.has(model.provider)) items.set(model.provider, model.provider);
    }
    return Array.from(items, ([id, label]) => ({ id, label }));
  }, [models, providers]);
  const selectedProviderModels = models.filter((item) => item.provider === selectedProvider);
  const canSend = Boolean(prompt.trim()) && Boolean(selectedModel) && health === "online" && !running;

  useEffect(() => { activeConversation.current = activeId; }, [activeId]);

  useEffect(() => {
    void window.studyAgent.getZoomFactor()
      .then((value) => setZoomFactor(Number(value) || 1))
      .catch((reason) => setError(reason instanceof Error ? reason.message : String(reason)));
  }, []);

  useEffect(() => {
    if (!activeId) return;
    let cancelled = false;
    void window.studyAgent.getWorkspace(username, activeId).then((workspacePath) => {
      if (cancelled) return;
      setConversations((items) => items.map((item) =>
        item.id === activeId ? { ...item, workspacePath: workspacePath || undefined } : item
      ));
    }).catch((reason) => {
      if (!cancelled) setError(reason instanceof Error ? reason.message : String(reason));
    });
    return () => { cancelled = true; };
  }, [activeId, username]);


  useEffect(() => {
    try {
      localStorage.setItem(storageKey(username), JSON.stringify({ conversations, activeId }));
      setStorageWarning("");
    } catch {
      setStorageWarning("本地聊天历史保存失败。请导出重要对话，并检查应用存储空间。");
    }
  }, [username, conversations, activeId]);

  useEffect(() => {
    void window.studyAgent.getAppInfo().then(setAppInfo).catch((reason) => {
      setHealthMessage(String(reason));
      setHealth("offline");
    });
  }, []);

  const loadModels = useCallback(async () => {
    const next = await window.studyAgent.getModels();
    setModels(next);
    setSelectedModel((previous) => next.some((item) => item.id === previous) ? previous : (next[0]?.id || ""));
  }, []);

  const loadProviders = useCallback(async () => {
    const next = await window.studyAgent.getProviders();
    setProviders(next);
  }, []);

  useEffect(() => {
    void loadProviders().catch((reason) => setError(reason instanceof Error ? reason.message : String(reason)));
  }, [loadProviders]);

  useEffect(() => {
    const current = selectedModelRecord?.provider;
    if (current && current !== selectedProvider) {
      setSelectedProvider(current);
      return;
    }
    if (!selectedProvider || !providerOptions.some((item) => item.id === selectedProvider)) {
      setSelectedProvider(current || providerOptions[0]?.id || "");
    }
  }, [providerOptions, selectedModelRecord?.provider, selectedProvider]);

  const checkHealth = useCallback(async () => {
    try {
      const value = await window.studyAgent.getHealth();
      if (value.status === "ok") {
        setHealth("online");
        setHealthMessage("Python Agent 服务正常运行");
        await loadModels();
      } else if (value.status === "starting") {
        setHealth("starting");
        setHealthMessage("正在启动 Python Agent 服务…");
      } else {
        setHealth("offline");
        setHealthMessage(value.error || "本地 Agent 服务不可用");
      }
    } catch (reason) {
      setHealth("offline");
      setHealthMessage(reason instanceof Error ? reason.message : String(reason));
    }
  }, [loadModels]);

  useEffect(() => {
    void checkHealth();
    const timer = window.setInterval(() => { void checkHealth(); }, 8000);
    return () => window.clearInterval(timer);
  }, [checkHealth]);

  const createNewChat = useCallback(() => {
    if (running) return;
    const conversation = createConversation();
    setConversations((items) => [conversation, ...items]);
    setActiveId(conversation.id);
    setFiles([]);
    setPrompt("");
    setError("");
    inputRef.current?.focus();
  }, [running]);

  useEffect(() => {
    const unsubscribe = window.studyAgent.onCommand((command) => {
      if (command === "new-chat") createNewChat();
      if (command === "open-settings") setSettingsOpen(true);
    });
    return unsubscribe;
  }, [createNewChat]);

  useEffect(() => {
    const unsubscribe = window.studyAgent.onChatEvent((event: ChatStreamEvent) => {
      if (event.requestId !== activeRequest.current) return;
      const conversationId = activeConversation.current;
      if (!conversationId) return;
      setConversations((items) => items.map((conversation) => {
        if (conversation.id !== conversationId) return conversation;
        const nextMessages = [...conversation.messages];
        const index = nextMessages.length - 1;
        const assistant = nextMessages[index];
        if (!assistant || assistant.role !== "assistant") return conversation;
        if (event.type === "status") {
          const statuses = assistant.statuses || [];
          if (statuses[statuses.length - 1] !== event.text) {
            nextMessages[index] = { ...assistant, statuses: [...statuses, event.text].slice(-40) };
          }
        } else if (event.type === "delta") {
          nextMessages[index] = { ...assistant, content: assistant.content + event.text };
        } else if (event.type === "error") {
          nextMessages[index] = {
            ...assistant,
            content: assistant.content + (assistant.content ? "\n\n" : "") + "⚠️ " + event.message,
            done: true
          };
        } else if (event.type === "done") {
          nextMessages[index] = { ...assistant, done: true };
        }
        return { ...conversation, messages: nextMessages };
      }));
    });
    return unsubscribe;
  }, []);

  useEffect(() => {
    messagesEnd.current?.scrollIntoView({ behavior: running ? "auto" : "smooth", block: "end" });
  }, [currentConversation?.messages.length, currentConversation?.messages.at(-1)?.content, running]);

  const switchProfile = useCallback(() => {
    if (running) {
      setProfileDraft(username);
      return;
    }
    try {
      const next = normalizeUsername(profileDraft);
      if (next === username) {
        setProfileDraft(next);
        return;
      }
      const loaded = readConversations(next);
      setUsername(next);
      setProfileDraft(next);
      setConversations(loaded.conversations);
      setActiveId(loaded.activeId);
      setFiles([]);
      setPrompt("");
      setNotice("已切换到 Profile：" + next);
      setError("");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
      setProfileDraft(username);
    }
  }, [profileDraft, running, username]);

  const selectFiles = useCallback((incoming: FileList | File[]) => {
    const additions = Array.from(incoming);
    const next = [...files];
    for (const file of additions) {
      if (next.some((item) => item.name === file.name && item.size === file.size && item.lastModified === file.lastModified)) continue;
      next.push(file);
    }
    const total = next.reduce((sum, item) => sum + item.size, 0);
    if (next.length > MAX_FILE_COUNT) {
      setError("单次最多上传 " + MAX_FILE_COUNT + " 个文件。");
      return;
    }
    if (total > MAX_FILE_BYTES) {
      setError("附件总大小不能超过 48 MiB。");
      return;
    }
    setError("");
    setFiles(next);
  }, [files]);

  const sendMessage = useCallback(async () => {
    if (running) {
      if (activeRequest.current) {
        await window.studyAgent.cancelChat(activeRequest.current);
        setNotice("已发送取消请求。");
      }
      return;
    }
    const question = prompt.trim();
    if (!question) return;
    if (health !== "online") {
      setError("本地 Python Agent 尚未就绪。");
      return;
    }
    if (!selectedModel) {
      setError("没有可用模型。请先在 config/providers.json 中配置 Provider 和 Model。");
      setSettingsOpen(true);
      return;
    }
    if (files.length && !currentConversation?.workspacePath) {
      setError("上传课件前，请先点击顶部的“设置工作区”，选择当前对话的文件夹。课件原件会保存在工作区的 materials/ 中。");
      return;
    }
    if (files.some(isImageFile)) {
      setError("当前 API-only 模式不支持图片作为视觉输入。请移除图片附件。");
      return;
    }
    if (selectedModelRecord?.pricing_unknown && !window.confirm(
      "该模型由 Provider 的 /models 接口自动发现，但费用或 credit 状态未知。请先核实 Provider 定价。继续使用可能产生费用。\n\n是否继续？"
    )) return;

    const conversation = currentConversation || createConversation();
    const userMessage: LocalMessage = {
      id: crypto.randomUUID(),
      role: "user",
      content: question,
      createdAt: Date.now(),
      attachments: files.map((file) => file.name),
      done: true
    };
    const assistantMessage: LocalMessage = {
      id: crypto.randomUUID(),
      role: "assistant",
      content: "",
      createdAt: Date.now(),
      statuses: [],
      done: false
    };
    const nextMessages = [...conversation.messages, userMessage, assistantMessage];
    const targetId = conversation.id;
    setConversations((items) => {
      const exists = items.some((item) => item.id === targetId);
      const updated = {
        ...conversation,
        title: conversation.messages.length ? conversation.title : messageTitle(question),
        messages: nextMessages
      };
      return exists ? items.map((item) => item.id === targetId ? updated : item) : [updated, ...items];
    });
    setActiveId(targetId);
    activeConversation.current = targetId;
    setPrompt("");
    const filesForRequest = files;
    setFiles([]);
    setRunning(true);
    setError("");
    setNotice("");
    const requestId = crypto.randomUUID();
    activeRequest.current = requestId;

    try {
      const filePayload = await Promise.all(filesForRequest.map(async (file) => ({
        name: file.name,
        type: file.type || "application/octet-stream",
        bytes: await file.arrayBuffer()
      })));
      const history = [...conversation.messages, userMessage]
        .filter((message) => message.role === "user" || message.done)
        .map((message) => ({ role: message.role, content: message.content }));
      const completion = await window.studyAgent.startChat({
        requestId,
        username,
        taskId: targetId,
        model: selectedModel,
        allowUnknownCost: Boolean(selectedModelRecord?.pricing_unknown),
        messages: history,
        files: filePayload
      });
      // The IPC return value is authoritative for the final response. Streaming
      // delta events remain useful for live rendering, but must not be the only
      // way the completed message reaches React.
      setConversations((items) => items.map((item) => {
        if (item.id !== targetId) return item;
        const next = [...item.messages];
        const assistantIndex = next.findIndex((message) => message.id === assistantMessage.id);
        if (assistantIndex < 0) return item;
        const current = next[assistantIndex];
        const content = completion.content || current.content;
        const errorSuffix = completion.error
          ? (content ? "\\n\\n" : "") + "⚠️ " + completion.error
          : "";
        next[assistantIndex] = { ...current, content: content + errorSuffix, done: true };
        return { ...item, messages: next };
      }));
    } catch (reason) {
      const message = reason instanceof Error ? reason.message : String(reason);
      setConversations((items) => items.map((item) => {
        if (item.id !== targetId) return item;
        const next = [...item.messages];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.done) {
          next[next.length - 1] = {
            ...last,
            content: last.content + (last.content ? "\n\n" : "") + (message.includes("取消") ? "⏹ " : "⚠️ ") + message,
            done: true
          };
        }
        return { ...item, messages: next };
      }));
    } finally {
      // The IPC promise resolves only after the main process has consumed a
      // terminal SSE frame. Mark the message complete here as a second guard
      // in case the corresponding Renderer event was queued behind the IPC reply.
      setConversations((items) => items.map((item) => {
        if (item.id !== targetId) return item;
        const next = [...item.messages];
        const last = next[next.length - 1];
        if (last?.role === "assistant" && !last.done) {
          next[next.length - 1] = { ...last, done: true };
        }
        return { ...item, messages: next };
      }));
      activeRequest.current = null;
      setRunning(false);
      inputRef.current?.focus();
    }
  }, [currentConversation, files, health, prompt, running, selectedModel, selectedModelRecord, username]);

  const chooseWorkspace = useCallback(async () => {
    if (running || !currentConversation) return;
    setError("");
    try {
      const selected = await window.studyAgent.selectWorkspace(username, currentConversation.id);
      if (!selected) return;
      setConversations((items) => items.map((item) =>
        item.id === currentConversation.id ? { ...item, workspacePath: selected } : item
      ));
      setNotice("已为当前对话设置工作区：" + selected);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, [currentConversation, running, username]);

  const clearWorkspace = useCallback(async () => {
    if (running || !currentConversation || !currentWorkspacePath) return;
    if (!window.confirm("取消当前对话的工作区绑定？已保存的课件和生成文件不会被删除。")) return;
    try {
      await window.studyAgent.clearWorkspace(username, currentConversation.id);
      setConversations((items) => items.map((item) =>
        item.id === currentConversation.id ? { ...item, workspacePath: undefined } : item
      ));
      setNotice("已解除当前对话的工作区绑定；文件保留在原文件夹中。");
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, [currentConversation, currentWorkspacePath, running, username]);

  const openWorkspace = useCallback(async () => {
    if (!currentConversation || !currentWorkspacePath) return;
    try {
      await window.studyAgent.openWorkspace(username, currentConversation.id);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, [currentConversation, currentWorkspacePath, username]);

  const changeZoom = useCallback(async (delta: number) => {
    try {
      const next = Math.max(0.8, Math.min(1.5, Math.round((zoomFactor + delta) * 10) / 10));
      const saved = await window.studyAgent.setZoomFactor(next);
      setZoomFactor(saved);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    }
  }, [zoomFactor]);

  const refreshProviderModels = useCallback(async () => {
    setRefreshingModels(true);
    setError("");
    try {
      const result = await window.studyAgent.refreshModels();
      await loadModels();
      const failures = Object.entries(result.providers || {}).filter(([, value]) => !value.ok);
      setNotice("模型目录刷新完成，共 " + (result.count || 0) + " 个模型。" +
        (failures.length ? " 部分 Provider 未成功：" + failures.map(([name]) => name).join("、") : ""));
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : String(reason));
    } finally {
      setRefreshingModels(false);
    }
  }, [loadModels]);

  const saveProvider = useCallback(async (input: ProviderEditorInput) => {
    if (running) throw new Error("当前有任务正在运行，请等待任务完成后再修改 Provider。");
    await window.studyAgent.saveProvider(input);
    await window.studyAgent.restartBackend();
    await loadProviders();
    await refreshProviderModels();
  }, [loadProviders, refreshProviderModels, running]);

  const deleteProvider = useCallback(async (providerId: string) => {
    if (running) throw new Error("当前有任务正在运行，请等待任务完成后再删除 Provider。");
    await window.studyAgent.deleteProvider(providerId);
    await window.studyAgent.restartBackend();
    await loadProviders();
    await refreshProviderModels();
  }, [loadProviders, refreshProviderModels, running]);

  const deleteConversation = useCallback((id: string) => {
    if (running) return;
    const target = conversations.find((item) => item.id === id);
    if (!target || !window.confirm("永久删除对话“" + target.title + "”？")) return;
    const remaining = conversations.filter((item) => item.id !== id);
    if (remaining.length) {
      setConversations(remaining);
      if (activeId === id) setActiveId(remaining[0].id);
    } else {
      const fresh = createConversation();
      setConversations([fresh]);
      setActiveId(fresh.id);
    }
  }, [activeId, conversations, running]);

  const exportHistory = useCallback(async () => {
    const payload = JSON.stringify({
      format: "study-agent-history",
      version: 1,
      username,
      exportedAt: new Date().toISOString(),
      conversations
    }, null, 2);
    const result = await window.studyAgent.exportHistory(payload);
    if (!result.cancelled) setNotice("对话历史已导出：" + result.path);
  }, [conversations, username]);

  const importHistory = useCallback(async () => {
    try {
      const result = await window.studyAgent.importHistory();
      if (result.cancelled || !result.content) return;
      const value = JSON.parse(result.content);
      const inputItems = Array.isArray(value) ? value : value.conversations;
      if (!Array.isArray(inputItems)) throw new Error("文件不包含 conversations 数组。");
      const imported = inputItems.map(sanitizeImportedConversation).filter(Boolean) as LocalConversation[];
      if (!imported.length) throw new Error("文件中没有可导入的有效对话。");
      const existingIds = new Set(conversations.map((item) => item.id));
      const unique = imported.map((item) => existingIds.has(item.id) ? { ...item, id: crypto.randomUUID() } : item);
      setConversations((items) => [...unique, ...items]);
      setNotice("成功导入 " + unique.length + " 个对话。");
      setError("");
    } catch (reason) {
      setError("导入失败：" + (reason instanceof Error ? reason.message : String(reason)));
    }
  }, [conversations]);

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void sendMessage();
    }
  };

  const handleDrop = (event: DragEvent<HTMLDivElement>) => {
    event.preventDefault();
    selectFiles(event.dataTransfer.files);
  };

  const openFolder = async (target: "config" | "data" | "logs" | "config-file") => {
    const result = await window.studyAgent.openLocation(target);
    if (result) setError(result);
  };

  return (
    <div className={"app-shell" + (sidebarCollapsed ? " sidebar-collapsed" : "")}>
      <aside className="sidebar">
        <div className="brand-row">
          <div className="brand-mark"><GraduationCap size={21} /></div>
          <div className="brand-copy"><strong>Study Agent</strong><span>Personal learning workspace</span></div>
          <button className="icon-button quiet" title="设置" onClick={() => setSettingsOpen(true)}><Settings2 size={18} /></button>
        </div>
        <button className="new-chat-button" onClick={createNewChat} disabled={running}>
          <Plus size={17} /> 新建对话 <span>Ctrl N</span>
        </button>
        <div className="sidebar-section-title"><span>最近对话</span><span>{conversations.length}</span></div>
        <div className="conversation-list">
          {conversations.map((conversation) => (
            <div className={"conversation-row" + (conversation.id === activeId ? " active" : "")} key={conversation.id}>
              <button className="conversation-select" onClick={() => { if (!running) { setActiveId(conversation.id); setFiles([]); setError(""); } }} disabled={running} title={conversation.title}>
                <MessageSquare size={15} /><span>{conversation.title}</span>
              </button>
              <button className="conversation-delete" title="删除对话" onClick={() => deleteConversation(conversation.id)} disabled={running}><Trash2 size={14} /></button>
            </div>
          ))}
          {conversations.length === 0 && <div className="empty-sidebar">还没有对话</div>}
        </div>
        <div className="sidebar-bottom">
          <button className="profile-button" onClick={() => setShowProfileMenu((value) => !value)}>
            <div className="profile-avatar">{username.slice(0, 1).toUpperCase()}</div>
            <div className="profile-copy"><strong>{username}</strong><span>本地学习 Profile</span></div>
          </button>
          {showProfileMenu && (
            <div className="profile-menu">
              <label>切换 Profile</label>
              <input value={profileDraft} onChange={(event) => setProfileDraft(event.target.value)} onKeyDown={(event) => { if (event.key === "Enter") switchProfile(); }} />
              <button className="primary-small" onClick={() => { switchProfile(); setShowProfileMenu(false); }}>切换</button>
              <p>用户名仅用于本机学习数据隔离，不是登录认证。</p>
            </div>
          )}
          <div className="sidebar-links">
            <button onClick={() => setSettingsOpen(true)}><Settings2 size={16} /> 设置与数据</button>
            <div className="backend-indicator"><span className={"health-dot " + health}></span><span>{health === "online" ? "Agent 已连接" : health === "starting" ? "启动中" : "Agent 离线"}</span></div>
          </div>
          <div className="sidebar-footer">Electron · React · TypeScript</div>
        </div>
      </aside>

      <main className="main-panel">
        <header className="topbar">
          <button className="icon-button sidebar-toggle" title={sidebarCollapsed ? "展开侧边栏" : "收起侧边栏"} aria-label={sidebarCollapsed ? "展开侧边栏" : "收起侧边栏"} onClick={() => setSidebarCollapsed((value) => !value)}><PanelLeft size={18} /></button>
          <div className="topbar-title"><div className="eyebrow">LEARNING ASSISTANT</div><strong>{currentConversation?.title || "新对话"}</strong></div>
          <div className="topbar-actions">
            <div className="workspace-control">
              <button
                className={"workspace-button" + (currentWorkspacePath ? " configured" : "")}
                title={currentWorkspacePath || "为当前对话选择一个可读写工作区"}
                onClick={() => void chooseWorkspace()}
                disabled={running || !currentConversation}
              >
                <Folder size={14} />
                <span>{workspaceLabel}</span>
              </button>
              {currentWorkspacePath && (
                <>
                  <button className="icon-button tiny" title="在文件管理器中打开工作区" onClick={() => void openWorkspace()}>
                    <FolderOpen size={14} />
                  </button>
                  <button className="icon-button tiny" title="解除工作区绑定" onClick={() => void clearWorkspace()} disabled={running}>
                    <X size={13} />
                  </button>
                </>
              )}
            </div>
            <div className="zoom-control" title="调整全局字体与界面大小">
              <button className="zoom-button" aria-label="缩小界面" onClick={() => void changeZoom(-0.1)} disabled={zoomFactor <= 0.8}>A−</button>
              <span>{Math.round(zoomFactor * 100)}%</span>
              <button className="zoom-button" aria-label="放大界面" onClick={() => void changeZoom(0.1)} disabled={zoomFactor >= 1.5}>A+</button>
            </div>
            <div className={"connection-pill " + health}><span className="health-dot"></span>{health === "online" ? "本地服务正常" : health === "starting" ? "服务启动中" : "服务离线"}</div>
            <div className="model-selector-wrap">
              <Cloud size={15} />
              <select
                aria-label="选择模型提供商"
                className="provider-select"
                value={selectedProvider}
                onChange={(event) => {
                  const providerId = event.target.value;
                  setSelectedProvider(providerId);
                  const first = models.find((item) => item.provider === providerId);
                  setSelectedModel(first?.id || "");
                }}
                disabled={!providerOptions.length || running}
              >
                {providerOptions.length === 0 && <option value="">没有 Provider</option>}
                {providerOptions.map((provider) => <option value={provider.id} key={provider.id}>{provider.label}</option>)}
              </select>
              <select
                aria-label="选择模型"
                className="model-select"
                value={selectedModel}
                onChange={(event) => setSelectedModel(event.target.value)}
                disabled={!selectedProviderModels.length || running}
              >
                {selectedProviderModels.length === 0 && <option value="">未发现模型</option>}
                {selectedProviderModels.map((model) => (
                  <option value={model.id} key={model.id}>
                    {(model.display_name || model.id).split(" · ")[0] + (model.pricing_unknown ? " · 费用未知" : "")}
                  </option>
                ))}
              </select>
              <button className="icon-button tiny" title="刷新 Provider 模型列表" onClick={() => void refreshProviderModels()} disabled={refreshingModels || running}><RefreshCw size={14} className={refreshingModels ? "spin" : ""} /></button>
            </div>
            <button className="icon-button" title="设置" onClick={() => setSettingsOpen(true)}><Settings2 size={18} /></button>
          </div>
        </header>

        <section className="chat-scroll" onDragOver={(event) => { if (event.dataTransfer.types.includes("Files")) event.preventDefault(); }} onDrop={handleDrop}>
          {!currentConversation?.messages.length ? (
            <div className="welcome-panel">
              <div className="welcome-icon"><Sparkles size={25} /></div>
              <div className="welcome-kicker">YOUR AI LEARNING PARTNER</div>
              <h1>今天想学习什么？</h1>
              <p>提出问题、上传课程资料，或让 Study Agent 一步步带你理解复杂概念。</p>
              <div className="welcome-features">
                <div><MessageSquare size={16} /><span>多轮学习对话</span></div>
                <div><FileText size={16} /><span>文档内容分析</span></div>
                <div><Activity size={16} /><span>推理与检索进度</span></div>
                <div><GraduationCap size={16} /><span>知识状态追踪</span></div>
              </div>
              {health === "online" && !models.length && <div className="setup-hint"><AlertCircle size={16} /><span>尚未发现可用模型。请先配置 Provider。</span><button onClick={() => setSettingsOpen(true)}>打开设置</button></div>}
            </div>
          ) : (
            <div className="messages-container">
              {currentConversation.messages.map((message) => (
                <article className={"message-row " + message.role} key={message.id}>
                  <div className={"message-avatar " + message.role}>{message.role === "user" ? username.slice(0, 1).toUpperCase() : <Sparkles size={16} />}</div>
                  <div className="message-body">
                    <div className="message-author">{message.role === "user" ? username : "Study Agent"}</div>
                    {message.role === "assistant" && Boolean(message.statuses?.length) && (
                      <div className={"status-timeline" + (message.done ? " completed" : "")}>
                        <div className="status-heading">{message.done ? <Check size={13} /> : <LoaderCircle size={13} className="spin" />}<span>{message.done ? "执行过程" : "正在处理"}</span></div>
                        {(message.statuses || []).map((status, index) => <div className="status-item" key={index}><span></span><p>{status}</p></div>)}
                      </div>
                    )}
                    {message.role === "user" ? <div className="user-message-text">{message.content}</div> : (
                      <div className="assistant-message-content">
                        {message.content ? <MarkdownContent content={message.content} /> : (!message.done && <div className="thinking-placeholder"><span></span><span></span><span></span><em>正在组织回答…</em></div>)}
                      </div>
                    )}
                    {Boolean(message.attachments?.length) && <div className="message-file-list">{message.attachments?.map((name) => <span key={name}><File size={13} />{name}</span>)}</div>}
                    {message.role === "assistant" && message.done && Boolean(message.content.trim()) && (
                      <div className="message-tools"><button onClick={() => void navigator.clipboard.writeText(message.content)}><Clipboard size={13} /> 复制 Markdown</button></div>
                    )}
                  </div>
                </article>
              ))}
              <div ref={messagesEnd} />
            </div>
          )}
        </section>

        <div className="composer-area">
          {notice && <div className="notice-line"><Check size={14} />{notice}<button onClick={() => setNotice("")}><X size={13} /></button></div>}
          {error && <div className="error-line"><AlertCircle size={14} />{error}<button onClick={() => setError("")}><X size={13} /></button></div>}
          {storageWarning && <div className="error-line"><AlertCircle size={14} />{storageWarning}</div>}
          {files.length > 0 && <div className="attachment-list">{files.map((file) => (
            <div className="attachment-chip" key={file.name + file.size + file.lastModified}>
              <FileText size={14} /><span>{file.name}</span><small>{formatBytes(file.size)}</small>
              <button onClick={() => setFiles((current) => current.filter((item) => item !== file))} title="移除附件"><X size={13} /></button>
            </div>
          ))}</div>}
          <div className="composer-box">
            <textarea ref={inputRef} value={prompt} onChange={(event) => setPrompt(event.target.value.slice(0, MAX_INPUT_LENGTH))} onKeyDown={handleKeyDown}
              placeholder={health === "online" ? "输入问题，开始学习…" : "等待本地 Agent 服务启动…"} rows={2} disabled={health !== "online" && !running} />
            <div className="composer-toolbar">
              <div className="composer-left">
                <button className="attach-button" onClick={() => fileInputRef.current?.click()} disabled={running}><Paperclip size={15} /> 添加文件</button>
                <input ref={fileInputRef} type="file" multiple hidden onChange={(event) => { if (event.target.files) selectFiles(event.target.files); event.target.value = ""; }} />
                <span>Enter 发送 · Shift + Enter 换行</span>
                {files.length > 0 && <span className="file-count">{files.length} 个附件</span>}
              </div>
              <div className="composer-right">
                <span>{prompt.length}/{MAX_INPUT_LENGTH}</span>
                <button className={"send-button" + (running ? " cancel" : "")} onClick={() => void sendMessage()} disabled={!running && !canSend}>
                  {running ? <><Square size={13} fill="currentColor" /> 取消</> : <><Send size={15} /> 发送</>}
                </button>
              </div>
            </div>
          </div>
          <div className="composer-footnote"><ShieldCheck size={13} /> {currentWorkspacePath ? "Agent 仅可在当前对话工作区内读取和写入文件；课件原件保存在 materials/，生成文件默认保存在 outputs/。" : "设置工作区后，Agent 才能读取课件、保存讲义和写入文件。"} 文档内容在本机提取；当前 API-only 模式尚不支持图片视觉输入。</div>
        </div>
      </main>

      {settingsOpen && (
        <div className="modal-backdrop" onMouseDown={(event) => { if (event.target === event.currentTarget) setSettingsOpen(false); }}>
          <section className="settings-modal">
            <div className="modal-header">
              <div><div className="eyebrow">APPLICATION</div><h2>设置与数据</h2><p>管理 Provider、模型和本地数据。</p></div>
              <button className="icon-button" onClick={() => setSettingsOpen(false)}><X size={18} /></button>
            </div>
            <div className="settings-status">
              <div className={"health-large " + health}><Activity size={18} /></div>
              <div><strong>{health === "online" ? "Study Agent 正常运行" : health === "starting" ? "正在启动服务" : "服务暂不可用"}</strong><span>{healthMessage}</span></div>
              <button className="icon-button" title="检查连接" onClick={() => void checkHealth()}><RefreshCw size={16} /></button>
            </div>
            <div className="settings-section">
              <h3><Cloud size={16} /> 模型与 Provider</h3>
              <p>在这里添加 API 提供商。API Key 仅在编辑时输入，列表不会回显密钥；模型由 Agent 自动发现，不需要写入 providers.json。</p>
              <ProviderManager
                providers={providers}
                disabled={running || refreshingModels}
                onSave={saveProvider}
                onDelete={deleteProvider}
              />
              <div className="path-row"><code>{appInfo?.configFile || "读取配置路径中…"}</code><button onClick={() => void openFolder("config-file")}>高级：打开配置文件</button></div>
              <div className="settings-actions">
                <button onClick={() => void openFolder("config")}><Folder size={15} /> 打开配置目录</button>
                <button onClick={() => void refreshProviderModels()} disabled={refreshingModels || running}><RefreshCw size={15} className={refreshingModels ? "spin" : ""} /> 重新发现模型</button>
              </div>
              <div className="settings-tip">保存或删除 Provider 后会自动重启 Python Backend 并刷新模型目录。直接在 JSON 文件中修改时，仍需手动重启 Backend。</div>
            </div>
            <div className="settings-section">
              <h3><HardDrive size={16} /> 本地存储</h3>
              <div className="path-row"><code>{appInfo?.dataDir || "读取数据路径中…"}</code><button onClick={() => void openFolder("data")}>打开数据目录</button></div>
              <div className="path-row"><code>{appInfo?.logFile || "读取日志路径中…"}</code><button onClick={() => void openFolder("logs")}>打开日志目录</button></div>
              <div className="settings-actions">
                <button onClick={() => void exportHistory()}><ArrowDown size={15} /> 导出当前 Profile 历史</button>
                <button onClick={() => void importHistory()}><Upload size={15} /> 导入历史文件</button>
              </div>
              <div className="settings-tip">聊天记录保存在 Electron 本地存储；学习知识图谱保存在独立 SQLite 数据目录。不同用户名的学习数据相互隔离。工作区按“Profile + 对话”绑定，解除绑定不会删除实际文件。</div>
            </div>
            <div className="settings-section">
              <h3><RefreshCw size={16} /> 服务维护</h3>
              <div className="settings-actions">
                <button onClick={() => void window.studyAgent.getCacheInfo().then((value) => setNotice("模型能力缓存：" + formatBytes(value.server?.bytes || 0) + "，" + (value.server?.items || 0) + " 项。"))}><Activity size={15} /> 查看缓存占用</button>
                <button onClick={() => void window.studyAgent.clearCache().then((value) => setNotice(value.cleared ? "模型能力缓存已清除。" : (value.error || "清除缓存失败。"))).catch((reason) => setError(String(reason)))}><Trash2 size={15} /> 清除模型能力缓存</button>
                <button disabled={health !== "online"} onClick={() => void window.studyAgent.restartBackend().then(async () => { await checkHealth(); await loadModels(); setNotice("Python 后端已重启，模型目录已重新读取。"); }).catch((reason) => setError(String(reason)))}><RefreshCw size={15} /> 重启 Python 后端</button>
              </div>
            </div>
            <div className="modal-footer"><span>Study Agent {appInfo?.version || "1.0.0"} · {appInfo?.packaged ? "正式打包版" : "开发模式"}</span><button className="primary-button" onClick={() => setSettingsOpen(false)}>完成</button></div>
          </section>
        </div>
      )}
    </div>
  );
}
