"""flask seed-demo : load data/sample_data.json through the same services the API uses."""
import json
from pathlib import Path

import click
from flask.cli import with_appcontext

from app.extensions import db
from api.services.identity_service import run_matching
from api.services.ingest_service import ingest_batch


@click.command("seed-demo")
@click.option("--file", "path", default="data/sample_data.json", show_default=True)
@with_appcontext
def seed_demo(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    for source, rows in data.items():
        loaded, errors = ingest_batch(source, rows)
        click.echo(f"{source}: loaded {loaded}, skipped {len(errors)}")
        run_matching()
    db.session.commit()
    click.echo("Done.")
