import pytest


@pytest.mark.parametrize("source", ["pos", "ecom", "loyalty"])
def test_ingest_page_has_a_form_for_each_source(client, source):
    html = client.get("/ingest").get_data(as_text=True)
    assert f'data-source="{source}"' in html
    assert f'id="records-{source}"' in html


def test_ingest_forms_use_html5_validation(client):
    html = client.get("/ingest").get_data(as_text=True)
    assert html.count("<textarea") == 3
    assert html.count(" required ") >= 3 or html.count(" required\n") >= 3 or html.count("required minlength") >= 3
    assert 'minlength="10"' in html


def test_ingest_page_has_a_confirmation_window_and_a_status_region(client):
    html = client.get("/ingest").get_data(as_text=True)
    assert 'id="confirmModal"' in html
    assert 'id="confirm-send"' in html
    assert 'id="status-area"' in html and 'aria-live="polite"' in html


def test_ingest_link_is_active_in_the_navbar(client):
    html = client.get("/ingest").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/ingest"' in html


def test_ingest_script_is_served(client):
    assert client.get("/static/js/ingest.js").status_code == 200