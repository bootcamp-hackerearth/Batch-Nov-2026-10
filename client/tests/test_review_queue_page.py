def test_review_queue_page_has_an_accessible_table(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert '<caption class="visually-hidden">' in html
    assert html.count('scope="col"') == 6
    assert 'id="queue-body"' in html
    assert "table-responsive" in html


def test_review_queue_page_has_a_status_region_and_refresh_button(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert 'id="status-area"' in html and 'aria-live="polite"' in html
    assert 'id="refresh-btn"' in html


def test_review_queue_link_is_active_in_the_navbar(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/review-queue"' in html


def test_review_queue_script_is_served(client):
    assert client.get("/static/js/review_queue.js").status_code == 200


def test_ingest_samples_include_a_review_queue_pair(client):
    script = client.get("/static/js/ingest.js").get_data(as_text=True)
    assert script.count('name: "Priya Menon"') == 2