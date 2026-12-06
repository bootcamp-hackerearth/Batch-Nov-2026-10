import csv
from datetime import datetime, timezone
from pathlib import Path

from segmentation.segment_builder import build_segment


def refresh_segment(
    profiles: list[dict],
    segment: dict,
    consent_history: list[dict]
) -> list[dict]:
    # Rebuild a segment using the latest profiles and consent

    return build_segment(
        profiles,
        segment,
        consent_history
    )


def export_segment(
    profiles: list[dict],
    segment: dict,
    consent_history: list[dict],
    output_dir: Path
) -> Path:
    # Refresh and export a segment using only eligible customers

    channel = segment.get("channel")

    if channel not in {"email", "sms", "whatsapp"}:
        raise ValueError(
            "A valid marketing channel is required for export."
        )

    # Refresh the segment immediately before exporting.
    eligible_profiles = refresh_segment(
        profiles,
        segment,
        consent_history
    )

    # Create output directory if it doesn't exist.
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # Make a safe filename from the segment name.
    safe_name = "".join(
        character.lower() if character.isalnum() else "_"
        for character in segment["name"]
    ).strip("_")

    timestamp = datetime.now(timezone.utc).strftime(
        "%Y%m%d_%H%M%S"
    )

    output_file = output_dir / f"{safe_name}_{timestamp}.csv"

    # Write only Golden ID and marketing channel.
    with output_file.open(
        "w",
        newline="",
        encoding="utf-8"
    ) as file:

        writer = csv.DictWriter(
            file,
            fieldnames=["golden_id", "channel"]
        )

        writer.writeheader()

        for profile in eligible_profiles:
            writer.writerow({
                "golden_id": profile["golden_id"],
                "channel": channel
            })

    return output_file