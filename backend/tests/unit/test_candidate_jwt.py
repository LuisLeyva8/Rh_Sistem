from uuid import uuid4

import jwt as pyjwt
import pytest

from app.core.config import get_settings
from app.core.exceptions import UnauthorizedError
from app.modules.candidate_portal.models import TokenPurpose
from app.modules.candidate_portal.security import (
    decode_candidate_jwt,
    issue_candidate_jwt,
)
from app.modules.candidate_portal.tokens import hash_token


def test_jwt_roundtrip() -> None:
    candidate_id, tenant_id, token_id, resource_id = uuid4(), uuid4(), uuid4(), uuid4()

    encoded, ttl = issue_candidate_jwt(
        candidate_id=candidate_id,
        tenant_id=tenant_id,
        token_id=token_id,
        resource_id=resource_id,
        purpose=TokenPurpose.PSYCHOMETRIC_TEST,
    )
    auth = decode_candidate_jwt(encoded)

    assert ttl == get_settings().candidate_jwt_ttl_minutes * 60
    assert auth.candidate_id == candidate_id
    assert auth.tenant_id == tenant_id
    assert auth.token_id == token_id
    assert auth.resource_id == resource_id
    assert auth.purpose == TokenPurpose.PSYCHOMETRIC_TEST


def test_jwt_rejects_wrong_signature() -> None:
    encoded, _ = issue_candidate_jwt(
        candidate_id=uuid4(),
        tenant_id=uuid4(),
        token_id=uuid4(),
        resource_id=None,
        purpose=TokenPurpose.PSYCHOMETRIC_TEST,
    )
    header, payload, _signature = encoded.split(".")
    tampered = f"{header}.{payload}.aW52YWxpZA"

    with pytest.raises(UnauthorizedError):
        decode_candidate_jwt(tampered)


def test_jwt_rejects_wrong_audience() -> None:
    settings = get_settings()
    foreign = pyjwt.encode(
        {"sub": str(uuid4()), "aud": "otra-app", "iss": "rh-connect-backend"},
        settings.candidate_jwt_secret,
        algorithm="HS256",
    )

    with pytest.raises(UnauthorizedError):
        decode_candidate_jwt(foreign)


def test_hash_token_is_stable_and_hides_raw() -> None:
    raw = "token-super-secreto"

    assert hash_token(raw) == hash_token(raw)
    assert raw not in hash_token(raw)
    assert len(hash_token(raw)) == 64  # sha256 hex
