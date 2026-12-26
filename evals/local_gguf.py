"""Runs a GGUF model file on the CPU, for measuring without a GPU. Needs: pip install llama-cpp-python"""

import json
from typing import Any


class LocalGguf:
    def __init__(self, path: str, name: str) -> None:
        from llama_cpp import Llama

        self.name = name
        self._llm = Llama(path, n_ctx=4096, n_threads=2, seed=1, verbose=False)

    def chat(self, system: str, user: str, schema: dict[str, Any]) -> tuple[str, int, int]:
        r: Any = self._llm.create_chat_completion(
            messages=[{"role": "system", "content": system}, {"role": "user", "content": user + "\n/no_think"}],
            temperature=0.0,
            max_tokens=700,
            response_format={"type": "json_object", "schema": json.loads(json.dumps(schema))},
        )
        return r["choices"][0]["message"]["content"], r["usage"]["prompt_tokens"], r["usage"]["completion_tokens"]
