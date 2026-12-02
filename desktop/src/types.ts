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

export interface ChatFile {
  name: string;
  type: string;
  bytes: ArrayBuffer;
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
  getHealth(): Promise<{ status: string; error?: string; models?: string[]; web_model_enabled?: boolean }>;
  getModels(): Promise<ModelRecord[]>;
  refreshModels(): Promise<{ status: string; count?: number; providers?: Record<string, { ok: boolean; error?: string }> }>;
  getCacheInfo(): Promise<{ server?: { bytes?: number; items?: number } }>;
  clearCache(): Promise<{ cleared: boolean; error?: string }>;
  startChat(request: ChatRequest): Promise<void>;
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
