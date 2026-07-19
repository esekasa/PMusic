from enum import StrEnum
from pydantic import BaseModel

class Status(StrEnum):
    QUEUED='queued'; DOWNLOADING='downloading'; COMPLETED='completed'; FAILED='failed'

class StartRequest(BaseModel):
    token: str
    batch_name: str | None = None
