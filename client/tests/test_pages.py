import pytest

from ui import create_app


def test_home_page_has_header_nav_main_and_footer(client):
    html = client.get("/").get_data(as_text=True)
    for tag in ("<header", "<nav", "<main", "<footer"):
        assert tag in html


def test_home_page_declares_language_and_viewport(client):
    html = client.get("/").get_data(as_text=True)
    assert '<html lang="en">' in html
    assert 'name="viewport"' in html


@pytest.mark.parametrize("path", [
    "/static/css/style.css",
    "/static/vendor/bootstrap/bootstrap.min.css",
    "/static/vendor/bootstrap/bootstrap.bundle.min.js",
])
def test_stylesheets_and_scripts_are_served(client, path):
    assert client.get(path).status_code == 200


def test_api_address_is_available_to_page_scripts(client):
    html = client.get("/").get_data(as_text=True)
    assert '<meta name="api-base-url" content="http://api.test:5000">' in html


def test_app_refuses_to_start_without_a_secret_key():
    with pytest.raises(RuntimeError):
        create_app({"SECRET_KEY": ""})