# Reader test for the version 2 design

Test scripts, not part of the product. Made on 26 December 2026 on a 2-core CPU with Ollama.

- `spike.py`: runs a second reader (`text` = Granite 4 Micro, `vision` = Qwen3-VL 2B) and saves its answers
- `score.py`: compares it with version 1's model
- `attack.py`: tries the planted text on all readers
- `rule.py`: counts how many values the stricter rule sends to a person
- `text.json`, `vision.json`: the saved answers

`score.py` and `rule.py` need no model. Run them from this folder with the project root in `PYTHONPATH`.
