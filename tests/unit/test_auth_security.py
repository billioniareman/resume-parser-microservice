from app.core.security import create_access_token, hash_api_key


def test_hash_api_key_is_deterministic() -> None:
    value = "test-key"
    assert hash_api_key(value) == hash_api_key(value)


def test_create_access_token() -> None:
    token = create_access_token("user-1", "11111111-1111-1111-1111-111111111111", "read")
    assert isinstance(token, str)
    assert token.count(".") == 2
