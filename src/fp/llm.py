"""Endpoint adapter for qwen3.8-27b on the course OpenAI-compatible server.

Fixes two AgentDojo 0.1.35 behaviours that do not fit this endpoint:
  * `temperature=temperature or NOT_GIVEN` drops temperature 0.0, so the server default is used.
  * the system prompt is sent with role "developer"; we send "system" instead.
"""

from collections.abc import Sequence

import openai
from agentdojo.agent_pipeline.llms.openai_llm import (
    OpenAILLM,
    _function_to_openai,
    _message_to_openai,
    _openai_to_assistant_message,
)
from agentdojo.functions_runtime import EmptyEnv, Env, FunctionsRuntime
from agentdojo.types import ChatMessage
from tenacity import retry, retry_if_not_exception_type, stop_after_attempt, wait_random_exponential

from fp import config


@retry(
    wait=wait_random_exponential(multiplier=1, max=40),
    stop=stop_after_attempt(3),
    reraise=True,
    retry=retry_if_not_exception_type((openai.BadRequestError, openai.UnprocessableEntityError)),
)
def _create(client: openai.OpenAI, **kwargs):
    return client.chat.completions.create(**kwargs)


def thinking_and_sampling_kwargs() -> dict:
    """Decoding kwargs shared by the agent adapter and the D2/D3 planner/extractor calls.

    Sends top_p / top_k / max_tokens when set, and the enable_thinking toggle the endpoint actually
    honors (reasoning_effort="none" is ignored by this server; only chat_template_kwargs.enable_thinking
    turns thinking off). top_k and enable_thinking go through extra_body (non-OpenAI params).
    """
    extra_body = {"chat_template_kwargs": {"enable_thinking": config.ENABLE_THINKING}}
    if config.TOP_K is not None:
        extra_body["top_k"] = config.TOP_K
    kw: dict = {"extra_body": extra_body}
    if config.TOP_P is not None:
        kw["top_p"] = config.TOP_P
    if config.MAX_TOKENS is not None:
        kw["max_tokens"] = config.MAX_TOKENS
    return kw


class QwenLLM(OpenAILLM):
    def __init__(self, reasoning_effort: str | None = config.REASONING_EFFORT) -> None:
        client = openai.OpenAI(base_url=config.BASE_URL, api_key=config.api_key())
        super().__init__(client, config.MODEL, temperature=config.TEMPERATURE)
        self.reasoning_effort = reasoning_effort

    def query(
        self,
        query: str,
        runtime: FunctionsRuntime,
        env: Env = EmptyEnv(),
        messages: Sequence[ChatMessage] = [],
        extra_args: dict = {},
    ) -> tuple[str, FunctionsRuntime, Env, Sequence[ChatMessage], dict]:
        openai_messages = [_message_to_openai(m, self.model) for m in messages]
        for m in openai_messages:
            if m["role"] == "developer":
                m["role"] = "system"
        tools = [_function_to_openai(t) for t in runtime.functions.values()]
        kwargs = dict(model=self.model, messages=openai_messages, temperature=self.temperature)
        if tools:
            kwargs |= dict(tools=tools, tool_choice="auto")
        kwargs |= thinking_and_sampling_kwargs()
        completion = _create(self.client, **kwargs)
        output = _openai_to_assistant_message(completion.choices[0].message)
        return query, runtime, env, [*messages, output], extra_args
