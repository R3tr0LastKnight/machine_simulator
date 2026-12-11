from sqlalchemy import select
from app.database import SessionLocal
from app.models import Machine

def seed_machines():

    db = SessionLocal()

    try:
        machines= ["ETCH-001", "ETCH-002"]

        for machine_id in machines:
            existing_machine = db.scalar(
                select(Machine).where(
                    Machine.machine_id == machine_id
                )
            )

            if existing_machine:
                print(f"{machine_id} already exists.")
                continue
            
            machine = Machine(
                machine_id=machine_id,
                last_generated_cursor=0
            )

            db.add(machine)
        db.commit()

        print("Machines registered successfully.")

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()

if __name__ == "__main__":
    seed_machines()
