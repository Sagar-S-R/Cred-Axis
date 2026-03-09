"""
AgentExecutor — the ONLY interface between backend and agentic layer.

Backend calls:
  await agent_executor.run_initial(application_id)
  await agent_executor.run_control(application_id, modification_object)
  await agent_executor.resume(application_id, correction_payload)

All three return an AgentExecutionResult-compatible dict.

Checkpointing:
  Uses Redis-based LangGraph checkpointer.
  Thread ID = application_id (preserves state across calls).

Rules:
  * No DB calls here.
  * No HTTP here.
  * No status changes here.
  * Pure computation + orchestration.
"""
from __future__ import annotations

import asyncio
from typing import Any

from agentic.contracts import AgentExecutionResult
from agentic.graph import (
    build_control_graph,
    build_initial_graph,
    build_resume_graph,
)
from agentic.state import CreditAppState
from core.config import settings
from utils.logger import get_logger

logger = get_logger(__name__)


def _get_checkpointer():
    """Build and return a Redis-based LangGraph checkpointer if available."""
    try:
        from langgraph.checkpoint.redis import RedisSaver
        return RedisSaver.from_conn_string(settings.REDIS_URL)
    except Exception as exc:
        logger.warning(f"Redis checkpointer unavailable ({exc}), using in-memory.")
        try:
            from langgraph.checkpoint.memory import MemorySaver
            return MemorySaver()
        except Exception:
            return None


class AgentExecutor:
    """Singleton executor that wraps graph invocations."""

    def __init__(self) -> None:
        self._checkpointer = _get_checkpointer()

    def _compile_graph(self, graph_builder):
        """Compile with checkpointer if available."""
        if self._checkpointer:
            try:
                return graph_builder.compile(checkpointer=self._checkpointer)
            except Exception:
                pass
        return graph_builder.compile()

    async def run_initial(self, application_id: str) -> dict[str, Any]:
        """
        Run the full initial credit analysis graph.
        Returns the standard AgentExecutionResult output contract.
        """
        logger.info(f"[Executor] run_initial: {application_id}")

        initial_state = CreditAppState(
            application_id=application_id,
            raw_documents=self._get_documents(application_id),
        )

        graph = self._compile_graph(build_initial_graph())
        config = {"configurable": {"thread_id": application_id}}

        try:
            final_state_raw = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: graph.invoke(initial_state.model_dump(), config=config),
            )
            final_state = CreditAppState(**final_state_raw)
            result = final_state.to_output_contract()
            _validate_result(result)
            return result

        except Exception as exc:
            logger.exception(f"[Executor] run_initial failed: {exc}")
            raise

    async def run_control(
        self, application_id: str, modification_object: dict
    ) -> dict[str, Any]:
        """
        Run the control-mode graph with a modification payload.
        Forks from the latest checkpoint for this thread.
        """
        logger.info(f"[Executor] run_control: {application_id} mod={modification_object}")

        initial_state = CreditAppState(
            application_id=application_id,
            modification_object=modification_object,
            raw_documents=self._get_documents(application_id),
        )

        graph = self._compile_graph(build_control_graph())
        config = {"configurable": {"thread_id": f"{application_id}_control"}}

        try:
            final_state_raw = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: graph.invoke(initial_state.model_dump(), config=config),
            )
            final_state = CreditAppState(**final_state_raw)
            result = final_state.to_output_contract()
            _validate_result(result)
            return result

        except Exception as exc:
            logger.exception(f"[Executor] run_control failed: {exc}")
            raise

    async def resume(
        self, application_id: str, correction_payload: dict
    ) -> dict[str, Any]:
        """
        Resume execution after a HITL interrupt.
        Injects correction into state, continues from resume_node.
        """
        logger.info(f"[Executor] resume: {application_id} correction={correction_payload}")

        initial_state = CreditAppState(
            application_id=application_id,
            modification_object=correction_payload,
            requires_human=False,
            raw_documents=self._get_documents(application_id),
            flags={"hitl_override": True},  # tells extraction_node to skip HITL confidence check
        )

        graph = self._compile_graph(build_resume_graph())
        config = {"configurable": {"thread_id": f"{application_id}_resume"}}

        try:
            final_state_raw = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: graph.invoke(initial_state.model_dump(), config=config),
            )
            final_state = CreditAppState(**final_state_raw)
            result = final_state.to_output_contract()
            _validate_result(result)
            return result

        except Exception as exc:
            logger.exception(f"[Executor] resume failed: {exc}")
            raise

    @staticmethod
    def _get_documents(application_id: str) -> list[str]:
        """
        Look up document paths for an application from the storage layer.
        In initial implementation returns empty list — documents are uploaded separately.
        """
        import os
        from core.config import settings

        docs_dir = os.path.join(
            settings.LOCAL_STORAGE_PATH, application_id, "documents"
        )
        if not os.path.isdir(docs_dir):
            return []

        return [
            os.path.join(docs_dir, f)
            for f in os.listdir(docs_dir)
            if f.endswith((".pdf", ".tiff", ".tif", ".png", ".jpg"))
        ]


def _validate_result(result: dict) -> None:
    """Validate result against AgentExecutionResult contract."""
    AgentExecutionResult(**result)


# Module-level singleton — backend imports this
agent_executor = AgentExecutor()
