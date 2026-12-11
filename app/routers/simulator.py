from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session
from app.database import get_db
from app.schemas.simulator import SimulatorDownloadRequest
from app.services.simulator_service import (
    create_snapshot,
    MachineNotFoundError
)

router = APIRouter(
    prefix="/v1/simulator",
    tags=["simulator"]
)

@router.post("/download")
def download_simulator_events(
    request: SimulatorDownloadRequest,
    db: Session = Depends(get_db)
):
    try:
        result = create_snapshot(
            db=db,
            machine_id=request.machine_id,
            last_processed_cursor=request.last_processed_cursor
        )

        if result is None:
            return Response(status_code=204)

        return result

    except MachineNotFoundError:
        raise HTTPException(
            status_code=404,
            detail="Machine not found"
        )

@router.get("/files/{file_name}")
def get_simulator_file(file_name: str):

    if Path(file_name).name != file_name:
        raise HTTPException(
            status_code=400,
            detail="Invalid file name"
        )
    
    if not file_name.endswith(".csv"):
        raise HTTPException(
            status_code=400,
            detail="Invalid file type"
        )

    file_path = Path("data/snapshots") / file_name

    if not file_path.is_file():

            raise HTTPException(
                status_code=404,
                detail="Snapshot not found"
            )
    return FileResponse(
        path = file_path,
        media_type = "text/csv",
        filename = file_name
    )