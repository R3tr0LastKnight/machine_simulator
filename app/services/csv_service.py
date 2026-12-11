import csv
from io import StringIO

from datetime import datetime


class InvalidCSVError(Exception):
    pass


def parse_event_csv(
    csv_content: str,
    expected_machine_id: str,
    expected_start_cursor: int,
    expected_end_cursor: int
):

    reader = csv.DictReader(
        StringIO(csv_content)
    )

    expected_columns = {
        "cursor",
        "timestamp",
        "event_code"
    }

    if set(reader.fieldnames or []) != expected_columns:
        raise InvalidCSVError(
            "Invalid CSV headers"
        )

    events = []

    previous_cursor = None

    for row in reader:

        try:

            cursor = int(row["cursor"])

            timestamp = datetime.fromisoformat(
                row["timestamp"].replace("Z", "+00:00")
            )

            event_code = row["event_code"].strip().upper()

            if timestamp.tzinfo is None:
                raise ValueError("Timestamp must include timezone")

            if not event_code:
                raise ValueError("Event code cannot be empty")

            if previous_cursor is not None and cursor <= previous_cursor:
                raise ValueError("Cursors must be strictly increasing")

            if cursor <= 0:
                raise ValueError("Cursor must be positive")

            previous_cursor = cursor

            events.append({
                "cursor": cursor,
                "timestamp": timestamp,
                "event_code": event_code
            })

        except Exception as error:

            raise InvalidCSVError(
                f"Invalid CSV row: {error}"
            ) from error

    if not events:
        raise InvalidCSVError(
            "CSV snapshot contains no event rows"
        )

    if events[0]["cursor"] != expected_start_cursor:
        raise InvalidCSVError(
            "CSV start cursor does not match metadata"
        )

    if events[-1]["cursor"] != expected_end_cursor:
        raise InvalidCSVError(
            "CSV end cursor does not match metadata"
        )

    if len(events) > 500:
        raise InvalidCSVError(
            "CSV contains more than 500 rows"
        )

    return events