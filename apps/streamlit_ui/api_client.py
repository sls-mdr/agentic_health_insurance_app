import json
from collections.abc import Iterator

import httpx
from pydantic import TypeAdapter

from domain import DocumentSummary, ProfileSummary
from domain.texts import t
from orchestrator_api.contracts import (
    ChatRequest,
    ConfirmRequest,
    ErrorLine,
    FinalLine,
    SessionInfo,
    StepLine,
)

StreamLine = StepLine | FinalLine | ErrorLine
_LINE = TypeAdapter(StreamLine)


class ApiClient:
    """Thin HTTP client for the orchestrator API."""

    def __init__(self, base_url: str, transport: httpx.BaseTransport | None = None) -> None:
        self._client = httpx.Client(base_url=base_url, transport=transport,
                                    timeout=httpx.Timeout(10.0, read=180.0))

    def list_profiles(self) -> list[ProfileSummary]:
        r = self._client.get("/profiles")
        r.raise_for_status()
        return [ProfileSummary.model_validate(p) for p in r.json()]

    def create_session(self, person_id: str) -> SessionInfo:
        r = self._client.post("/sessions", json={"insured_person_id": person_id})
        r.raise_for_status()
        return SessionInfo.model_validate(r.json())

    def list_documents(self, session_id: str) -> list[DocumentSummary]:
        r = self._client.get(f"/sessions/{session_id}/documents")
        r.raise_for_status()
        return [DocumentSummary.model_validate(d) for d in r.json()]

    def upload_document(self, session_id: str, person_id: str, filename: str, data: bytes,
                        content_type: str) -> DocumentSummary | str:
        """Returns the stored document or an error code (e.g. "unreadable")."""
        r = self._client.post("/documents",
                              data={"session_id": session_id, "insured_person_id": person_id},
                              files={"file": (filename, data, content_type)})
        if r.status_code == 200:
            return DocumentSummary.model_validate(r.json())
        try:
            body = r.json()
        except ValueError:
            body = {}
        detail = body.get("detail") if isinstance(body.get("detail"), dict) else body
        return str(detail.get("code") or f"http_{r.status_code}")

    def stream_chat(self, req: ChatRequest) -> Iterator[StreamLine]:
        yield from self._stream("/chat", req.model_dump())

    def stream_confirm(self, req: ConfirmRequest) -> Iterator[StreamLine]:
        yield from self._stream("/chat/confirm", req.model_dump())

    def _stream(self, path: str, body: dict) -> Iterator[StreamLine]:
        with self._client.stream("POST", path, json=body) as r:
            if r.status_code >= 400:
                yield _error_line(r)
                return
            for line in r.iter_lines():
                if line.strip():
                    yield _LINE.validate_python(json.loads(line))


def _error_line(r: httpx.Response) -> ErrorLine:
    """Map guard responses (403/404/409/429) to a customer-facing error line."""
    r.read()
    try:
        detail = r.json().get("detail")
    except ValueError:
        detail = None
    detail = detail if isinstance(detail, dict) else {}
    code = detail.get("code") or f"http_{r.status_code}"
    if code == "not_pending":
        return ErrorLine(code=code, message=t("confirm.stale"))
    return ErrorLine(code=code, message=detail.get("message") or t("errors.internal"))
