from typing import List, Optional
from pydantic import BaseModel


class ProcedureStep(BaseModel):
    step: int
    title: str
    description: str
    required_docs: List[str] = []


class OfficialPortal(BaseModel):
    name: str
    url: str
    description: str


class ProceduralGuideResponse(BaseModel):
    id: int
    action_type: str
    title_en: str
    title_ur: Optional[str]
    description_en: Optional[str]
    description_ur: Optional[str]
    steps: List[ProcedureStep]
    official_portals: List[OfficialPortal]
    category: str

    model_config = {"from_attributes": True}


class ProcedureListResponse(BaseModel):
    procedures: List[ProceduralGuideResponse]
    total: int
