import { contextBridge, ipcRenderer } from "electron";
import type {
  AppInfo,
  ChatRequest,
  ChatStreamEvent,
  DesktopCommand,
  ModelRecord,
  StudyAgentBridge,
  ProviderEditorInput
} from "./types";

const bridge: StudyAgentBridge = {
  getAppInfo: () => ipcRenderer.invoke("app:get-info") as Promise<AppInfo>,
  getWorkspace: (username, taskId) => ipcRenderer.invoke("workspace:get", username, taskId),
  selectWorkspace: (username, taskId) => ipcRenderer.invoke("workspace:select", username, taskId),
  clearWorkspace: (username, taskId) => ipcRenderer.invoke("workspace:clear", username, taskId),
  openWorkspace: (username, taskId) => ipcRenderer.invoke("workspace:open", username, taskId),
  getZoomFactor: () => ipcRenderer.invoke("ui:get-zoom"),
  setZoomFactor: (value) => ipcRenderer.invoke("ui:set-zoom", value),
  getHealth: () => ipcRenderer.invoke("backend:health"),
  getModels: () => ipcRenderer.invoke("backend:models") as Promise<ModelRecord[]>,
  getProviders: () => ipcRenderer.invoke("providers:list"),
  saveProvider: (input: ProviderEditorInput) => ipcRenderer.invoke("providers:save", input),
  deleteProvider: (providerId: string) => ipcRenderer.invoke("providers:delete", providerId),
  refreshModels: () => ipcRenderer.invoke("backend:refresh-models"),
  getCacheInfo: () => ipcRenderer.invoke("backend:cache-info"),
  clearCache: () => ipcRenderer.invoke("backend:clear-cache"),
  startChat: (request: ChatRequest) => ipcRenderer.invoke("chat:start", request),
  cancelChat: (requestId: string) => ipcRenderer.invoke("chat:cancel", requestId),
  openLocation: (location) => ipcRenderer.invoke("app:open-location", location),
  exportHistory: (payload: string) => ipcRenderer.invoke("app:export-history", payload),
  importHistory: () => ipcRenderer.invoke("app:import-history"),
  restartBackend: () => ipcRenderer.invoke("backend:restart"),
  onChatEvent: (callback: (event: ChatStreamEvent) => void) => {
    const listener = (_event: Electron.IpcRendererEvent, payload: ChatStreamEvent) => callback(payload);
    ipcRenderer.on("chat:event", listener);
    return () => ipcRenderer.removeListener("chat:event", listener);
  },
  onCommand: (callback: (command: DesktopCommand) => void) => {
    const listener = (_event: Electron.IpcRendererEvent, command: DesktopCommand) => callback(command);
    ipcRenderer.on("desktop:command", listener);
    return () => ipcRenderer.removeListener("desktop:command", listener);
  }
};

contextBridge.exposeInMainWorld("studyAgent", bridge);
