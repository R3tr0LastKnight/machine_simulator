from pydantic import BaseModel, Field

class SimulatorDownloadRequest(BaseModel):

    machine_id: str = Field(
        min_length=1,
        max_length=50
    )

    last_processed_cursor: int = Field(
        ge=0
    )
    