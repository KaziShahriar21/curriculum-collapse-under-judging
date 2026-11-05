"""
Adds DeepInfra support to the official JudgeBench code (github.com/ScalerLab/JudgeBench),
so our models can be run with the paper's own judges and scoring. Works whether or not
Groq support was added before (it adds a second class next to it).

Usage (from inside the cloned JudgeBench folder):
    python /f/curriculum-collapse-under-judging/scripts/add_deepinfra_to_judgebench.py
Then call any model as  --judge_model deepinfra/<model-id>
    e.g. --judge_model deepinfra/openai/gpt-oss-20b

The key is read from the environment variable LLM_API_KEY (export it in the same window).
gpt-oss models get reasoning_effort=medium, the same setting as our loop (topic_c/config.py);
override with DEEPINFRA_REASONING_EFFORT. Only utils/models.py is changed; prompts, judges
and metrics stay exactly as published.
"""
import pathlib, sys

path = pathlib.Path("utils/models.py")
if not path.exists():
    sys.exit("Run this from inside the JudgeBench folder (utils/models.py not found).")
src = path.read_text(encoding="utf-8")
if "class DeepInfraAPI" in src:
    sys.exit("DeepInfra support already added.")

cls = '''

class DeepInfraAPI(ChatAPI):
    """DeepInfra's OpenAI-compatible endpoint. Model names are passed as deepinfra/<model-id>."""

    def __init__(self, model: str):
        self.model = model[len("deepinfra/"):]
        self.client = openai.AsyncClient(
            api_key=os.environ.get("LLM_API_KEY"),
            base_url="https://api.deepinfra.com/v1/openai",
        )
        effort = os.environ.get("DEEPINFRA_REASONING_EFFORT", "medium")
        self.extra = {"reasoning_effort": effort} if "gpt-oss" in self.model and effort else {}
        # gpt-oss reasons before answering; JudgeBench's 4096 can be used up by reasoning.
        # 16384 is DeepInfra's maximum.
        self.min_max_tokens = int(os.environ.get("DEEPINFRA_MAX_TOKENS", "8192"))

    @backoff.on_exception(backoff.expo, (openai.OpenAIError), max_tries=8, max_value=60,
                          giveup=lambda e: getattr(e, "status_code", None) in (400, 401, 402, 403, 404))
    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        if "max_tokens" in kwargs:
            kwargs["max_tokens"] = min(16384, max(kwargs["max_tokens"], self.min_max_tokens))
        response = await self.client.chat.completions.create(
            model=self.model, messages=messages, **kwargs, **self.extra)
        content = response.choices[0].message.content
        return content if content is not None else ""
'''

anchor = "\n\ndef get_chat_api_from_model(model: str) -> ChatAPI:\n"
route = '    if model.startswith("deepinfra/"):\n        return DeepInfraAPI(model)\n'
if anchor not in src:
    sys.exit("Unexpected utils/models.py layout; add DeepInfraAPI by hand.")
src = src.replace(anchor, cls + anchor + route, 1)
path.write_text(src, encoding="utf-8")
print("Done: DeepInfra support added to utils/models.py")
