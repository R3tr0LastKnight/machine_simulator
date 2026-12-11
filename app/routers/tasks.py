from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    status
)

from fastapi.responses import Response

from sqlalchemy.orm import Session

from app.database import get_db

from app.schemas.task import (
    TaskCreate,
    TaskResponse
)

from app.services.task_service import (
    create_task,
    get_tasks,
    get_task,
    pause_task,
    resume_task,
    delete_task,
    TaskNotFoundError,
    MachineNotFoundError
)
from app.models import Task, Execution
from app.schemas.execution import ExecutionResponse
from sqlalchemy import select


router = APIRouter(
    prefix="/v1/tasks",
    tags=["Tasks"]
)


@router.post(
    "",
    response_model=TaskResponse,
    status_code=status.HTTP_201_CREATED
)
def create_new_task(
    request: TaskCreate,
    db: Session = Depends(get_db)
):

    try:

        return create_task(
            db=db,
            machine_id=request.machine_id,
            start_at=request.start_at,
            stop_at=request.stop_at,
            interval_minutes=request.interval_minutes
        )

    except MachineNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Machine not found"
        )


@router.get(
    "",
    response_model=list[TaskResponse]
)
def list_tasks(
    db: Session = Depends(get_db)
):

    return get_tasks(db)


@router.get(
    "/{task_id}",
    response_model=TaskResponse
)
def read_task(
    task_id: int,
    db: Session = Depends(get_db)
):

    try:

        return get_task(db, task_id)

    except TaskNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )


@router.patch(
    "/{task_id}/pause",
    response_model=TaskResponse
)
def pause_existing_task(
    task_id: int,
    db: Session = Depends(get_db)
):

    try:

        return pause_task(db, task_id)

    except TaskNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.patch(
    "/{task_id}/resume",
    response_model=TaskResponse
)
def resume_existing_task(
    task_id: int,
    db: Session = Depends(get_db)
):

    try:

        return resume_task(db, task_id)

    except TaskNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    except ValueError as error:

        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.delete(
    "/{task_id}",
    status_code=status.HTTP_204_NO_CONTENT
)
def remove_task(
    task_id: int,
    db: Session = Depends(get_db)
):

    try:

        delete_task(db, task_id)

        return Response(status_code=204)

    except TaskNotFoundError:

        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )


@router.get(
    "/{task_id}/executions",
    response_model=list[ExecutionResponse]
)
def get_task_executions(
    task_id: int,
    db: Session = Depends(get_db)
):

    task = db.get(Task, task_id)

    if task is None:

        raise HTTPException(
            status_code=404,
            detail="Task not found"
        )

    statement = (
        select(Execution)
        .where(
            Execution.task_id == task_id
        )
        .order_by(
            Execution.started_at.desc(),
            Execution.execution_id.desc()
        )
    )

    return db.scalars(statement).all()