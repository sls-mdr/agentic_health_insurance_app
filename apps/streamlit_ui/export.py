"""Conversation export (design 6.8): JSON, Markdown and CSV (tool results)."""

import csv
import io
import json
from datetime import UTC, datetime
from typing import Any

from domain.texts import t
from orchestrator_api.contracts import ChatResponse

History = list[tuple[str, ChatResponse]]


def export_json(profile_id: str, history: History) -> str:
    return json.dumps({
        "exported_at": datetime.now(UTC).isoformat(timespec="seconds"),
        "profile_id": profile_id,
        "turns": [{"user": user, "response": r.model_dump(mode="json")} for user, r in history],
    }, ensure_ascii=False, indent=2)


def export_markdown(profile_id: str, history: History) -> str:
    lines = [f"# Gesprächsverlauf ({profile_id})", "", f"_{t('disclaimer.general')}_", ""]
    for user, r in history:
        lines += [f"**Sie:** {user}", "", f"**Assistent:** {r.answer}", ""]
        if r.sources:
            lines += ["Quellen:", *[f"- [{s.number}] {s.title} – {s.url}" for s in r.sources], ""]
        if r.tool_results:
            lines += ["Tools: " + ", ".join(f"{x.tool_name} ({x.status})"
                                            for x in r.tool_results), ""]
    return "\n".join(lines)


def _flatten(value: Any, prefix: str = "") -> list[tuple[str, str]]:
    if isinstance(value, dict):
        return [kv for k, v in value.items()
                for kv in _flatten(v, f"{prefix}.{k}" if prefix else str(k))]
    if isinstance(value, list):
        return [kv for i, v in enumerate(value) for kv in _flatten(v, f"{prefix}[{i}]")]
    return [(prefix, "" if value is None else str(value))]


def export_csv(profile_id: str, history: History) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf, delimiter=";")
    writer.writerow(["turn", "tool_name", "status", "key", "value"])
    for turn, (_, r) in enumerate(history, start=1):
        for result in r.tool_results:
            for key, value in _flatten(result.facts):
                writer.writerow([turn, result.tool_name, result.status, key, value])
    return "﻿" + buf.getvalue()  # BOM so German Excel opens it as UTF-8


def export_filename(profile_id: str, ext: str, now: datetime | None = None) -> str:
    stamp = (now or datetime.now()).strftime("%Y%m%d-%H%M")
    return f"gespraech_{profile_id}_{stamp}.{ext}"
