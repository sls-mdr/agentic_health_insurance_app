import subprocess
import time
from pathlib import Path

import httpx
import pytest

from tests.end_to_end.conftest import confirm
from tests.integration.conftest import care_flow_until_pending, count_callbacks_with_key

pytestmark = pytest.mark.integration

ROOT = Path(__file__).resolve().parents[2]


def _restart_api(base_url: str) -> None:
    subprocess.run(["docker", "compose", "-f", "infra/compose/docker-compose.yml",
                    "--env-file", ".env", "restart", "orchestrator-api"],
                   cwd=ROOT, check=True, capture_output=True)
    for _ in range(120):
        try:
            if httpx.get(f"{base_url}/health/ready", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(1)
    raise AssertionError("API did not become ready after restart")


async def test_checkpointer_resume_after_api_restart(api, settings):
    session, cid = care_flow_until_pending(api)
    _restart_api(settings.api_base_url)
    done = confirm(api, session, cid, "approve")
    assert any(tr.tool_name == "request_callback" and tr.status == "success"
               for tr in done.tool_results)
    assert await count_callbacks_with_key(cid) == 1
