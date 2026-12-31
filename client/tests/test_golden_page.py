def test_golden_page_has_an_accessible_table(client):
    html = client.get("/golden").get_data(as_text=True)
    assert '<caption class="visually-hidden">' in html
    assert html.count('scope="col"') == 6
    assert 'id="golden-body"' in html
    assert "stack-table" in html and "table-responsive" in html


def test_golden_page_has_a_status_region_refresh_and_paging(client):
    html = client.get("/golden").get_data(as_text=True)
    assert 'id="status-area"' in html and 'aria-live="polite"' in html
    for element_id in ("refresh-btn", "previous-btn", "next-btn", "page-label"):
        assert f'id="{element_id}"' in html


def test_golden_page_has_an_unmerge_window_with_an_optional_reason(client):
    html = client.get("/golden").get_data(as_text=True)
    assert 'id="unmergeModal"' in html
    assert 'id="unmerge-form"' in html
    assert 'id="reason"' in html and 'maxlength="200"' in html
    assert 'id="unmerge-confirm"' in html


def test_golden_link_is_active_in_the_navbar(client):
    html = client.get("/golden").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/golden"' in html


def test_golden_script_is_served_and_calls_the_endpoints(client):
    response = client.get("/static/js/golden.js")
    assert response.status_code == 200
    script = response.get_data(as_text=True)
    assert "/api/v1/golden" in script and "min_records=2" in script
    assert "/unmerge" in script


def test_golden_script_never_uses_inner_html(client):
    assert "innerHTML" not in client.get("/static/js/golden.js").get_data(as_text=True)