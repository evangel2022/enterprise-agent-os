from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, model_validator


class AgentStatus(StrEnum):
    ACTIVE = "active"
    PILOT = "pilot"
    REVIEW = "review"
    DRAFT = "draft"


class RiskLevel(StrEnum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class ToolCategory(StrEnum):
    KNOWLEDGE = "knowledge"
    DATA = "data"
    COMMUNICATION = "communication"
    PRODUCTIVITY = "productivity"
    SECURITY = "security"
    FINANCE = "finance"


class AgentTool(BaseModel):
    name: str = Field(min_length=2, max_length=120)
    category: ToolCategory
    description: str = Field(min_length=4, max_length=280)


class Agent(BaseModel):
    id: str = Field(pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    name: str = Field(min_length=2, max_length=120)
    summary: str = Field(min_length=12, max_length=320)
    status: AgentStatus
    risk_level: RiskLevel
    owner: str = Field(min_length=2, max_length=120)
    version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    tags: list[str] = Field(default_factory=list, max_length=12)
    declared_tools: list[AgentTool] = Field(default_factory=list, max_length=20)
    registered_at: datetime
    last_reviewed_at: datetime | None = None
    source: Literal["seed"] = "seed"
    read_only: Literal[True] = True


class AgentSeedManifest(BaseModel):
    manifest_version: str
    generated_at: datetime
    notice: str
    agents: list[Agent]

    @model_validator(mode="after")
    def validate_unique_ids(self) -> AgentSeedManifest:
        ids = [agent.id for agent in self.agents]
        if len(ids) != len(set(ids)):
            raise ValueError("Agent seed manifest contains duplicate agent IDs")
        return self


class AgentListData(BaseModel):
    items: list[Agent]
    total: int
    registry_total: int
    source: Literal["seed"] = "seed"
    notice: str


class AgentDetailData(BaseModel):
    agent: Agent
    source: Literal["seed"] = "seed"
    notice: str
