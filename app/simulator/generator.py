import random
import time

from datetime import datetime, timezone
from sqlalchemy import select
from app.database import SessionLocal
from app.models import Machine, SimulatorEvent

EVENT_DISTRIBUTION = [
    "NORMAL_OPERATION",
    "TEMP_HIGH",
    "PRESSURE_LOW",
    "MOTOR_FAILURE",
    "SENSOR_ERROR"    
]

EVENT_WEIGHTS = [
    60,
    15,
    15,
    5,
    5
]

def generate_machine_event(db, machine):

    event_code = random.choices(
        EVENT_DISTRIBUTION,
        weights=EVENT_WEIGHTS,
        k=1
    )[0]

    machine.last_generated_cursor += 1

    event = SimulatorEvent(
        machine_id=machine.machine_id,
        cursor=machine.last_generated_cursor,
        timestamp=datetime.now(timezone.utc),
        event_code=event_code
    )
    db.add(event)

    print(
        f"[{machine.machine_id}] "
        f"Cursor: {machine.last_generated_cursor} "
        f"Event: {event_code}"
    )

def generate_events():
    db = SessionLocal()

    try:
        machines = db.scalars(
            select(Machine).order_by(Machine.id)
        ).all()

        for machine in machines:
            generate_machine_event(db, machine)

        db.commit()

    except Exception:

        db.rollback()
        raise

    finally:
        db.close()

def run_generator():
    print("Machine simulator started")

    while True:
        try:
            generate_events()

        except Exception as error:
            print(f"Generator error: {error}")

        time.sleep(3)

if __name__ == "__main__":
    run_generator()