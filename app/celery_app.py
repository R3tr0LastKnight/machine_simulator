from celery import Celery

from app.config import settings


celery_app = Celery(
    "equipment_monitor",

    broker=settings.REDIS_URL,

    backend=settings.REDIS_URL,

    include=[
        "app.workers.scheduler",
        "app.workers.processing"
    ]
)


celery_app.conf.update(

    timezone="UTC",

    enable_utc=True,

    task_serializer="json",

    accept_content=["json"],

    result_serializer="json",

    beat_schedule={

        "check-due-equipment-tasks": {

            "task": "app.workers.scheduler.dispatch_due_tasks",

            "schedule": 10.0

        }

    }

)