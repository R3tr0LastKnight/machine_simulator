-run app
uvicorn app.main:app --reload

--open postgresql in terminal
docker exec -it equipment-postgres psql -U postgres -d equipment_monitor

--create tables
python -m app.create_tables

--event generator
python -m app.simulator.generator

--activate venv
.\venv\Scripts\Activate.ps1

