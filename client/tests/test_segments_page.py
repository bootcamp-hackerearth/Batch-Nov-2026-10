def test_segments_form_has_html5_validation(client):
    html = client.get("/segments").get_data(as_text=True)
    assert 'id="segment-name"' in html and 'required minlength="3"' in html
    assert 'id="segment-owner"' in html and 'required minlength="2"' in html
    assert 'min="0" max="10000000"' in html
    assert 'pattern="[A-Za-z][A-Za-z ]{1,49}"' in html


def test_segments_form_has_a_confirmation_window_and_status_region(client):
    html = client.get("/segments").get_data(as_text=True)
    assert 'id="segmentModal"' in html and 'id="confirm-create"' in html
    assert 'id="status-area"' in html and 'aria-live="polite"' in html


def test_segments_page_uses_css_grid_classes(client):
    html = client.get("/segments").get_data(as_text=True)
    assert 'class="segment-grid"' in html
    assert "grid-wide" in html


def test_segments_link_is_active_in_the_navbar(client):
    html = client.get("/segments").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/segments"' in html


def test_segments_script_calls_the_api_and_never_uses_inner_html(client):
    script = client.get("/static/js/segments.js").get_data(as_text=True)
    assert client.get("/static/js/segments.js").status_code == 200
    assert "/api/v1/segments" in script and "rule_json" in script
    assert "innerHTML" not in script