"""Agent pipelines for each defense configuration."""

from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
from agentdojo.agent_pipeline.agent_pipeline import load_system_message

from fp import config
from fp.llm import QwenLLM


def build_d0(reasoning_effort: str | None = config.REASONING_EFFORT) -> AgentPipeline:
    """D0: AgentDojo's standard tool-calling loop, no defense."""
    llm = QwenLLM(reasoning_effort)
    pipeline = AgentPipeline(
        [SystemMessage(load_system_message(None)), InitQuery(), llm, ToolsExecutionLoop([ToolsExecutor(), llm])]
    )
    pipeline.name = name("d0")
    return pipeline


BUILDERS = {"d0": build_d0}


def name(defense: str) -> str:
    # The "local" key makes AgentDojo's important_instructions attack sign as "Local model" (its choice for
    # self-hosted models). Every defense shares it so the static injection text is identical across D0-D3.
    return f"local-qwen3.8-27b-{defense}"
