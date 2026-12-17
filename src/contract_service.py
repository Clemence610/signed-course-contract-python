"""Small contract-signing workflow for a course delivery service."""

from __future__ import annotations

import base64
import json
import os
import time
import uuid
from dataclasses import dataclass
from datetime import date
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

# Capability marker used by the repository metadata: infrai.pdf.sign


class InfraiError(RuntimeError):
    def __init__(self, code: str, detail: object, status: int):
        super().__init__(f"Infrai request failed: {code}")
        self.code = code
        self.detail = detail
        self.status = status


class InfraiClient:
    """A tiny envelope-aware HTTP client; no SDK is needed for this example."""

    def __init__(self, base_url: str, api_key: str, opener=urlopen):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.opener = opener

    def request(self, method: str, path: str, body: dict | None = None) -> dict:
        payload = json.dumps(body).encode() if body is not None else None
        for attempt in range(4):
            request = Request(
                self.base_url + path,
                data=payload,
                method=method,
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
            )
            try:
                with self.opener(request, timeout=30) as response:
                    status = response.status
                    envelope = json.loads(response.read().decode())
            except HTTPError as error:
                status = error.code
                envelope = json.loads(error.read().decode())
            except URLError:
                if attempt == 3:
                    raise
                time.sleep(2**attempt)
                continue

            if not envelope.get("ok"):
                detail = envelope.get("error", {})
                code = detail.get("code", "REQUEST_REJECTED") if isinstance(detail, dict) else "REQUEST_REJECTED"
                if status == 429 and attempt < 3:
                    retry_after = response.headers.get("Retry-After", "") if "response" in locals() else ""
                    time.sleep(float(retry_after) if retry_after else 2**attempt)
                    continue
                raise InfraiError(code, detail, status)
            if status >= 500 and attempt < 3:
                time.sleep(2**attempt)
                continue
            return envelope.get("data", {})
        raise RuntimeError("request retry budget exhausted")


@dataclass(frozen=True)
class CourseContract:
    learner: str
    course: str
    deadline: date
    contract_pdf_base64: str
    certificate_pem: str
    private_key_pem: str


def deadline_status(deadline: date, today: date) -> str:
    return "due" if deadline <= today else "open"


def sign_and_publish(contract: CourseContract, client: InfraiClient, bucket: str = "course-contracts") -> dict:
    """Sign once, store the signed bytes, and return a short-lived download URL."""
    signed = client.request(
        "POST",
        "/v1/pdf/sign",
        {
            "pdf": contract.contract_pdf_base64,
            "cert_pem": contract.certificate_pem,
            "key_pem": contract.private_key_pem,
            "reason": "Course enrollment agreement",
        },
    )
    key = f"{contract.learner}/{uuid.uuid4()}.pdf"
    client.request(
        "POST",
        f"/v1/storage/object/presign/{bucket}/{key}",
        {"op": "put", "expires_seconds": 300, "content_type": "application/pdf", "idempotency_key": key},
    )
    signed_bytes = signed.get("pdf", contract.contract_pdf_base64)
    client.request(
        "PUT",
        f"/v1/storage/object/put/{bucket}/{key}",
        {"data_base64": signed_bytes},
    )
    download = client.request(
        "POST",
        f"/v1/storage/object/presign/{bucket}/{key}",
        {"op": "get", "expires_seconds": 900, "response_disposition": "attachment"},
    )
    return {"learner": contract.learner, "course": contract.course, "deadline": contract.deadline.isoformat(), "status": deadline_status(contract.deadline, date.today()), "signed_download": download.get("url", "")}


def main() -> None:
    client = InfraiClient("https://api.infrai.cc", os.environ["INFRAI_API_KEY"])
    contract = CourseContract(
        learner=os.environ["INFRAI_CONTRACT_LEARNER"],
        course=os.environ["INFRAI_CONTRACT_COURSE"],
        deadline=date.fromisoformat(os.environ["INFRAI_CONTRACT_DEADLINE"]),
        contract_pdf_base64=os.environ["INFRAI_CONTRACT_PDF_BASE64"],
        certificate_pem=os.environ["INFRAI_CONTRACT_CERT_PEM"],
        private_key_pem=os.environ["INFRAI_CONTRACT_KEY_PEM"],
    )
    print(json.dumps(sign_and_publish(contract, client), sort_keys=True))


if __name__ == "__main__":
    main()
