import csv
import os

from pathlib import Path
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models import Machine, SimulatorEvent

SNAPSHOT_DIR = Path("data/snapshots")

MAX_SNAPSHOT_ROWS = 500

class MachineNotFoundError(Exception):
    pass

def get_snapshot_directory():

    SNAPSHOT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    return SNAPSHOT_DIR

def create_snapshot(
    db: Session,
    machine_id: str,
    last_processed_cursor: int
):

    #find machine
    machine = db.scalar(
        select(Machine).where(
            Machine.machine_id == machine_id
        )
    )

    if machine is None:
        raise MachineNotFoundError(machine_id)

    #fetch new events
    statement = (
        select(SimulatorEvent)
        .where(
            SimulatorEvent.machine_id == machine_id,
            SimulatorEvent.cursor > last_processed_cursor
        )
        .order_by(SimulatorEvent.cursor.asc())
        .limit(MAX_SNAPSHOT_ROWS)
    )

    events = db.scalars(statement).all()

    #no new events
    if not events:
        return None

    #get cursor range
    start_cursor = events[0].cursor
    end_cursor = events[-1].cursor

    file_name = (
        f"{machine_id}_"
        f"{start_cursor}_"
        f"{end_cursor}.csv"
    )

    snapshot_directory = get_snapshot_directory()

    file_path = snapshot_directory / file_name

    #generate snapshot file

    if not file_path.exists():
        temp_path = snapshot_directory / (
            f".{file_name}.tmp"
        )

        try:
            with open(
                temp_path,
                "w",
                newline="",
                encoding="utf-8"
            ) as csv_file:

                writer = csv.writer(csv_file)

                writer.writerow([
                    "cursor",
                    "timestamp",
                    "event_code"
                ])

                for event in events:

                    writer.writerow([
                        event.cursor,
                        event.timestamp.isoformat(),
                        event.event_code
                    ])

            os.replace(temp_path, file_path)

        finally:
            if temp_path.exists():
                temp_path.unlink()

    return {
        "machine_id": machine_id,
        "file_name": file_name,
        "start_cursor": start_cursor,
        "end_cursor": end_cursor,
        "download_url": (
            f"/v1/simulator/files/{file_name}"
        )
    }
