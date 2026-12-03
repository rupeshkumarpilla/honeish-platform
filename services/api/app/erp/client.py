"""Minimal ERPNext (Frappe REST) client with token auth, pagination, typed errors and retry classification."""

import json
from typing import Any
from urllib.parse import quote

import httpx


class ErpError(Exception):
    def __init__(self, message: str, *, status: int | None = None, retryable: bool = True) -> None:
        super().__init__(message)
        self.status = status
        self.retryable = retryable


class ErpClient:
    def __init__(
        self,
        base_url: str,
        api_key: str,
        api_secret: str,
        *,
        site: str | None = None,
        timeout: float = 15.0,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        headers = {"Authorization": f"token {api_key}:{api_secret}", "Accept": "application/json"}
        if site:
            headers["X-Frappe-Site-Name"] = site
        self.http = httpx.Client(
            base_url=base_url.rstrip("/"),
            headers=headers,
            timeout=timeout,
            transport=transport,
            follow_redirects=False,
        )

    def close(self) -> None:
        self.http.close()

    def _call(self, method: str, path: str, **kw) -> Any:
        try:
            r = self.http.request(method, path, **kw)
        except httpx.TransportError as exc:
            raise ErpError(f"ERPNext unreachable: {type(exc).__name__}") from exc
        if r.status_code >= 500 or r.status_code == 429:
            raise ErpError(f"ERPNext {r.status_code}", status=r.status_code)
        if r.status_code in (401, 403):
            raise ErpError(
                f"ERPNext refused credentials ({r.status_code})", status=r.status_code, retryable=False
            )
        if r.status_code == 404:
            raise ErpError("Not found in ERPNext", status=404, retryable=False)
        if r.status_code >= 400:
            msg = r.text[:300]
            try:
                body = r.json()
                msg = body.get("exception") or body.get("_server_messages") or msg
            except ValueError:
                pass
            raise ErpError(
                f"ERPNext rejected the request ({r.status_code}): {str(msg)[:300]}",
                status=r.status_code,
                retryable=r.status_code == 409,
            )
        return r.json()

    def ping(self) -> bool:
        return self._call("GET", "/api/method/ping").get("message") == "pong"

    def whoami(self) -> str:
        return self._call("GET", "/api/method/frappe.auth.get_logged_user")["message"]

    def get_list(
        self,
        doctype: str,
        *,
        fields: list[str] | None = None,
        filters: list | None = None,
        order_by: str = "modified asc",
        limit: int = 200,
        start: int = 0,
    ) -> list[dict]:
        params = {
            "fields": json.dumps(fields or ["name", "modified"]),
            "order_by": order_by,
            "limit_page_length": limit,
            "limit_start": start,
        }
        if filters:
            params["filters"] = json.dumps(filters)
        return self._call("GET", f"/api/resource/{quote(doctype)}", params=params)["data"]

    def get_doc(self, doctype: str, name: str) -> dict:
        return self._call("GET", f"/api/resource/{quote(doctype)}/{quote(name, safe='')}")["data"]

    def insert(self, doctype: str, doc: dict) -> dict:
        return self._call("POST", f"/api/resource/{quote(doctype)}", json=doc)["data"]

    def update(self, doctype: str, name: str, doc: dict) -> dict:
        return self._call("PUT", f"/api/resource/{quote(doctype)}/{quote(name, safe='')}", json=doc)["data"]

    def delete(self, doctype: str, name: str) -> None:
        self._call("DELETE", f"/api/resource/{quote(doctype)}/{quote(name, safe='')}")

    def method(self, path: str, /, **data) -> Any:
        """Call a whitelisted ERPNext method (e.g. a mapper like make_sales_invoice)."""
        return self._call("POST", f"/api/method/{path}", json=data).get("message")

    def submit_new(self, doctype: str, doc: dict) -> dict:
        return self.insert(doctype, {**doc, "docstatus": 1})

    def cancel(self, doctype: str, name: str) -> None:
        self.method("frappe.client.cancel", doctype=doctype, name=name)

    def pdf(self, doctype: str, name: str) -> bytes | None:
        try:
            r = self.http.get(
                "/api/method/frappe.utils.print_format.download_pdf",
                params={"doctype": doctype, "name": name},
                timeout=120,
            )
        except httpx.TransportError:
            return None
        return r.content if r.status_code == 200 and r.content.startswith(b"%PDF-") else None

    def find_one(self, doctype: str, filters: list) -> dict | None:
        rows = self.get_list(
            doctype, fields=["name", "modified"], filters=filters, limit=1, order_by="creation asc"
        )
        return rows[0] if rows else None

    def user_roles(self, user: str) -> list[str]:
        doc = self.get_doc("User", user)
        return [r["role"] for r in doc.get("roles", [])]
