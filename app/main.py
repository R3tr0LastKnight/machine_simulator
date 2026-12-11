from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from app.database import get_db
from app.routers import simulator, event_codes, tasks, events_router


app = FastAPI(
    title="Equipment Monitoring API",
    description="Scheduled Equipment Event Monitoring Service",
    version="1.0.0"
)

app.include_router(simulator.router)
app.include_router(event_codes.router)
app.include_router(tasks.router)
app.include_router(events_router)

@app.get("/")
def root():
    return {
        "message": "Equipment Monitoring API is running"
    }

@app.get("/health")
def health_check():
    return {
        "status": "healthy"
    }

@app.get("/health/db")
def database_health_check(db: Session = Depends(get_db)):

    db.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }