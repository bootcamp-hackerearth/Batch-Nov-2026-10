def test_dashboard_has_eight_cards_in_a_bootstrap_grid(client):
    html = client.get("/dashboard").get_data(as_text=True)
    assert html.count('class="col-12 col-sm-6 col-xl-3"') == 8
    assert 'class="row g-3"' in html
    for element_id in ("stat-records", "stat-links", "stat-profiles", "stat-merged",
                       "stat-consent", "stat-review", "stat-segments"):
        assert f'id="{element_id}"' in html


def test_dashboard_has_a_status_region_and_refresh_button(client):
    html = client.get("/dashboard").get_data(as_text=True)
    assert 'id="dashboard-status"' in html and 'aria-live="polite"' in html
    assert 'id="dashboard-refresh"' in html


def test_dashboard_link_is_active_in_the_navbar(client):
    html = client.get("/dashboard").get_data(as_text=True)
    assert html.count('aria-current="page"') == 1
    assert 'href="/dashboard"' in html


def test_dashboard_script_reads_stats_and_never_uses_inner_html(client):
    response = client.get("/static/js/dashboard.js")
    assert response.status_code == 200
    script = response.get_data(as_text=True)
    assert "/api/v1/stats" in script
    assert "innerHTML" not in script