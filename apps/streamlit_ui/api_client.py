import json
from collections.abc import Iterator

import httpx
from pydantic import TypeAdapter

from domain import ProfileSummary
from orchestrator_api.contracts import ChatRequest, ErrorLine, FinalLine, SessionInfo, StepLine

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

    def stream_chat(self, req: ChatRequest) -> Iterator[StreamLine]:
        with self._client.stream("POST", "/chat", json=req.model_dump()) as r:
            r.raise_for_status()
            for line in r.iter_lines():
                if line.strip():
                    yield _LINE.validate_python(json.loads(line))
