from main import CLIApp
from core.storage import MemoryStorage


def drive(inputs, storage=None):
    """Feed scripted keystrokes to the CLI and capture everything it prints."""
    feed, out = iter(inputs), []

    def read(prompt):
        try:
            return next(feed)
        except StopIteration:
            raise EOFError from None

    CLIApp(storage or MemoryStorage(), read=read,
           write=lambda *a: out.append(" ".join(str(x) for x in a))).run()
    return "\n".join(out)


def test_ingest_match_and_view():
    text = drive(["1", "", "2", "4", "0"])
    assert "Loaded 6, skipped 0" in text
    assert "{'created': 4, 'merged': 0, 'queued_for_review': 1}" in text
    assert "G-0001 | priya sharma" in text


def test_errors_are_friendly_and_loop_continues():
    text = drive(["abc", "1", "nofile.json", "5", "G-0001", "bogus", "n", "0"])
    assert "Invalid choice" in text
    assert "Error: Could not read nofile.json" in text
    assert "Error: Unknown golden_id" in text or "Error: Unknown purpose" in text


def test_eof_exits_cleanly():
    assert "Bye" in drive([])
