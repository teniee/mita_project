"""A client that sends JSON without a Content-Type header is still understood.

FastAPI reads such a body only when asked to since 0.132. MITA's API always
read it, so upgrading the framework must not change the answer.
"""

import httpx
import pytest

from app.main import app


async def _missing_fields(headers: dict) -> list:
    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(
        transport=transport, base_url="http://testserver"
    ) as client:
        response = await client.post(
            "/api/waitlist/join", content=b'{"ref_code": "ABC123"}', headers=headers
        )
    assert response.status_code == 422, response.text
    errors = response.json()["error"]["details"]["validation_errors"]
    return [error["field"] for error in errors]


@pytest.mark.asyncio
async def test_json_without_a_content_type_is_read():
    # Only the address is missing: the rest of the body was read as JSON.
    assert await _missing_fields({}) == ["body.email"]
    assert await _missing_fields({"content-type": "application/json"}) == ["body.email"]


@pytest.mark.asyncio
async def test_another_content_type_is_still_not_json():
    assert await _missing_fields({"content-type": "text/plain"}) == ["body"]
