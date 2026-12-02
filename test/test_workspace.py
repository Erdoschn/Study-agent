from __future__ import annotations

import pytest

from core.context_management import context_scope, current_context
from core.tool_loop import ToolExecutor
from core.workspace import (
    list_workspace,
    make_workspace_directory,
    persist_attachments,
    prepare_workspace,
    read_workspace_file,
    write_workspace_file,
)


def test_workspace_tools_require_explicit_conversation_workspace():
    with pytest.raises(PermissionError, match="没有设置工作区"):
        list_workspace({"path": "."})


def test_workspace_tools_are_exposed_only_inside_workspace_context(tmp_path):
    executor = ToolExecutor()
    ordinary = {item["name"] for item in executor.tool_specs()}
    assert not any(name.startswith("workspace_") for name in ordinary)

    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        exposed = {item["name"] for item in executor.tool_specs()}
    assert {
        "workspace_list", "workspace_read", "workspace_write", "workspace_mkdir"
    }.issubset(exposed)


def test_workspace_path_rejects_parent_traversal_and_absolute_paths(tmp_path):
    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        with pytest.raises(ValueError, match="路径段"):
            read_workspace_file({"path": "../outside.txt"})
        with pytest.raises(ValueError, match="相对路径"):
            read_workspace_file({"path": "C:\\Windows\\win.ini"})
        with pytest.raises(ValueError, match=".."):
            write_workspace_file({"path": "outputs/../../outside.txt", "content": "bad"})


def test_workspace_create_list_write_and_read(tmp_path):
    prepare_workspace(tmp_path)
    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        created = make_workspace_directory({"path": "outputs/notes"})
        assert created == {"status": "created", "path": "outputs/notes"}

        saved = write_workspace_file({
            "path": "outputs/notes/lecture.md",
            "content": "# Lecture notes\n\nA + B = C\n",
        })
        assert saved["status"] == "created"
        assert saved["path"] == "outputs/notes/lecture.md"

        loaded = read_workspace_file({"path": "outputs/notes/lecture.md"})
        assert loaded["content"] == "# Lecture notes\n\nA + B = C\n"
        assert loaded["path"] == "outputs/notes/lecture.md"

        root_listing = list_workspace({"path": "."})
        names = {item["name"] for item in root_listing["entries"]}
        assert {"materials", "outputs"}.issubset(names)


def test_workspace_write_rejects_missing_parent_and_binary_read(tmp_path):
    (tmp_path / "binary.dat").write_bytes(bytes([0, 1]))
    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        with pytest.raises(FileNotFoundError):
            write_workspace_file({"path": "missing/file.md", "content": "x"})
        with pytest.raises(ValueError, match="二进制"):
            read_workspace_file({"path": "binary.dat"})


def test_workspace_write_rejects_oversized_content(tmp_path):
    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        make_workspace_directory({"path": "outputs"})
        with pytest.raises(ValueError, match="单次写入超过"):
            write_workspace_file({"path": "outputs/huge.md", "content": "x" * (512 * 1024 + 1)})


def test_workspace_rejects_symlink_escape(tmp_path):
    root = tmp_path / "workspace"
    outside = tmp_path / "outside"
    root.mkdir()
    outside.mkdir()
    (outside / "secret.txt").write_text("secret", encoding="utf-8")
    link = root / "external"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except (OSError, NotImplementedError):
        pytest.skip("symlink creation is unavailable in this environment")

    with context_scope("alice", "conversation-1", workspace_root=str(root)):
        with pytest.raises(PermissionError):
            read_workspace_file({"path": "external/secret.txt"})
        with pytest.raises(PermissionError):
            make_workspace_directory({"path": "external/new-folder"})


def test_uploaded_files_are_stored_under_materials_with_safe_unique_names(tmp_path):
    stored = persist_attachments(
        tmp_path,
        [
            {"name": "..\\outside.txt", "buffer": b"first"},
            {"name": "outside.txt", "buffer": b"second"},
        ],
    )
    assert len(stored) == 2
    assert all(item["relative_path"].startswith("materials/") for item in stored)
    assert (tmp_path / stored[0]["relative_path"]).read_bytes() == b"first"
    assert (tmp_path / stored[1]["relative_path"]).read_bytes() == b"second"
    assert stored[0]["relative_path"] != stored[1]["relative_path"]


def test_workspace_context_is_isolated_by_conversation_and_propagated_to_roles(tmp_path):
    other = tmp_path / "other"
    other.mkdir()

    with context_scope("alice", "conversation-1", workspace_root=str(tmp_path)):
        first = current_context()
        assert first is not None and first.workspace_root == str(tmp_path)

        from core.context_management import role_context

        @role_context("teacher")
        def read_context():
            return current_context()

        teacher_context = read_context()
        assert teacher_context is not None
        assert teacher_context.workspace_root == str(tmp_path)
        assert teacher_context.task_id == "conversation-1"

    with context_scope("alice", "conversation-2", workspace_root=str(other)):
        second = current_context()
        assert second is not None
        assert second.workspace_root == str(other)
        assert second.workspace_root != first.workspace_root



def test_workspace_write_content_is_redacted_from_agent_history():
    secret_document = "do not leak this lesson content"
    safe = ToolExecutor.audit_arguments(
        "workspace_write",
        {"path": "outputs/lesson.md", "content": secret_document},
    )
    assert safe["path"] == "outputs/lesson.md"
    assert secret_document not in safe["content"]
    assert safe["content_characters"] == len(secret_document)
    assert len(safe["content_sha256"]) == 64
    assert "content" not in safe



def test_workspace_write_fingerprint_matches_redacted_history():
    from core.tool_loop import AgentToolLoop

    original = {
        "path": "outputs/notes.md",
        "content": "same content",
    }
    audited = ToolExecutor.audit_arguments("workspace_write", original)
    assert AgentToolLoop._fingerprint("TOOL", "workspace_write", original) == (
        AgentToolLoop._fingerprint("TOOL", "workspace_write", audited)
    )



def test_workspace_read_returns_bounded_chunks_with_next_offset(tmp_path):
    from core.workspace import MAX_WORKSPACE_READ_CHARS

    (tmp_path / "materials").mkdir()
    document = "0123456789" * 3000
    (tmp_path / "materials" / "long.txt").write_text(document, encoding="utf-8")

    with context_scope("alice", "conversation-chunks", workspace_root=str(tmp_path)):
        first = read_workspace_file({"path": "materials/long.txt"})
        assert first["operation"] == "workspace_read"
        assert first["content"] == document[:MAX_WORKSPACE_READ_CHARS]
        assert first["truncated"] is True
        assert first["next_offset"] == MAX_WORKSPACE_READ_CHARS

        second = read_workspace_file({
            "path": "materials/long.txt",
            "offset": first["next_offset"],
        })
        assert second["content"] == document[MAX_WORKSPACE_READ_CHARS:MAX_WORKSPACE_READ_CHARS * 2]
        assert second["offset"] == MAX_WORKSPACE_READ_CHARS

        from core.reasoner import AgentReasoner
        serialized = AgentReasoner._serialize_observation(first)
        assert len(serialized["content"]) == MAX_WORKSPACE_READ_CHARS
