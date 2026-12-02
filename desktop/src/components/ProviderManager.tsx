import { useState } from "react";
import type { FormEvent } from "react";
import { Check, Pencil, Plus, Trash2, X } from "lucide-react";
import type { ProviderEditorInput, ProviderSummary } from "../types";

interface ProviderManagerProps {
  providers: ProviderSummary[];
  disabled?: boolean;
  onSave(input: ProviderEditorInput): Promise<void>;
  onDelete(providerId: string): Promise<void>;
}

interface Draft {
  id: string;
  displayName: string;
  baseUrl: string;
  apiKey: string;
  apiKeyHeader: string;
  enabled: boolean;
  clearApiKey: boolean;
}

const EMPTY_DRAFT: Draft = {
  id: "",
  displayName: "",
  baseUrl: "",
  apiKey: "",
  apiKeyHeader: "Authorization",
  enabled: true,
  clearApiKey: false
};

export function ProviderManager({ providers, disabled = false, onSave, onDelete }: ProviderManagerProps) {
  const [editorOpen, setEditorOpen] = useState(false);
  const [editingId, setEditingId] = useState<string | null>(null);
  const [draft, setDraft] = useState<Draft>(EMPTY_DRAFT);
  const [saving, setSaving] = useState(false);
  const [formError, setFormError] = useState("");

  const openNew = () => {
    setEditingId(null);
    setDraft(EMPTY_DRAFT);
    setFormError("");
    setEditorOpen(true);
  };

  const openEdit = (provider: ProviderSummary) => {
    setEditingId(provider.id);
    setDraft({
      id: provider.id,
      displayName: provider.displayName,
      baseUrl: provider.baseUrl,
      apiKey: "",
      apiKeyHeader: provider.apiKeyHeader || "Authorization",
      enabled: provider.enabled,
      clearApiKey: false
    });
    setFormError("");
    setEditorOpen(true);
  };

  const submit = async (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setSaving(true);
    setFormError("");
    try {
      await onSave({ ...draft });
      setEditorOpen(false);
    } catch (error) {
      setFormError(error instanceof Error ? error.message : String(error));
    } finally {
      setSaving(false);
    }
  };

  const remove = async (provider: ProviderSummary) => {
    if (!window.confirm("删除 Provider“" + provider.displayName + "”？其手动配置的模型条目也会一并删除。")) return;
    setSaving(true);
    setFormError("");
    try {
      await onDelete(provider.id);
    } catch (error) {
      setFormError(error instanceof Error ? error.message : String(error));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="provider-manager">
      <div className="provider-manager-head">
        <span>已配置 {providers.length} 个提供商</span>
        <button className="provider-add-button" onClick={openNew} disabled={disabled || saving}>
          <Plus size={14} /> 添加 Provider
        </button>
      </div>
      {providers.length === 0 ? (
        <div className="provider-empty">尚未配置 Provider。添加一个兼容 OpenAI API 的服务后，Agent 会自动读取它提供的模型目录。</div>
      ) : (
        <div className="provider-list">
          {providers.map((provider) => {
            const editable = provider.type.toLowerCase() === "openai_compatible";
            return (
              <div className="provider-card" key={provider.id}>
                <div className="provider-card-main">
                  <div className="provider-card-title">
                    <strong>{provider.displayName}</strong>
                    <span className={"provider-state " + (provider.enabled ? "enabled" : "disabled")}>
                      {provider.enabled ? "已启用" : "已停用"}
                    </span>
                    {!editable && <span className="provider-state builtin">内置集成</span>}
                  </div>
                  <span className="provider-card-id">{provider.id} · {provider.apiKeyConfigured ? "API Key 已配置" : "未配置 API Key"}</span>
                  <code>{provider.baseUrl || (provider.type === "browser" ? "浏览器会话 Provider" : "由集成管理")}</code>
                </div>
                {editable && (
                  <div className="provider-card-actions">
                    <button title="编辑 Provider" onClick={() => openEdit(provider)} disabled={disabled || saving}><Pencil size={14} /></button>
                    <button title="删除 Provider" onClick={() => void remove(provider)} disabled={disabled || saving}><Trash2 size={14} /></button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {formError && !editorOpen && <div className="provider-inline-error">{formError}</div>}

      {editorOpen && (
        <div className="provider-editor-backdrop" onMouseDown={(event) => {
          if (event.target === event.currentTarget && !saving) setEditorOpen(false);
        }}>
          <form className="provider-editor" onSubmit={(event) => void submit(event)}>
            <div className="provider-editor-head">
              <div>
                <div className="eyebrow">MODEL PROVIDER</div>
                <h3>{editingId ? "编辑 Provider" : "添加 Provider"}</h3>
              </div>
              <button type="button" className="icon-button" onClick={() => setEditorOpen(false)} disabled={saving}><X size={17} /></button>
            </div>
            <label className="provider-field">
              <span>Provider ID</span>
              <input
                value={draft.id}
                onChange={(event) => setDraft((value) => ({ ...value, id: event.target.value }))}
                placeholder="例如：deepseek 或 my_gateway"
                disabled={Boolean(editingId) || saving}
                required
                maxLength={64}
              />
              <small>用于区分提供商的唯一标识。创建后不可修改。</small>
            </label>
            <label className="provider-field">
              <span>显示名称</span>
              <input value={draft.displayName} onChange={(event) => setDraft((value) => ({ ...value, displayName: event.target.value }))} placeholder="例如：DeepSeek API" maxLength={80} disabled={saving} />
            </label>
            <label className="provider-field">
              <span>API Base URL</span>
              <input value={draft.baseUrl} onChange={(event) => setDraft((value) => ({ ...value, baseUrl: event.target.value }))} placeholder="https://api.example.com/v1" type="url" required disabled={saving} />
              <small>填写 API 根地址，不要填写 /models 或 /chat/completions。</small>
            </label>
            <label className="provider-field">
              <span>API Key</span>
              <input
                type="password"
                autoComplete="new-password"
                value={draft.apiKey}
                onChange={(event) => setDraft((value) => ({ ...value, apiKey: event.target.value, clearApiKey: false }))}
                placeholder={editingId ? "已保存的密钥不会回显；留空表示保持不变" : "输入 API Key（本地保存）"}
                disabled={saving || draft.clearApiKey}
              />
              {editingId && (
                <small className="provider-secret-hint">
                  {providers.find((item) => item.id === editingId)?.apiKeyConfigured ? "当前已有密钥。不会读取或显示原始密钥。" : "当前未配置密钥。"}
                </small>
              )}
            </label>
            <label className="provider-field">
              <span>API Key 认证 Header</span>
              <select value={draft.apiKeyHeader} onChange={(event) => setDraft((value) => ({ ...value, apiKeyHeader: event.target.value }))} disabled={saving}>
                {!["Authorization", "api-key", "x-api-key"].includes(draft.apiKeyHeader) && (
                  <option value={draft.apiKeyHeader}>{draft.apiKeyHeader}（现有设置）</option>
                )}
                <option value="Authorization">Authorization: Bearer</option>
                <option value="api-key">api-key</option>
                <option value="x-api-key">x-api-key</option>
              </select>
              <small>大多数服务使用 Authorization: Bearer；按服务商文档选择其他 Header。</small>
            </label>
            {editingId && providers.find((item) => item.id === editingId)?.apiKeyConfigured && (
              <label className="provider-checkbox">
                <input type="checkbox" checked={draft.clearApiKey} onChange={(event) => setDraft((value) => ({ ...value, clearApiKey: event.target.checked, apiKey: "" }))} disabled={saving} />
                清除已保存的 API Key
              </label>
            )}
            <label className="provider-checkbox">
              <input type="checkbox" checked={draft.enabled} onChange={(event) => setDraft((value) => ({ ...value, enabled: event.target.checked }))} disabled={saving} />
              启用此 Provider
            </label>
            {formError && <div className="provider-inline-error">{formError}</div>}
            <div className="provider-editor-actions">
              <button type="button" onClick={() => setEditorOpen(false)} disabled={saving}>取消</button>
              <button type="submit" className="provider-save-button" disabled={saving}>
                <Check size={14} /> {saving ? "正在保存并应用…" : "保存并应用"}
              </button>
            </div>
            <p className="provider-editor-note">保存后会自动重启本地 Python Backend，并从该 Provider 的 /models 接口发现模型。模型目录不需要手动填写。</p>
          </form>
        </div>
      )}
    </div>
  );
}
