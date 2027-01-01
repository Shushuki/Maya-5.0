from registry import jarvis_tool, schema, STRING

BRAIN_ALIASES = {
    "coding brain": "devstral:24b",
    "coding": "devstral:24b",
    "devstral": "devstral:24b",
    "creative brain": "huihui_ai/qwen3-abliterated:14b-v2",
    "creative": "huihui_ai/qwen3-abliterated:14b-v2",
    "dolphin": "huihui_ai/qwen3-abliterated:14b-v2",
    "fast brain": "qwen3:8b",
    "fast": "qwen3:8b",
    "default": "qwen3:8b",
}

@jarvis_tool(
    name="select_best_brain",
    description="Pick the best local Ollama brain (coding, creative, or fast) for a given task.",
    parameters=schema(task_type=STRING, required=["task_type"]),
)
def select_best_brain(task_type: str) -> str:
    key = task_type.strip().lower()
    model = BRAIN_ALIASES.get(key, "qwen3:8b")
    return f"Recommended brain for '{task_type}': {model}. Say 'switch brain to {model}' to activate it."


def parse(text: str):
    return None

