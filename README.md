# Emailing Unlimited for Python

Sync contacts and call the Emailing Unlimited REST API from your server. Requires Python 3.11+. This SDK uses API version `2026-12-01`.

## Install

Run in your application's virtual environment with Git installed.

```sh
python -m pip install "git+https://github.com/simplesellerapps/emails-unlimited-python.git@v0.2.0"
```

## Sync one contact

In **Developers → API Keys**, ask an owner or admin to create a **Secret Key**. Use a sandbox key (`sk_test_`) for your first run. Set `PLATFORM_API_KEY` in the server environment. Keep it out of source control, logs and client-side applications.

The default origin is `https://emailingunlimited.com`. Set `PLATFORM_API_BASE_URL` to the trusted HTTPS origin of your deployment without `/v1` to override it. Plain HTTP is limited to loopback.

Run the [example](examples/upsert.py) with `contacts:write` access.

```python
from emails_unlimited import Client

client = Client()
contact = client.contacts.upsert(
    email="robin@example.org",
    first_name="Robin",
    tags=["trial"],
    properties={
        "plan": "premium", "loyalty_points": 150,
        "is_vip": True, "renewal_date": "2027-12-01",
    },
)
print(contact["id"])
```

Find the address in **All Contacts** in the same workspace. The operation updates by normalized email. It does not send an email. Omit the consent field for routine syncs. New profiles start without marketing consent and existing consent stays unchanged on the matching API release. Verify this in your sandbox before syncing to an older deployment. Set `email_consent_status` to `subscribed` only with verified permission. Always check the returned consent, suppression and sendability fields. A nonempty tags array replaces existing tags.

## Custom fields

Pass a `properties` object on any single contact or batch row. Use the field key directly. The first example creates four fields in a new workspace. You can see their names and types in **Audience → Tags, Topics & Fields**.

Start with the client above and run this update. It changes the points balance, clears the renewal date and prints the unchanged plan. A JSON `null` clears just that contact's value. Omitted fields stay unchanged. An array or object replaces the whole value at that key.

```python
updated = client.contacts.upsert(
    email="robin@example.org",
    properties={"loyalty_points": 175, "renewal_date": None},
)
print(updated["properties"]["plan"])
```

| First value | Inferred field type |
| --- | --- |
| `"premium"` | Text |
| `150` | Number |
| `true` | Boolean |
| `"2027-12-01"` | Date |
| `"2027-12-01T10:00:00Z"` | Datetime in UTC |
| `["art", "music"]` | Text list |
| `{"level": 3}` | JSON object |

Use lowercase keys starting with a letter, with only letters, numbers and underscores (up to 64 characters). System fields and internal keys are reserved. Send numbers and booleans as JSON values. Quoted numbers create text fields. A new key with only a null value creates no field. Read values from `properties` on upsert and list responses.

Existing fields keep their type. A value the API cannot convert returns HTTP 422 with `field_type_mismatch`. Owners and admins can turn off automatic creation under **Audience → Tags, Topics & Fields**. In that mode, undeclared keys return `unknown_field`. A workspace supports 500 fields and each contact supports 64 KiB of custom values. A rejected row saves no changes.

Use a server that supports contact properties. If the response omits them after a write, the SDK reports an error. Check the contact before retrying because an older server may have saved the standard fields.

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

Small batches run in order, one request per contact. Processing stops on the first error. Previous writes remain saved. Use a unique key for each change and reuse it with the identical row when resuming within 24 hours. Use **Audience → Imports** for large lists.

The iterator fetches one page at a time. Available filters are `tag`, `filter`, `q`, `page` and `limit` (1–250). Concurrent updates may move entries between pages.

## Handle errors

Use `client.contacts.list(q="robin", limit=25)` to read one page. Catch `emails_unlimited.APIError` and inspect `status`, `code`, `detail`, `retry_after` and `idempotency_key`. All SDK errors extend `emails_unlimited.Error`.

The client generates a key for each write by default. It retries transient network failures, 429 and 5xx responses up to twice using the original key and payload. A `Retry-After` longer than 30 seconds returns control to your job. Check credentials and scopes for 401/403, the original request for 409 and the input for 422. Error details may contain personal information.

[MIT license](LICENSE)
