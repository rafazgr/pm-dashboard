from __future__ import annotations
from typing import List, Optional
from pydantic import BaseModel, ConfigDict

class DocumentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    project_id: str
    filename: str

class DocumentList(BaseModel):
    items: List[DocumentOut]

class DocumentUpdate(BaseModel):
    filename: Optional[str] = None
