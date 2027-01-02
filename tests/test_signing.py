from ingestion.signing import sign, verify

SECRET = "test-secret"
NOW = 1_800_000_000  # a fixed "current time", so results never depend on the clock
BODY = b'{"amount_cents":12900}'


def test_accepts_correct_signature():
    signature = sign(BODY, SECRET, NOW)
    assert verify(BODY, SECRET, NOW, signature, now=NOW) is True


def test_rejects_changed_body():
    signature = sign(BODY, SECRET, NOW)
    changed = b'{"amount_cents":12901}'
    assert verify(changed, SECRET, NOW, signature, now=NOW) is False


def test_rejects_wrong_secret():
    signature = sign(BODY, "wrong-secret", NOW)
    assert verify(BODY, SECRET, NOW, signature, now=NOW) is False


def test_rejects_signature_301_seconds_old():
    old = NOW - 301
    signature = sign(BODY, SECRET, old)
    assert verify(BODY, SECRET, old, signature, now=NOW) is False


def test_rejects_old_signature_with_new_timestamp():
    old_signature = sign(BODY, SECRET, NOW - 301)
    assert verify(BODY, SECRET, NOW, old_signature, now=NOW) is False
