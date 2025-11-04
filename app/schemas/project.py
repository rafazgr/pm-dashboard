from __future__ import annotations
from typing import Annotated, Literal, Optional, List
from datetime import datetime
from pydantic import BaseModel, StringConstraints, Field, ConfigDict

NameStr = Annotated[str, StringConstraints(min_length=1, max_length=200)]

class ProjectCreate(BaseModel):
    name: NameStr
    description: Optional[str] = None

class ProjectUpdate(BaseModel):
    name: Optional[NameStr] = None
    description: Optional[str] = None

class ProjectOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    owner_id: str
    name: str
    description: Optional[str] = None
    created_at: datetime
    role: Literal["owner", "participant"] = Field(default="participant")
    documents: List[dict] = Field(default_factory=list)
