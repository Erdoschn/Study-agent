export interface AppInfo {
  version: string;
  configDir: string;
  configFile: string;
  dataDir: string;
  logFile: string;
  apiBaseUrl: string;
  packaged: boolean;
}

export interface ModelRecord {
  id: string;
  display_name?: string;
  provider?: string;
  pricing_unknown?: boolean;
  attachment_mode?: string;
}

export interface ProviderSummary {
  id: string;
  displayName: string;
  type: string;
  baseUrl: string;
  enabled: boolean;
  apiKeyConfigured: boolean;
  apiKeyHeader: string;
}

export interface ProviderEditorInput {
  id: string;
  displayName: string;
  baseUrl: string;
  apiKey: string;
  apiKeyHeader: string;
  enabled: boolean;
  clearApiKey: boolean;
}

export interface ChatFile {
  name: string;
  type: string;
  bytes: ArrayBuffer;
}

export interface ChatCompletionResult {
  content: string;
  error?: string;
}

export interface ChatRequest {
  requestId: string;
  username: string;
  taskId: string;
  model: string;
  allowUnknownCost: boolean;
  messages: Array<{ role: "user" | "assistant" | "system"; content: string }>;
  files: ChatFile[];
}

export type ChatStreamEvent =
  | { requestId: string; type: "status"; text: string }
  | { requestId: string; type: "delta"; text: string }
  | { requestId: string; type: "done" }
  | { requestId: string; type: "error"; message: string };

export type DesktopCommand = "new-chat" | "open-settings";

export interface StudyAgentBridge {
  getAppInfo(): Promise<AppInfo>;
  getWorkspace(username: string, taskId: string): Promise<string | null>;
  selectWorkspace(username: string, taskId: string): Promise<string | null>;
  clearWorkspace(username: string, taskId: string): Promise<void>;
  openWorkspace(username: string, taskId: string): Promise<void>;
  getZoomFactor(): Promise<number>;
  setZoomFactor(value: number): Promise<number>;
  getHealth(): Promise<{ status: string; error?: string; models?: string[]; web_model_enabled?: boolean }>;
  getModels(): Promise<ModelRecord[]>;
  getProviders(): Promise<ProviderSummary[]>;
  saveProvider(input: ProviderEditorInput): Promise<void>;
  deleteProvider(providerId: string): Promise<void>;
  refreshModels(): Promise<{ status: string; count?: number; providers?: Record<string, { ok: boolean; count?: number; added?: number; error?: string }> }>;
  getCacheInfo(): Promise<{ server?: { bytes?: number; items?: number } }>;
  clearCache(): Promise<{ cleared: boolean; error?: string }>;
  startChat(request: ChatRequest): Promise<ChatCompletionResult>;
  cancelChat(requestId: string): Promise<void>;
  openLocation(location: "config" | "data" | "logs" | "config-file"): Promise<string>;
  exportHistory(payload: string): Promise<{ cancelled: boolean; path?: string }>;
  importHistory(): Promise<{ cancelled: boolean; content?: string }>;
  restartBackend(): Promise<void>;
  onChatEvent(callback: (event: ChatStreamEvent) => void): () => void;
  onCommand(callback: (command: DesktopCommand) => void): () => void;
}

declare global {
  interface Window {
    studyAgent: StudyAgentBridge;
  }
}
