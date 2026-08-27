import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.core.middleware import register_middleware

def test_request_logging_middleware_ascii_safe(caplog):
    """
    Ensure the request logging middleware emits ASCII-safe characters (no Unicode arrows)
    so it does not crash on Windows CP1252 terminals.
    """
    app = FastAPI()
    register_middleware(app)

    @app.get("/api/v1/test")
    def test_endpoint():
        return {"status": "ok"}

    client = TestClient(app)
    
    with caplog.at_level("INFO"):
        response = client.get("/api/v1/test")
        
    assert response.status_code == 200
    
    # Check that log messages were emitted and do not contain the unicode arrows
    log_text = caplog.text
    assert "->" in log_text, "Expected ASCII '->' in request log"
    assert "<-" in log_text, "Expected ASCII '<-' in response log"
    assert "→" not in log_text, "Unicode arrow '→' found in logs, which breaks Windows CP1252"
    assert "←" not in log_text, "Unicode arrow '←' found in logs, which breaks Windows CP1252"
