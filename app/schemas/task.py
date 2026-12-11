from datetime import datetime

from pydantic import (
    BaseModel,
    Field,
    AwareDatetime,
    model_validator
)


class TaskCreate(BaseModel):

    machine_id: str = Field(
        min_length=1,
        max_length=50
    )

    start_at: AwareDatetime

    stop_at: AwareDatetime

    interval_minutes: int = Field(
        gt=0,
        strict=True
    )

    @model_validator(mode="after")
    def validate_schedule(self):

        if self.stop_at <= self.start_at:
            raise ValueError(
                "stop_at must be later than start_at"
            )

        return self


class TaskResponse(BaseModel):

    task_id: int

    machine_id: str

    status: str

    start_at: datetime

    stop_at: datetime

    interval_minutes: int

    last_processed_cursor: int

    model_config = {
        "from_attributes": True
    }