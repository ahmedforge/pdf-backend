"""Run an on-demand check of a deployed guest demo without submitting an LLM prompt."""

import argparse

import httpx


def check_demo(client):
    stage = "readiness"
    try:
        response = client.get("/health/ready")
        if response.status_code == 503:
            checks = response.json()["detail"]["checks"]
            failed = [key for key in ("database", "llm") if checks.get(key) is False]
            if failed:
                raise RuntimeError("readiness failed: " + ", ".join(failed))
        response.raise_for_status()
        if response.json().get("status") != "ready":
            raise RuntimeError("unexpected readiness response")

        stage = "guest sign-in"
        session = client.post("/auth/guest").raise_for_status().json()
        doc_id = session["document_id"]
        token = session["access_token"]
        if (session.get("guest") is not True or type(doc_id) is not int
                or not isinstance(token, str) or not token):
            raise RuntimeError("invalid guest session")
        headers = {"Authorization": f"Bearer {token}"}

        stage = "guest file list"
        files = client.get("/files", headers=headers).raise_for_status().json()["files"]
        if len(files) != 1 or files[0]["id"] != doc_id:
            raise RuntimeError("expected only the configured guest sample")

        stage = "sample download"
        response = client.get(f"/download/{doc_id}", headers=headers).raise_for_status()
        if not response.content.startswith(b"%PDF-") or b"%%EOF" not in response.content[-1024:]:
            raise RuntimeError("sample is not a complete PDF")
    except httpx.HTTPStatusError as exc:
        raise RuntimeError(f"{stage} returned HTTP {exc.response.status_code}") from None
    except httpx.RequestError as exc:
        raise RuntimeError(f"{stage} failed: {type(exc).__name__}") from None
    except (KeyError, TypeError, ValueError, AttributeError) as exc:
        raise RuntimeError(f"invalid response during {stage}: {type(exc).__name__}") from None


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("api_url", help="Backend base URL, without /health/ready")
    args = parser.parse_args()
    with httpx.Client(base_url=args.api_url, timeout=60) as client:
        try:
            check_demo(client)
        except RuntimeError as exc:
            parser.exit(1, f"FAIL: {exc}\n")
    print("PASS: backend ready, guest signed in, only the sample listed, PDF downloaded")
