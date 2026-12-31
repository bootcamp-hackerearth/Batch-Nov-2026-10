import re
from pathlib import Path

import pytest

CSS_PATH = Path(__file__).resolve().parents[1] / "ui" / "static" / "css" / "style.css"
CSS = CSS_PATH.read_text(encoding="utf-8")


def colour_variables():
    root = re.search(r":root\s*{(.*?)}", CSS, re.S).group(1)
    return {name: value for name, value in re.findall(r"--([\w-]+):\s*(#[0-9a-fA-F]{6})", root)}


def luminance(hex_colour):
    channels = [int(hex_colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def contrast(first, second):
    high, low = sorted((luminance(first), luminance(second)), reverse=True)
    return (high + 0.05) / (low + 0.05)


TEXT_PAIRS = [
    ("color-text", "color-page-bg"), ("color-text", "color-surface"),
    ("color-text-muted", "color-page-bg"), ("color-text-muted", "color-surface"),
    ("color-text-muted", "color-footer-bg"),
    ("color-accent", "color-page-bg"), ("color-accent", "color-surface"),
    ("color-brand", "color-page-bg"),
    ("color-on-brand", "color-brand"), ("color-on-brand", "color-accent"),
    ("color-on-brand", "color-text-muted"),            # outline button when hovered
]


@pytest.mark.parametrize("foreground, background", TEXT_PAIRS)
def test_text_colours_meet_4_5_to_1(foreground, background):
    colours = colour_variables()
    assert contrast(colours[foreground], colours[background]) >= 4.5


def test_focus_ring_meets_3_to_1_on_the_page_background():
    colours = colour_variables()
    assert contrast(colours["color-accent"], colours["color-page-bg"]) >= 3


def test_css_replaces_the_low_contrast_bootstrap_defaults():
    assert ".btn-outline-secondary" in CSS
    assert re.search(r"\bcode\s*{[^}]*var\(--color-brand\)", CSS)


def test_navbar_brand_can_wrap_on_phones():
    assert "white-space: normal" in CSS


def test_review_table_switches_to_cards_on_phones(client):
    html = client.get("/review-queue").get_data(as_text=True)
    assert "stack-table" in html
    assert 'role="table"' in html
    assert "col-postcode" in html and "col-queued" in html
    assert "@media (max-width: 767.98px)" in CSS


def test_review_script_labels_cells_for_the_card_layout(client):
    script = client.get("/static/js/review_queue.js").get_data(as_text=True)
    assert "dataset.label" in script
    assert "markAsTableRow" in script