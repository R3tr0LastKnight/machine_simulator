from app.celery_app import celery_app


@celery_app.task(
    name="app.workers.processing.process_task"
)
def process_task(task_id: int):

    print(
        f"Processing monitoring task: {task_id}"
    )

    return {
        "task_id": task_id,
        "status": "PROCESSING_STARTED"
    }