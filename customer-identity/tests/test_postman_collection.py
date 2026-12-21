import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLLECTION = ROOT / "postman" / "RET-CP-04.postman_collection.json"


def load():
    return json.loads(COLLECTION.read_text(encoding="utf-8"))


def all_requests(items):
    # folders contain more items; a request is an item without "item" inside
    for item in items:
        if "item" in item:
            yield from all_requests(item["item"])
        else:
            yield item


def test_collection_is_a_valid_postman_v21_file():
    data = load()
    assert "v2.1" in data["info"]["schema"]
    assert len(list(all_requests(data["item"]))) >= 20


def test_collection_covers_every_endpoint_of_tdd_section_14():
    urls = " ".join(r["request"]["url"]["raw"] for r in all_requests(load()["item"]))
    for part in ("/ingest/", "/review-queue", "/decision", "/unmerge", "/consent/", "/segments", "/export"):
        assert part in urls, f"no request for {part}"


def test_every_request_has_a_test_script():
    for request in all_requests(load()["item"]):
        scripts = [event for event in request.get("event", []) if event["listen"] == "test"]
        assert scripts, f"'{request['name']}' has no test script"


# Checks the exported Postman collection file is valid and really covers the API