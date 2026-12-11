from datetime import datetime, timezone

import httpx

from sqlalchemy import select

from app.celery_app import celery_app

from app.config import settings

from app.database import SessionLocal

from app.models import (
    Task,
    Execution,
    EventCode,
    ProcessedEvent
)

from app.services.csv_service import parse_event_csv

def ensure_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)

    return value.astimezone(timezone.utc)

def mark_execution_failed(
    execution_id: int,
    error_message: str
):

    db = SessionLocal()

    try:

        execution = db.get(
            Execution,
            execution_id
        )

        if execution:

            execution.status = "FAILED"

            execution.finished_at = datetime.now(
                timezone.utc
            )

            execution.error_message = error_message[:2000]

            db.commit()

    finally:

        db.close()


@celery_app.task(
    name="app.workers.processing.process_task",
    autoretry_for=(Exception,),
    retry_kwargs={"max_retries": 2},
    retry_backoff=True,
    retry_backoff_max=60,
    retry_jitter=True
)
def process_task(task_id: int):

    db = SessionLocal()

    execution = None

    try:

        # 1. Load the monitoring task

        task = db.get(Task, task_id)

        if task is None:
            return {"status": "TASK_NOT_FOUND"}

        if task.status != "ACTIVE":
            return {"status": "TASK_NOT_ACTIVE"}

        now = datetime.now(timezone.utc)

        if now >= ensure_utc(task.stop_at):

            task.status = "COMPLETED"

            db.commit()

            return {"status": "TASK_COMPLETED"}

        # 2. Create execution history

        execution = Execution(
            task_id=task.task_id,
            status="RUNNING",
            started_at=now,
            records_downloaded=0,
            matching_events_stored=0
        )

        db.add(execution)

        db.commit()

        db.refresh(execution)

        # Save values before making external requests

        machine_id = task.machine_id

        last_cursor = task.last_processed_cursor

        # 3. Ask simulator for new event metadata

        base_url = settings.SIMULATOR_BASE_URL.rstrip("/")

        with httpx.Client(timeout=30) as client:

            metadata_response = client.post(
                f"{base_url}/v1/simulator/download",
                json={
                    "machine_id": machine_id,
                    "last_processed_cursor": last_cursor
                }
            )

            # No new events

            if metadata_response.status_code == 204:

                execution.status = "SKIPPED"

                execution.finished_at = datetime.now(
                    timezone.utc
                )

                db.commit()

                return {"status": "SKIPPED"}

            metadata_response.raise_for_status()

            metadata = metadata_response.json()

            # Validate simulator metadata before downloading.

            if metadata.get("machine_id") != machine_id:
                raise ValueError("Simulator returned an incorrect machine ID")

            if metadata.get("start_cursor") != last_cursor + 1:
                raise ValueError("Simulator returned an unexpected start cursor")

            if metadata.get("end_cursor", 0) < metadata.get("start_cursor", 1):
                raise ValueError("Simulator returned an invalid cursor range")

            if metadata.get("end_cursor", 0) - metadata.get("start_cursor", 0) + 1 > 500:
                raise ValueError("Simulator returned more than 500 events")

            if not metadata.get("file_name"):
                raise ValueError("Simulator did not provide a file name")

            if not metadata.get("download_url", "").startswith("/v1/simulator/files/"):
                raise ValueError("Simulator returned an invalid download URL")

            # 4. Download CSV

            download_response = client.get(
                f"{base_url}{metadata['download_url']}"
            )

            download_response.raise_for_status()

            csv_content = download_response.text

        # 5. Validate CSV

        events = parse_event_csv(
            csv_content=csv_content,
            expected_machine_id=machine_id,
            expected_start_cursor=metadata["start_cursor"],
            expected_end_cursor=metadata["end_cursor"]
        )

        execution.file_name = metadata["file_name"]

        execution.start_cursor = metadata["start_cursor"]

        execution.end_cursor = metadata["end_cursor"]

        execution.records_downloaded = len(events)

        db.commit()

        # 6. Fetch active event-code rules

        active_rules = db.scalars(
            select(EventCode).where(
                EventCode.is_active.is_(True)
            )
        ).all()

        severity_lookup = {
            rule.event_code: rule.severity
            for rule in active_rules
        }
    
        db.commit()

        # 7. Save matching events and update cursor
        #    in ONE transaction.

        try:

            with db.begin():

                current_task = db.get(
                    Task,
                    task_id
                )

                if current_task is None:
                    raise ValueError("Task no longer exists")

                # Protect against an older/duplicate delivery.

                if current_task.last_processed_cursor >= metadata["end_cursor"]:

                    execution.status = "SKIPPED"

                    execution.finished_at = datetime.now(
                        timezone.utc
                    )

                else:

                    # Do not move cursor backwards or skip
                    # an unexpected gap in the downloaded range.

                    if metadata["start_cursor"] != current_task.last_processed_cursor + 1:
                        raise ValueError(
                            "Simulator returned an unexpected cursor range"
                        )

                    stored_count = 0

                    for event in events:

                        severity = severity_lookup.get(
                            event["event_code"]
                        )

                        # Ignore unregistered/noise events.
                        # They are still considered processed
                        # because the cursor advances below.

                        if severity is None:
                            continue

                        existing = db.scalar(
                            select(ProcessedEvent).where(
                                ProcessedEvent.machine_id == machine_id,
                                ProcessedEvent.cursor == event["cursor"]
                            )
                        )

                        if existing:
                            continue

                        processed_event = ProcessedEvent(
                            machine_id=machine_id,
                            cursor=event["cursor"],
                            timestamp=event["timestamp"],
                            event_code=event["event_code"],
                            severity=severity
                        )

                        db.add(processed_event)

                        stored_count += 1

                    # Advance only after processing all rows.

                    current_task.last_processed_cursor = metadata["end_cursor"]

                    execution.status = "SUCCESS"

                    execution.matching_events_stored = stored_count

                    execution.finished_at = datetime.now(
                        timezone.utc
                    )

        except Exception:
            db.rollback()
            raise

        return {
            "task_id": task_id,
            "status": execution.status,
            "records_downloaded": len(events),
            "matching_events_stored": execution.matching_events_stored
        }

    except Exception as error:

        db.rollback()

        if execution is not None:

            mark_execution_failed(
                execution.execution_id,
                str(error)
            )

        # For this initial implementation, record the failure
        # without automatically retrying it.

        raise

    finally:

        db.close()