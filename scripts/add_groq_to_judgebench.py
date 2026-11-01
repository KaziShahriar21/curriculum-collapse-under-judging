"""
Adds Groq support to the official JudgeBench code (github.com/ScalerLab/JudgeBench),
so gpt-oss-20b / gpt-oss-120b can be run with the paper's own judges and scoring.

Usage (from inside the cloned JudgeBench folder):
    python add_groq_to_judgebench.py
Then call any model as  --judge_model groq/<groq-model-id>
    e.g. --judge_model groq/openai/gpt-oss-20b

Only utils/models.py is changed; prompts, judges and metrics stay exactly as published.
"""
import pathlib, sys

path = pathlib.Path("utils/models.py")
if not path.exists():
    sys.exit("Run this from inside the JudgeBench folder (utils/models.py not found).")
src = path.read_text()
if "class GroqAPI" in src:
    sys.exit("Groq support already added.")

groq_class = '''

class GroqAPI(ChatAPI):
    """Groq's OpenAI-compatible endpoint. Model names are passed as groq/<model-id>."""

    def __init__(self, model: str):
        self.model = model[len("groq/"):]
        self.client = openai.AsyncClient(
            api_key=os.environ.get("GROQ_API_KEY"),
            base_url="https://api.groq.com/openai/v1",
        )
        # Optional: GROQ_REASONING_EFFORT=low|medium|high for gpt-oss models.
        self.reasoning_effort = os.environ.get("GROQ_REASONING_EFFORT")
        # gpt-oss reasons before answering; 4096 tokens can be used up by reasoning.
        # On Groq's free tier, max_tokens counts against the 8,000 tokens-per-minute limit,
        # so the Stage 1 smoke test sets GROQ_MAX_TOKENS=4096.
        self.min_max_tokens = int(os.environ.get("GROQ_MAX_TOKENS", "8192"))

    # Free-tier rate limits return HTTP 429; back off for longer than the other APIs do.
    # A 413 "Request too large" means this one request exceeds the per-minute token limit:
    # retrying cannot help, so give up at once (lower GROQ_MAX_TOKENS instead).
    @backoff.on_exception(backoff.expo, (openai.OpenAIError), max_tries=12, max_value=120,
                          giveup=lambda e: getattr(e, "status_code", None) == 413)
    async def chat(self, messages: List[Dict[str, str]], **kwargs) -> str:
        if "max_tokens" in kwargs:
            kwargs["max_tokens"] = max(kwargs["max_tokens"], self.min_max_tokens)
        extra = {"reasoning_effort": self.reasoning_effort} if self.reasoning_effort else {}
        response = await self.client.chat.completions.create(
            model=self.model,
            messages=messages,
            **kwargs,
            **extra,
        )
        content = response.choices[0].message.content
        return content if content is not None else ""
'''

anchor = "\n\ndef get_chat_api_from_model(model: str) -> ChatAPI:\n"
route = '    if model.startswith("groq/"):\n        return GroqAPI(model)\n'
if anchor not in src:
    sys.exit("Unexpected utils/models.py layout; add GroqAPI by hand.")
src = src.replace(anchor, groq_class + anchor + route, 1)
path.write_text(src)
print("Done: Groq support added to utils/models.py")
