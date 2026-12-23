from emails_unlimited import APIError, Client, InvalidResponseError

client = Client("sk_test_example", base_url="http://127.0.0.1:18444")
rows = client.contacts.upsert_many([
    {"email": "retry@example.org", "idempotency_key": "job-1",
     "properties": {"plan": None, "is_vip": False, "interests": ["art", "music"], "profile": {"count": 0}}},
    {"email": "second@example.org"},
])
assert [row["id"] for row in rows] == ["ct_retry", "ct_second"]
assert rows[0]["properties"]["is_vip"] is False
assert [row["id"] for row in client.contacts.each(tag="trial & vip", limit=1)] == ["ct_1"]
assert client.call("campaigns.get", {"id": "cmp_42"})["id"] == "cmp_42"
try:
    client.contacts.upsert(email="invalid")
    raise AssertionError("Expected a validation error")
except APIError as exc:
    assert exc.status == 422 and exc.code == "validation_failed" and exc.idempotency_key

try:
    client.contacts.upsert(email="legacy@example.org", properties={"plan": "trial"})
    raise AssertionError("Expected an unsupported properties error")
except InvalidResponseError as exc:
    assert exc.idempotency_key
