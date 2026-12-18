import httpx
import pytest

from scripts.check_guest_demo import check_demo


def run_probe(overrides):
    def respond(request):
        path = request.url.path
        if path in ("/files", "/download/7"):
            assert request.headers["Authorization"] == "Bearer test-only"
        else:
            assert "Authorization" not in request.headers
        if path == "/auth/guest":
            assert request.method == "POST"
        defaults = {
            "/health/ready": httpx.Response(200, json={"status": "ready"}),
            "/auth/guest": httpx.Response(200, json={
                "document_id": 7, "guest": True, "access_token": "test-only",
            }),
            "/files": httpx.Response(200, json={"files": [{"id": 7}]}),
            "/download/7": httpx.Response(200, content=b"%PDF-1.4\n%%EOF"),
        }
        return {**defaults, **overrides}[path]

    with httpx.Client(base_url="https://demo.test", transport=httpx.MockTransport(respond)) as client:
        check_demo(client)


def test_sample_access():
    run_probe({})


@pytest.mark.parametrize("path, response, error", [
    ("/health/ready", httpx.Response(503, json={
        "detail": {"checks": {"database": False, "llm": True}},
    }), "readiness failed: database"),
    ("/auth/guest", httpx.Response(500, text="private details"), "guest sign-in returned HTTP 500"),
    ("/auth/guest", httpx.Response(200, json={}), "invalid response during guest sign-in"),
    ("/files", httpx.Response(200, json={"files": [{"id": 7}, {"id": 8}]}), "only the configured"),
    ("/download/7", httpx.Response(200, content=b"%PDF-1.4"), "not a complete PDF"),
])
def test_stops_at_failing_stage(path, response, error):
    with pytest.raises(RuntimeError, match=error) as failure:
        run_probe({path: response})
    assert "test-only" not in str(failure.value)
    assert "private details" not in str(failure.value)
