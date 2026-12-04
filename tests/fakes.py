"""A scripted model with mini-swe-agent's LitellmModel interface, for no-cost tests of the agent loop."""

import json
import time

from minisweagent.models.utils.actions_toolcall import format_toolcall_observation_messages

OBS = "<returncode>{{output.returncode}}</returncode>\n<output>\n{{output.output}}</output>"
SUBMIT = "echo COMPLETE_TASK_AND_SUBMIT_FINAL_OUTPUT && cat patch.txt"


class ScriptedModel:
    """Response k is script[k], where k counts the assistant messages already in the conversation.
    That makes the model a pure function of the messages, so a restored run gets the same next response."""

    def __init__(self, script: list[list[str]], cost: float = 0.01):
        self.script = script
        self.cost = cost
        self.config = type("Config", (), {"model_name": "scripted"})()

    def query(self, messages, **kwargs):
        k = sum(1 for m in messages if m.get("role") == "assistant")
        commands = self.script[min(k, len(self.script) - 1)]
        calls = [{"id": f"call_{k}_{i}", "type": "function",
                  "function": {"name": "bash", "arguments": json.dumps({"command": c})}} for i, c in enumerate(commands)]
        return {
            "role": "assistant", "content": f"step {k}", "tool_calls": calls,
            "extra": {
                "actions": [{"command": c, "tool_call_id": f"call_{k}_{i}"} for i, c in enumerate(commands)],
                "cost": self.cost, "timestamp": time.time(),
                "response": {"usage": {"prompt_tokens": 100, "completion_tokens": 10,
                                       "prompt_tokens_details": {"cached_tokens": 50}}},
            },
        }

    def format_message(self, **kwargs):
        return kwargs

    def format_observation_messages(self, message, outputs, template_vars=None):
        return format_toolcall_observation_messages(
            actions=message.get("extra", {}).get("actions", []), outputs=outputs,
            observation_template=OBS, template_vars=template_vars)

    def _prepare_messages_for_api(self, messages):
        return [{k: v for k, v in m.items() if k != "extra"} for m in messages]

    def get_template_vars(self, **kwargs):
        return {}

    def serialize(self):
        return {}


AGENT_KWARGS = {"system_template": "sys", "instance_template": "Task: {{task}}", "step_limit": 20, "cost_limit": 5.0}


def strip_volatile(messages):
    """Messages without timestamps, for comparing two runs."""
    out = []
    for m in messages:
        m = json.loads(json.dumps(m))
        extra = m.get("extra") or {}
        extra.pop("timestamp", None)
        out.append(m)
    return out
