from app.llm.groq_client import GroqClient


def test_groq_client_falls_back_when_key_missing(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    client = GroqClient(api_key="")
    res = client.generate("Summarize this task")
    assert res.used_fallback is True
    assert res.provider == "local-stub"
    assert "Summarize this task" in res.content


def test_groq_client_handles_http_error_without_leaking_key(monkeypatch):
    from urllib import error

    def fake_urlopen(req, timeout=20.0):
        assert "Authorization" in req.headers
        raise error.HTTPError(req.full_url, 401, "Unauthorized", hdrs=None, fp=None)

    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen)
    client = GroqClient(api_key="gsk_test_secret_key")
    res = client.generate("Hello")
    assert res.used_fallback is True
    assert res.error == "HTTP 401"
    assert "gsk_test_secret_key" not in res.content
