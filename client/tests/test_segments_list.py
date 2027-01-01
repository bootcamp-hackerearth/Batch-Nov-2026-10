def test_segments_page_has_the_saved_segments_table_and_export_window(client):
    html = client.get("/segments").get_data(as_text=True)
    assert 'id="segments-body"' in html
    assert 'id="exportModal"' in html and 'id="export-confirm"' in html
    assert 'name="channel" id="channel-email"' in html
    assert 'id="export-status"' in html and 'aria-live="polite"' in html


def test_segments_list_script_calls_the_export_endpoint(client):
    response = client.get("/static/js/segments_list.js")
    assert response.status_code == 200
    script = response.get_data(as_text=True)
    assert "/api/v1/segments?limit=" in script
    assert "/export" in script


def test_segments_list_script_never_uses_inner_html(client):
    assert "innerHTML" not in client.get("/static/js/segments_list.js").get_data(as_text=True)