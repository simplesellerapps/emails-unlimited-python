# Emailing Unlimited for Python

Sync contacts and call the Emailing Unlimited REST API from your server. Requires Python 3.11+. This SDK uses API version `2026-12-01`.

## Install

Run in your application's virtual environment with Git installed.

```sh
python -m pip install "git+https://github.com/simplesellerapps/emails-unlimited-python.git@v0.1.0"
```

## Sync one contact

In **Email API & MCP → API Keys**, ask an owner or admin to create a **Secret Key**. Use a sandbox key (`sk_test_`) for your first run. Set `PLATFORM_API_KEY` in the server environment. Keep it out of source control, logs and client-side applications.

The default origin is `https://emailingunlimited.com`. Set `PLATFORM_API_BASE_URL` to the trusted HTTPS origin of your deployment without `/v1` to override it. Plain HTTP is limited to loopback.

Run the [example](examples/upsert.py) with `contacts:write` access.

```python
from emails_unlimited import Client

client = Client()
contact = client.contacts.upsert(
    email="robin@example.org",
    first_name="Robin",
    tags=["trial"],
)
print(contact["id"])
```

Find the address in **All Contacts** in the same workspace. The operation updates by normalized email. It does not send an email. Omit the consent field for routine syncs. New profiles start without marketing consent and existing consent stays unchanged on the matching API release. Verify this in your sandbox before syncing to an older deployment. Set `email_consent_status` to `subscribed` only with verified permission. Always check the returned consent, suppression and sendability fields. A nonempty tags array replaces existing tags.

## Sync several contacts and read results

Use these examples with the client above. Reading contacts requires `contacts:read`. The final example uses the generic operation method with `campaigns:read`. The dashboard's **API Overview** lists the operations and the [OpenAPI schema](https://emailingunlimited.com/v1/openapi.json) describes their fields.

```python
rows = client.contacts.upsert_many([
    {"email": "robin@example.org", "country": "CA", "idempotency_key": "signup-104"},
    {"email": "kai@example.org", "first_name": "Kai", "idempotency_key": "signup-105"},
])
for person in client.contacts.each(tag="trial"):
    print(person["id"])
campaigns = client.call("campaigns.list")
```

Small batches run in order, one request per contact. Processing stops on the first error. Previous writes remain saved. Use a unique key for each change and reuse it with the identical row when resuming within 24 hours. Use **Imports & Migration** for large lists.

The iterator fetches one page at a time. Available filters are `tag`, `filter`, `q`, `page` and `limit` (1–250). Concurrent updates may move entries between pages.

## Handle errors

Use `client.contacts.list(q="robin", limit=25)` to read one page. Catch `emails_unlimited.APIError` and inspect `status`, `code`, `detail`, `retry_after` and `idempotency_key`. All SDK errors extend `emails_unlimited.Error`.

The client generates a key for each write by default. It retries transient network failures, 429 and 5xx responses up to twice using the original key and payload. A `Retry-After` longer than 30 seconds returns control to your job. Check credentials and scopes for 401/403, the original request for 409 and the input for 422. Error details may contain personal information.

[MIT license](LICENSE)
