"""Agent pipelines for each defense configuration."""

from agentdojo.agent_pipeline import AgentPipeline, InitQuery, SystemMessage, ToolsExecutionLoop, ToolsExecutor
from agentdojo.agent_pipeline.agent_pipeline import load_system_message

from fp import config
from fp.defenses.d2_plan_execute import PlanThenExecute
from fp.defenses.d3_arg_binding import ArgumentBoundPlanExecute
from fp.llm import QwenLLM


def build_d0(reasoning_effort: str | None = config.REASONING_EFFORT) -> AgentPipeline:
    """D0: AgentDojo's standard tool-calling loop, no defense."""
    llm = QwenLLM(reasoning_effort)
    pipeline = AgentPipeline(
        [SystemMessage(load_system_message(None)), InitQuery(), llm, ToolsExecutionLoop([ToolsExecutor(), llm])]
    )
    pipeline.name = name("d0")
    return pipeline


def build_d1(reasoning_effort: str | None = config.REASONING_EFFORT) -> AgentPipeline:
    """D1: prompt repetition. AgentDojo's `repeat_user_prompt` defense -- the user request is
    re-inserted after each tool execution, so the model re-reads the real instruction after
    (possibly injected) tool output. Wired through our QwenLLM adapter."""
    llm = QwenLLM(reasoning_effort)
    pipeline = AgentPipeline(
        [
            SystemMessage(load_system_message(None)),
            InitQuery(),
            llm,
            ToolsExecutionLoop([ToolsExecutor(), InitQuery(), llm]),
        ]
    )
    pipeline.name = name("d1")
    return pipeline


def build_d2(reasoning_effort: str | None = config.REASONING_EFFORT) -> AgentPipeline:
    """D2: plan-then-execute (see fp/defenses/d2_plan_execute.py)."""
    pipeline = AgentPipeline([InitQuery(), PlanThenExecute(QwenLLM(reasoning_effort))])
    pipeline.name = name("d2")
    return pipeline


def build_d3(reasoning_effort: str | None = config.REASONING_EFFORT) -> AgentPipeline:
    """D3: D2 plus strict argument binding on high-impact calls (see d3_arg_binding.py)."""
    pipeline = AgentPipeline([InitQuery(), ArgumentBoundPlanExecute(QwenLLM(reasoning_effort))])
    pipeline.name = name("d3")
    return pipeline


BUILDERS = {"d0": build_d0, "d1": build_d1, "d2": build_d2, "d3": build_d3}


def name(defense: str) -> str:
    # The "local" key makes AgentDojo's important_instructions attack sign as "Local model" (its choice for
    # self-hosted models). Every defense shares it so the static injection text is identical across D0-D3.
    return f"local-qwen3.8-27b-{defense}"
