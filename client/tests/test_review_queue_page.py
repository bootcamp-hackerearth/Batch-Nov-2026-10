import pytest


def test_review_queue_page_has_an_accessible_table(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert '<caption class="visually-hidden">' in html
    assert html.count('scope="col"') == 7
    assert 'id="queue-body"' in html
    assert "table-responsive" in html


def test_review_queue_page_has_a_status_region_and_refresh_button(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert 'id="status-area"' in html and 'aria-live="polite"' in html
    assert 'id="refresh-btn"' in html


def test_review_queue_page_has_a_decision_window_with_a_required_name(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert 'id="decisionModal"' in html
    assert 'id="decision-form"' in html
    assert 'id="reviewer"' in html
    assert 'required minlength="2"' in html
    assert 'id="decision-confirm"' in html


def test_review_queue_link_is_active_in_the_navbar(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/review-queue"' in html


def test_review_queue_script_is_served(client):
    assert client.get("/static/js/review_queue.js").status_code == 200


def test_review_queue_script_sends_decisions_to_the_decision_endpoint(client):
    script = client.get("/static/js/review_queue.js").get_data(as_text=True)
    assert "/decision" in script
    assert "keep_separate" in script


@pytest.mark.parametrize("path", ["/static/js/ingest.js", "/static/js/review_queue.js"])
def test_page_scripts_never_use_inner_html(client, path):
    assert "innerHTML" not in client.get(path).get_data(as_text=True)


def test_ingest_samples_include_a_review_queue_pair(client):
    script = client.get("/static/js/ingest.js").get_data(as_text=True)
    assert script.count('name: "Priya Menon"') == 2