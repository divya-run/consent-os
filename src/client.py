"""Ember API client.

Ember only. Model muse-ember-1.0, base URL https://api.meta.ai/v1,
OpenAI SDK, key passed explicitly from the MODEL_API_KEY env var.
No live call is made at import time. The client is only constructed
on the --live path.
"""
import json
import os
import urllib.request

BASE_URL = "https://api.meta.ai/v1"
EMBER_MODEL = "muse-ember-1.0"
DEFAULT_PROMPT_CACHE_KEY = "consent-os-playbook-v1"
DEFAULT_MAX_INPUT_TOKENS = 180000


def parse_usage(response, api="chat"):
    """Normalise the usage object from either API shape.

    Responses API: usage.input_tokens, usage.output_tokens,
    usage.input_tokens_details.cached_tokens,
    usage.output_tokens_details.reasoning_tokens.
    Chat Completions: usage.prompt_tokens, usage.completion_tokens,
    usage.prompt_tokens_details.cached_tokens.
    Returns a dict with input_tokens, output_tokens, cached_tokens,
    reasoning_tokens, all ints.
    """
    if response is None:
        return {"input_tokens": 0, "output_tokens": 0, "cached_tokens": 0, "reasoning_tokens": 0}
    usage = response.usage if hasattr(response, "usage") else response.get("usage", {})
    if usage is None:
        usage = {}
    if isinstance(usage, dict):
        get = usage.get
    else:
        get = lambda k, d=None: getattr(usage, k, d)  # noqa: E731
    if api == "responses":
        input_tokens = get("input_tokens", 0) or 0
        output_tokens = get("output_tokens", 0) or 0
        details_in = get("input_tokens_details") or {}
        details_out = get("output_tokens_details") or {}
        if isinstance(details_in, dict):
            cached = details_in.get("cached_tokens", 0) or 0
        else:
            cached = getattr(details_in, "cached_tokens", 0) or 0
        if isinstance(details_out, dict):
            reasoning = details_out.get("reasoning_tokens", 0) or 0
        else:
            reasoning = getattr(details_out, "reasoning_tokens", 0) or 0
    else:
        input_tokens = get("prompt_tokens", 0) or 0
        output_tokens = get("completion_tokens", 0) or 0
        details_in = get("prompt_tokens_details") or {}
        if isinstance(details_in, dict):
            cached = details_in.get("cached_tokens", 0) or 0
        else:
            cached = getattr(details_in, "cached_tokens", 0) or 0
        reasoning = 0
    return {
        "input_tokens": int(input_tokens),
        "output_tokens": int(output_tokens),
        "cached_tokens": int(cached),
        "reasoning_tokens": int(reasoning),
    }


def count_input_tokens(api_key, model, input_text, instructions=None):
    """Pre-flight token count via POST /v1/responses/input_tokens.

    Sends model and input, reads input_tokens from the result.
    No generation, no stored response. Raises ValueError on a
    400, which means the request would not validate.
    """
    body = {"model": model, "input": input_text}
    if instructions:
        body["instructions"] = instructions
    req = urllib.request.Request(
        f"{BASE_URL}/responses/input_tokens",
        data=json.dumps(body).encode("utf-8"),
        headers={
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=60) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return int(payload["input_tokens"])


class EmberClient:
    """Thin Ember client over the OpenAI SDK, Chat Completions path."""

    def __init__(self, api_key=None, model=None, prompt_cache_key=None, max_input_tokens=None):
        self.api_key = api_key or os.environ.get("MODEL_API_KEY")
        if not self.api_key:
            raise ValueError("MODEL_API_KEY is not set in the environment")
        self.model = model or os.environ.get("EMBER_MODEL", EMBER_MODEL)
        if self.model != EMBER_MODEL:
            raise ValueError(f"Consent OS is Ember only, expected {EMBER_MODEL}, got {self.model}")
        self.prompt_cache_key = prompt_cache_key or DEFAULT_PROMPT_CACHE_KEY
        self.max_input_tokens = int(
            max_input_tokens or os.environ.get("MAX_INPUT_TOKENS", DEFAULT_MAX_INPUT_TOKENS)
        )
        self._client = None

    def _sdk(self):
        if self._client is None:
            from openai import OpenAI

            self._client = OpenAI(base_url=BASE_URL, api_key=self.api_key, timeout=60.0, max_retries=1)
        return self._client

    def preflight(self, input_text, instructions=None):
        """Count tokens before generation. Raise if over the ceiling."""
        count = count_input_tokens(self.api_key, self.model, input_text, instructions)
        if count > self.max_input_tokens:
            raise ValueError(
                f"Input would be {count} tokens, over the {self.max_input_tokens} ceiling. "
                "Split or summarise the shard first."
            )
        return count

    def check_json(self, system_prompt, user_payload, schema, schema_name="worker_check"):
        """One structured worker check.

        Stable prompt first, variable payload last, so prefix caching
        can reuse the playbook and brief. Reasoning effort is minimal,
        output is schema-guaranteed JSON.
        """
        rendered = system_prompt + "\n\n" + user_payload
        self.preflight(rendered, instructions=system_prompt)
        response = self._sdk().chat.completions.create(
            model=self.model,
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_payload},
            ],
            reasoning_effort="minimal",
            max_tokens=1200,
            prompt_cache_key=self.prompt_cache_key,
            response_format={
                "type": "json_schema",
                "json_schema": {"name": schema_name, "schema": schema, "strict": True},
            },
        )
        text = response.choices[0].message.content or ""
        usage = parse_usage(response, api="chat")
        return text, usage
