import asyncio

import httpx
import openai
import pytest

from model_gateway import GatewayError
from model_gateway.gateway import map_provider_error

pytestmark = pytest.mark.unit

REQ = httpx.Request("POST", "http://x")


def _status(code: int) -> openai.APIStatusError:
    return openai.APIStatusError("err", response=httpx.Response(code, request=REQ), body=None)


def test_budget_exhausted_maps_to_gateway_error():
    assert map_provider_error(_status(402)).code == "budget_exhausted"


def test_timeout_maps():
    assert map_provider_error(asyncio.TimeoutError()).code == "timeout"
    assert map_provider_error(openai.APITimeoutError(request=REQ)).code == "timeout"


@pytest.mark.parametrize("code,expected", [(429, "rate_limited"), (500, "unavailable"),
                                           (404, "unavailable")])
def test_status_codes(code, expected):
    assert map_provider_error(_status(code)).code == expected


def test_connection_error_unavailable():
    assert map_provider_error(openai.APIConnectionError(request=REQ)).code == "unavailable"


def test_gateway_error_passes_through():
    err = GatewayError("invalid_output")
    assert map_provider_error(err) is err
