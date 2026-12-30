from app.auth.security import hash_password, hash_token, new_token, tokens_match, verify_password


def test_password_hash_is_argon2_and_verifies():
    password = "a-long-unique-passphrase-123"
    encoded = hash_password(password)

    assert encoded.startswith("$argon2")
    assert encoded != password
    assert verify_password(password, encoded)
    assert not verify_password("incorrect-password", encoded)


def test_opaque_tokens_are_random_and_only_hashes_are_stored():
    first = new_token()
    second = new_token()

    assert first != second
    assert len(hash_token(first)) == 64
    assert tokens_match(first, hash_token(first))
    assert not tokens_match(second, hash_token(first))
