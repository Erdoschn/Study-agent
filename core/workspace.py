"""Restricted, conversation-scoped workspace file tools.

The only filesystem root available to the Agent is the explicitly selected workspace
stored in the current request context. Tool arguments are always relative paths.
"""
from __future__ import annotations

import os
import re
from pathlib import Path, PureWindowsPath
from typing import Any

from .context_management import current_context

MAX_WORKSPACE_LIST_ENTRIES = 200
MAX_WORKSPACE_READ_BYTES = 256 * 1024
MAX_WORKSPACE_DOCUMENT_BYTES = 12 * 1024 * 1024
MAX_WORKSPACE_WRITE_BYTES = 512 * 1024
MAX_WORKSPACE_READ_CHARS = 12_000
_BLOCKED_PARTS = {".git"}


def _within(path: Path, root: Path) -> bool:
    try:
        path.relative_to(root)
        return True
    except ValueError:
        if os.name != "nt":
            return False
        try:
            candidate = os.path.normcase(os.path.abspath(path))
            base = os.path.normcase(os.path.abspath(root))
            return os.path.commonpath((candidate, base)) == base
        except (OSError, ValueError):
            return False


def _root() -> Path:
    context = current_context()
    raw = getattr(context, "workspace_root", None) if context else None
    if not raw:
        raise PermissionError("当前对话没有设置工作区。请先在对话顶部选择一个工作区文件夹。")
    try:
        root = Path(raw).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise PermissionError("当前对话工作区不存在或不可访问，请重新选择工作区。") from exc
    if not root.is_dir():
        raise PermissionError("当前对话工作区不是文件夹。")
    return root


def _parts(value: Any, *, allow_dot: bool = False) -> tuple[str, ...]:
    raw = str(value or "").strip()
    if allow_dot and raw in {"", "."}:
        return ()
    if not raw or len(raw) > 400 or "\x00" in raw:
        raise ValueError("工作区路径不能为空，且长度不能超过 400 个字符。")
    normalized = raw.replace("\\", "/")
    windows = PureWindowsPath(raw)
    if normalized.startswith("/") or windows.is_absolute() or windows.drive:
        raise ValueError("工作区工具只接受相对路径，不能访问绝对路径。")
    pieces = tuple(part for part in normalized.split("/") if part)
    if not pieces or any(part in {".", ".."} for part in pieces):
        raise ValueError("工作区路径不能包含 . 或 .. 路径段。")
    if any(":" in part or any(ord(ch) < 32 for ch in part) for part in pieces):
        raise ValueError("工作区路径包含不允许的字符。")
    if any(part.casefold() in _BLOCKED_PARTS for part in pieces):
        raise PermissionError("工作区工具不允许访问 .git 元数据目录。")
    return pieces


def _resolve(value: Any, *, must_exist: bool, allow_dot: bool = False) -> tuple[Path, Path]:
    root = _root()
    parts = _parts(value, allow_dot=allow_dot)
    candidate = root.joinpath(*parts)
    try:
        resolved = candidate.resolve(strict=must_exist)
    except (OSError, RuntimeError) as exc:
        raise FileNotFoundError(f"工作区路径不存在或无法解析：{value}") from exc
    if not _within(resolved, root):
        raise PermissionError("拒绝访问工作区以外的路径。")
    return root, resolved


def list_workspace(arguments: dict[str, Any], _state=None) -> dict[str, Any]:
    relative = arguments.get("path", ".")
    root, directory = _resolve(relative, must_exist=True, allow_dot=True)
    if not directory.is_dir():
        raise ValueError("workspace_list 的 path 必须是文件夹。")
    entries = []
    for item in sorted(directory.iterdir(), key=lambda entry: entry.name.casefold()):
        if item.name.casefold() in _BLOCKED_PARTS:
            continue
        try:
            if item.is_symlink():
                entries.append({"name": item.name, "path": item.relative_to(root).as_posix(), "type": "link"})
                continue
            resolved = item.resolve(strict=True)
            if not _within(resolved, root):
                continue
            is_dir = resolved.is_dir()
            stat = resolved.stat()
            entries.append({
                "name": item.name,
                "path": item.relative_to(root).as_posix(),
                "type": "directory" if is_dir else ("file" if resolved.is_file() else "other"),
                "size": None if is_dir else stat.st_size,
            })
        except (OSError, RuntimeError, ValueError):
            continue
        if len(entries) >= MAX_WORKSPACE_LIST_ENTRIES:
            break
    return {
        "workspace": "current_conversation",
        "path": "." if directory == root else directory.relative_to(root).as_posix(),
        "entries": entries,
        "truncated": len(entries) >= MAX_WORKSPACE_LIST_ENTRIES,
    }


def read_workspace_file(arguments: dict[str, Any], _state=None) -> dict[str, Any]:
    relative = arguments.get("path")
    root, target = _resolve(relative, must_exist=True)
    if target.is_symlink() or not target.is_file():
        raise ValueError("workspace_read 只能读取工作区内的普通文件。")
    raw = target.read_bytes()
    if len(raw) > MAX_WORKSPACE_DOCUMENT_BYTES:
        raise ValueError(f"文件超过读取上限 {MAX_WORKSPACE_DOCUMENT_BYTES} bytes。")
    suffix = target.suffix.casefold()
    if suffix in {".pdf", ".docx", ".xlsx", ".pptx"}:
        from .file_ingestion import _extract_one
        text = _extract_one(target.name, raw)
        if not text.strip():
            raise ValueError("文档中没有提取到可用文字。")
    else:
        if len(raw) > MAX_WORKSPACE_READ_BYTES:
            raise ValueError(f"文本文件超过读取上限 {MAX_WORKSPACE_READ_BYTES} bytes。")
        if b"\x00" in raw[:8192]:
            raise ValueError("该文件看起来是二进制文件，workspace_read 只读取文本。")
        text = None
        for encoding in ("utf-8-sig", "utf-8", "gb18030", "cp1252"):
            try:
                text = raw.decode(encoding)
                break
            except UnicodeDecodeError:
                continue
        if text is None:
            raise ValueError("文件不是受支持的文本编码。")
    try:
        offset = int(arguments.get("offset", 0))
        requested_chars = int(arguments.get("max_chars", MAX_WORKSPACE_READ_CHARS))
    except (TypeError, ValueError) as exc:
        raise ValueError("workspace_read 的 offset/max_chars 必须是整数。") from exc
    if offset < 0 or offset > len(text):
        raise ValueError("workspace_read 的 offset 超出文件文本范围。")
    if not 1 <= requested_chars <= MAX_WORKSPACE_READ_CHARS:
        raise ValueError(f"workspace_read 的 max_chars 必须在 1 到 {MAX_WORKSPACE_READ_CHARS} 之间。")
    end = min(len(text), offset + requested_chars)
    return {
        "operation": "workspace_read",
        "path": target.relative_to(root).as_posix(),
        "content": text[offset:end],
        "offset": offset,
        "next_offset": end if end < len(text) else None,
        "total_chars": len(text),
        "truncated": end < len(text),
        "bytes": len(raw),
    }


def make_workspace_directory(arguments: dict[str, Any], _state=None) -> dict[str, Any]:
    root, target = _resolve(arguments.get("path"), must_exist=False)
    target.mkdir(parents=True, exist_ok=True)
    resolved = target.resolve(strict=True)
    if not _within(resolved, root) or not resolved.is_dir():
        raise PermissionError("拒绝在工作区以外创建文件夹。")
    return {"status": "created", "path": resolved.relative_to(root).as_posix()}


def write_workspace_file(arguments: dict[str, Any], _state=None) -> dict[str, Any]:
    root, target = _resolve(arguments.get("path"), must_exist=False)
    content = arguments.get("content")
    if not isinstance(content, str):
        raise ValueError("workspace_write 的 content 必须是文本字符串。")
    encoded = content.encode("utf-8")
    if len(encoded) > MAX_WORKSPACE_WRITE_BYTES:
        raise ValueError(f"单次写入超过 {MAX_WORKSPACE_WRITE_BYTES} bytes。")
    parent = target.parent.resolve(strict=True)
    if not _within(parent, root) or not parent.is_dir():
        raise PermissionError("目标文件夹不在当前工作区内。")
    if target.is_symlink():
        raise PermissionError("为避免符号链接越界写入，不允许覆盖符号链接。")
    if target.exists() and not target.is_file():
        raise ValueError("workspace_write 只能创建或覆盖普通文件。")
    existed = target.exists()
    temporary = target.with_name("." + target.name + ".study-agent-tmp")
    if temporary.exists() or temporary.is_symlink():
        temporary = target.with_name("." + target.name + ".study-agent-" + os.urandom(6).hex() + ".tmp")
    try:
        with temporary.open("xb") as stream:
            stream.write(encoded)
        os.replace(temporary, target)
    finally:
        try:
            temporary.unlink(missing_ok=True)
        except OSError:
            pass
    final_path = target.resolve(strict=True)
    if not _within(final_path, root):
        raise PermissionError("写入目标解析到了工作区之外。")
    return {
        "status": "updated" if existed else "created",
        "path": final_path.relative_to(root).as_posix(),
        "bytes": len(encoded),
    }


def prepare_workspace(workspace_root: str | Path) -> Path:
    """Create the standard materials/ and outputs/ folders within the selected root."""
    try:
        root = Path(workspace_root).expanduser().resolve(strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError("对话工作区不存在或无法访问。") from exc
    if not root.is_dir():
        raise ValueError("对话工作区不是文件夹。")
    for name in ("materials", "outputs"):
        candidate = root / name
        if candidate.is_symlink():
            raise PermissionError(f"工作区的 {name} 不能是符号链接。")
        candidate.mkdir(parents=True, exist_ok=True)
        resolved = candidate.resolve(strict=True)
        if not _within(resolved, root) or not resolved.is_dir():
            raise PermissionError(f"工作区的 {name} 目录解析到了工作区之外。")
    return root


def persist_attachments(workspace_root: str | Path, attachments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Persist uploaded source files under materials/ without allowing path traversal."""
    root = prepare_workspace(workspace_root)
    materials = root / "materials"
    materials.mkdir(parents=True, exist_ok=True)
    materials = materials.resolve(strict=True)
    if not _within(materials, root):
        raise PermissionError("materials 文件夹解析到了工作区之外。")

    stored: list[dict[str, Any]] = []
    for item in attachments:
        original = str(item.get("name", "attachment")).replace("\\", "/").split("/")[-1]
        original = re.sub(r'[<>:"/\\\\|?*\\x00-\\x1f]', "_", original).strip(" .")
        if not original:
            original = "attachment"
        original = original[:180]
        data = item.get("buffer", b"")
        if not isinstance(data, bytes):
            raise ValueError("上传文件内容格式无效。")
        stem, suffix = Path(original).stem, Path(original).suffix
        target = materials / original
        index = 2
        while target.exists() or target.is_symlink():
            candidate = f"{stem} ({index}){suffix}"
            target = materials / candidate
            index += 1
            if index > 10000:
                raise RuntimeError("无法为上传文件分配唯一文件名。")
        try:
            with target.open("xb") as stream:
                stream.write(data)
        except Exception:
            target.unlink(missing_ok=True)
            raise
        stored.append({
            "name": original,
            "relative_path": target.relative_to(root).as_posix(),
            "bytes": len(data),
        })
    return stored
