import http.client
import json
import os
import platform
import re
import ssl
import time
import uuid
from collections.abc import Iterable, Iterator
from email.utils import parsedate_to_datetime
from urllib.parse import urlencode, urlsplit

from .routes import API_VERSION, ROUTES


class Error(Exception):
    def __init__(self, message, key):
        self.idempotency_key = key
        super().__init__(message)


class APIError(Error):
    def __init__(self, status, problem, key, retry_after):
        self.status = status
        self.code = problem.get("code", "http_error")
        self.detail = problem.get("detail")
        self.retry_after = retry_after
        super().__init__(f"HTTP {status} ({self.code})", key)


class ConnectionError(Error):
    pass


class InvalidResponseError(Error):
    pass


def _header(value):
    if not isinstance(value, str) or not re.fullmatch(r"[!-~]+", value):
        raise ValueError("A nonempty key without spaces or control characters is required")
    return value


def _delay(header):
    if not header:
        return None
    try:
        if header.isdecimal():
            return int(header)
        return max(0, parsedate_to_datetime(header).timestamp() - time.time())
    except (ValueError, OverflowError, TypeError, OSError):
        return None


class Client:
    def __init__(self, api_key: str | None = None, *, base_url: str | None = None):
        self._key = _header(os.getenv("PLATFORM_API_KEY") if api_key is None else api_key)
        url = base_url if base_url is not None else os.getenv("PLATFORM_API_BASE_URL", "https://emailingunlimited.com")
        origin = urlsplit(url)
        local = origin.scheme == "http" and origin.hostname in ("localhost", "127.0.0.1", "::1")
        if (not origin.hostname or origin.username is not None or origin.query or origin.fragment
                or origin.path not in ("", "/") or (origin.scheme != "https" and not local)):
            raise ValueError("Expected an HTTPS origin or loopback HTTP origin")
        self._origin = origin
        self.contacts = Contacts(self)

    def call(self, operation: str, fields: dict | None = None, *, idempotency_key: str | None = None):
        method, path = ROUTES[operation]
        data = dict(fields or {})
        if "{id}" in path:
            identifier = str(data.pop("id", ""))
            if not re.fullmatch(r"[A-Za-z0-9_-]+", identifier):
                raise ValueError("Invalid or missing id")
            path = path.replace("{id}", identifier)

        headers = {"Authorization": f"Bearer {self._key}", "Api-Version": API_VERSION,
                   "Accept": "application/json, application/problem+json",
                   "User-Agent": f"platform-python/0.2.0 (Python {platform.python_version()})"}
        body = key = None
        if method == "POST":
            key = str(uuid.uuid4()) if idempotency_key is None else _header(idempotency_key)
            headers.update({"Idempotency-Key": key, "Content-Type": "application/json"})
            body = json.dumps(data, allow_nan=False).encode()
        elif data:
            path += "?" + urlencode({k: v for k, v in data.items() if v is not None})

        factory = http.client.HTTPSConnection if self._origin.scheme == "https" else http.client.HTTPConnection
        for attempt in range(3):
            connection = factory(self._origin.hostname, self._origin.port, timeout=30)
            delay = None
            try:
                connection.request(method, path, body, headers)
                response = connection.getresponse()
                raw = response.read()
            except ssl.SSLError as exc:
                raise ConnectionError("TLS connection failed", key) from exc
            except (OSError, http.client.HTTPException) as exc:
                if attempt == 2:
                    raise ConnectionError("Connection failed", key) from exc
            else:
                try:
                    payload = json.loads(raw)
                except (ValueError, UnicodeError):
                    payload = None
                if not isinstance(payload, dict):
                    payload = {}
                if 200 <= response.status < 300:
                    if payload.get("ok") is not True or payload.get("operation") != operation or "data" not in payload:
                        raise InvalidResponseError(f"Unexpected response for {operation}", key)
                    result = payload["data"]
                    if operation == "contacts.create" and "properties" in data:
                        if not isinstance(result, dict) or not isinstance(result.get("properties"), dict):
                            raise InvalidResponseError("Server did not return contact properties", key)
                    return result
                delay = _delay(response.getheader("Retry-After"))
                if attempt == 2 or (response.status != 429 and response.status < 500) or (delay or 0) > 30:
                    raise APIError(response.status, payload, key, delay)
            finally:
                connection.close()
            time.sleep(delay if delay is not None else 0.5 * 2**attempt)


class Contacts:
    def __init__(self, client):
        self._client = client

    def upsert(self, *, email: str, first_name=None, last_name=None, country=None, tags=None,
               signup_source=None, email_consent_status=None, properties: dict | None = None,
               idempotency_key=None) -> dict:
        fields = dict(email=email, first_name=first_name, last_name=last_name, country=country,
                      tags=tags, signup_source=signup_source, email_consent_status=email_consent_status, properties=properties)
        return self._client.call("contacts.create", {k: v for k, v in fields.items() if v is not None},
                                 idempotency_key=idempotency_key)

    def upsert_many(self, rows: Iterable[dict]) -> list[dict]:
        return [self.upsert(**row) for row in rows]

    def list(self, *, page=1, limit=50, tag=None, q=None, filter=None) -> list[dict]:
        if type(page) is not int or type(limit) is not int or not (1 <= page <= 1_000_000 and 1 <= limit <= 250):
            raise ValueError("Invalid page or limit")
        rows = self._client.call("contacts.list", dict(page=page, limit=limit, tag=tag, q=q, filter=filter))
        if not isinstance(rows, list):
            raise InvalidResponseError("Expected an array of contacts", None)
        return rows

    def each(self, *, page=1, limit=50, **filters) -> Iterator[dict]:
        while True:
            rows = self.list(page=page, limit=limit, **filters)
            yield from rows
            if len(rows) < limit:
                return
            page += 1
