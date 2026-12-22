from emails_unlimited import APIError, Client

client = Client("sk_test_example", base_url="http://127.0.0.1:18444")
rows = client.contacts.upsert_many([
    {"email": "retry@example.org", "idempotency_key": "job-1"},
    {"email": "second@example.org"},
])
assert [row["id"] for row in rows] == ["ct_retry", "ct_second"]
assert [row["id"] for row in client.contacts.each(tag="trial & vip", limit=1)] == ["ct_1"]
assert client.call("campaigns.get", {"id": "cmp_42"})["id"] == "cmp_42"
try:
    client.contacts.upsert(email="invalid")
    raise AssertionError("Expected a validation error")
except APIError as exc:
    assert exc.status == 422 and exc.code == "validation_failed" and exc.idempotency_key
