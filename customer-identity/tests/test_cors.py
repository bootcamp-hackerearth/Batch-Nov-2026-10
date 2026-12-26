from app import create_app


def test_allowed_website_gets_cors_header():
    client = create_app("testing").test_client()
    response = client.get("/api/v1/health", headers={"Origin": "http://localhost:3000"})
    assert response.status_code == 200
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"


def test_unknown_website_gets_no_cors_header():
    client = create_app("testing").test_client()
    response = client.get("/api/v1/health", headers={"Origin": "http://evil-site.com"})
    assert "Access-Control-Allow-Origin" not in response.headers


def test_preflight_request_allowed():
    # browsers first ask with OPTIONS ("preflight") before sending a POST
    client = create_app("testing").test_client()
    response = client.options(
        "/api/v1/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert response.headers["Access-Control-Allow-Origin"] == "http://localhost:3000"
    assert "POST" in response.headers["Access-Control-Allow-Methods"]


# notes: CORS test. The browser sends an "Origin" header saying which website is calling.
# Testing config allows only http://localhost:3000