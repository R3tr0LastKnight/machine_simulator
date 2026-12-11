-run app
uvicorn app.main:app --reload

--open postgresql in terminal
docker exec -it equipment-postgres psql -U postgres -d equipment_monitor

