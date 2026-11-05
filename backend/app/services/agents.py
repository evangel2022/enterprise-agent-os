from __future__ import annotations

import json
from pathlib import Path

from app.schemas.agents import Agent, AgentListData, AgentSeedManifest, AgentStatus, RiskLevel


class AgentCatalogService:
    """Reads the Phase 1-A read-only seed inventory.

    This is deliberately not a registry: it performs no writes, no lifecycle
    transitions, and no runtime calls. The API labels the source as ``seed`` so
    the Console can never present it as a live control plane.
    """

    def __init__(self, manifest: AgentSeedManifest) -> None:
        self._manifest = manifest
        self._agents_by_id = {agent.id: agent for agent in manifest.agents}

    @classmethod
    def from_path(cls, path: Path) -> AgentCatalogService:
        raw = json.loads(path.read_text(encoding="utf-8"))
        manifest = AgentSeedManifest.model_validate(raw)
        return cls(manifest)

    @property
    def notice(self) -> str:
        return self._manifest.notice

    def list_agents(
        self,
        *,
        status: AgentStatus | None = None,
        risk: RiskLevel | None = None,
        search: str | None = None,
    ) -> AgentListData:
        agents = self._manifest.agents
        filtered = [
            agent
            for agent in agents
            if (status is None or agent.status is status)
            and (risk is None or agent.risk_level is risk)
            and (not search or self._matches_search(agent, search))
        ]
        return AgentListData(
            items=filtered,
            total=len(filtered),
            registry_total=len(agents),
            notice=self._manifest.notice,
        )

    def get_agent(self, agent_id: str) -> Agent | None:
        return self._agents_by_id.get(agent_id)

    @staticmethod
    def _matches_search(agent: Agent, search: str) -> bool:
        needle = search.strip().casefold()
        if not needle:
            return True
        haystack = " ".join(
            [
                agent.name,
                agent.summary,
                agent.owner,
                *agent.tags,
                *(tool.name for tool in agent.declared_tools),
            ]
        ).casefold()
        return needle in haystack
