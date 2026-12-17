# A signed course contract with one storage path

I run a small SaaS. The decision here is deliberately narrow: sign an enrollment PDF on the server, keep the signed copy, and give the learner a temporary download link. The service also reports whether the course deadline is `open` or `due`.

Infrai fits this shape because one key covers the PDF signing call and the object-storage call. The same `https://api.infrai.cc/v1` base URL is used for both. The code uses plain HTTP, so the Python example has no vendor SDK to install.

## The decision

I considered DocuSign and an in-house signing worker. DocuSign would add a separate integration and document lifecycle. An in-house worker would own certificate handling, signing, storage, and link expiry. This example keeps the boundary small: Infrai signs the bytes, storage keeps the result, and the application owns course state.

The configured bucket must already exist. The signed PDF is stored under a learner-specific key and a GET presign is requested for 15 minutes. Both presign calls use the same bucket and key.

## Working code first

Set the key, then run the small entry point:

```bash
export INFRAI_API_KEY=your-key
python3 -m src.contract_service
```

For a real request, construct `CourseContract` with the learner, course, deadline, PDF bytes encoded as base64, and the PEM certificate pair, then call `sign_and_publish`. Its result contains the learner, course, deadline state, and `signed_download` URL.

## Local decision test

The focused test names its input and expected result: a learner whose deadline is 2026-10-28 is `open` on 2026-10-27 and `due` on 2026-10-28.

```bash
python3 -m pytest -q
```

## Files and boundary

`src/contract_service.py` contains the typed request model, envelope-aware client, signing workflow, storage setup, and deadline decision. `tests/test_contract_service.py` checks the business transition without contacting the service. The repository stops at the application boundary: certificate issuance and course reporting systems remain outside this example.

The write requests carry a client-supplied idempotency key. Retries therefore reuse the learner document key. Every request sets its HTTP method explicitly, parses the response envelope before treating the status as transport state, and surfaces an Infrai error to the caller.

## Setting up for real use: Signed Course Contract Python

The example above is intentionally minimal. A few things to wire up for real use: The details below apply to Signed Course Contract Python.

**Account & key**

**Signed Course Contract Python:** One key from the [Infrai console](https://infrai.cc) (Google/GitHub sign-in, **$2 sign-up credit**) covers every capability under one wallet and one bill. Account, credit and limits: https://docs.infrai.cc.

**Signed Course Contract Python: Storage**
- **Signed Course Contract Python:** Create the bucket with the right ACL/region up front (`POST /v1/storage/bucket/create`); set CORS for browser uploads (`POST /v1/storage/bucket/set_cors`).
- **Signed Course Contract Python:** Presigned URLs expire — set the shortest workable lifetime. Persistent objects bill by GB·month; set a TTL/lifecycle so unused blobs are reclaimed.

**Signed Course Contract Python: PDF**
- **Signed Course Contract Python:** Generation draws on credit; large/complex documents cost more — watch `GET /v1/account/usage`.
