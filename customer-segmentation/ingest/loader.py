import csv
from pathlib import Path

from ingest.normalise import normalise_record

def load_source_file(file_path: Path, source_system: str):
    # Read and normalise records from one CSV file

    records = []
    rejected = []

    with open(file_path, "r", encoding="utf-8-sig", newline="") as file:
        reader = csv.DictReader(file)

        for row_number, row in enumerate(reader, start=2):
            try:
                record = normalise_record(row, source_system)
                records.append(record)

            except ValueError as error:
                rejected.append({
                    "row": row_number,
                    "reason": str(error)
                })

    return records, rejected


def load_all_sources(input_dir: Path):
    # Load customer records from all three source systems

    sources = {
        "POS": input_dir / "pos.csv",
        "ECOMMERCE": input_dir / "ecommerce.csv",
        "LOYALTY": input_dir / "loyalty.csv"
    }

    all_records = []
    all_rejected = []

    for source_system, file_path in sources.items():
        records, rejected = load_source_file(file_path, source_system)

        all_records.extend(records)
        all_rejected.extend(rejected)

    return all_records, all_rejected