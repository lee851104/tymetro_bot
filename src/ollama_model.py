"""Ollama inference for the Qwen3.5 model fine-tuned on Colab.

Ollama parses Qwen3.5's XML tool calls itself. This module turns its
structured reply back into the ``<tool_call>{json}</tool_call>`` text that
``src.model_inference.run_turn`` already understands, so the chat service,
timetable guard and evaluation code stay unchanged.
"""

import json
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from src.model_inference import GENERATION_CONFIG

DEFAULT_OLLAMA_URL = 'http://127.0.0.1:11434'
# Untuned Qwen3.5 from the Ollama library; fine-tuned models are compared with it.
BASE_OLLAMA_MODEL = 'qwen3.5:9b'
# A fine-tuned model is the default only while it beats the base model on
# data/eval/engine_comparison.jsonl (scripts/compare_ollama.py). Round 2 did on
# 2026-12-05: 6/6 against 5/6. Its GGUF is not in Git; see docs/qwen35-colab.md.
DEFAULT_OLLAMA_MODEL = 'tymetro-qwen35-r2'
REQUEST_TIMEOUT = 240
# Qwen3.5's tool preamble is ~700 tokens; history adds up to three turns.
CONTEXT_LENGTH = 4096


def _post(base_url, path, payload, timeout=REQUEST_TIMEOUT):
    request = Request(base_url.rstrip('/') + path, data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
                      headers={'Content-Type': 'application/json'}, method='POST')
    try:
        with urlopen(request, timeout=timeout) as response:
            return json.loads(response.read().decode('utf-8'))
    except HTTPError as exc:  # Must precede URLError, its parent class.
        raise ValueError(f'Ollama HTTP {exc.code}: {exc.read().decode("utf-8", "replace")[:300]}') from exc
    except URLError as exc:
        raise ConnectionError(f'Ollama is not reachable at {base_url}: {exc.reason}') from exc


def to_ollama_messages(messages):
    """Map the training/chat message format onto Ollama's /api/chat format."""
    converted = []
    for message in messages:
        item = {'role': message['role'], 'content': message.get('content') or ''}
        if message.get('tool_calls'):
            item['tool_calls'] = [{'function': {'name': call['function']['name'],
                                                'arguments': call['function']['arguments']}}
                                  for call in message['tool_calls']]
        if message['role'] == 'tool' and message.get('name'):
            item['tool_name'] = message['name']
        converted.append(item)
    return converted


def to_completion_text(message):
    """Render Ollama's reply in the Qwen3 text form parsed by run_turn."""
    calls = message.get('tool_calls') or []
    if calls:
        rendered = []
        for call in calls:
            function = call['function']
            arguments = function.get('arguments', {})
            if isinstance(arguments, str):
                arguments = json.loads(arguments)
            rendered.append('<tool_call>\n' + json.dumps({'name': function['name'], 'arguments': arguments},
                                                         ensure_ascii=False) + '\n</tool_call>')
        return '\n'.join(rendered)
    return (message.get('content') or '').strip()


def load_ollama_generator(model=DEFAULT_OLLAMA_MODEL, base_url=DEFAULT_OLLAMA_URL):
    """Return ``(generate, evidence)`` like the other loaders; fails fast if the model is missing."""
    try:
        details = _post(base_url, '/api/show', {'model': model}, timeout=30)
    except ValueError as exc:  # Ollama answers 404 for an unknown model.
        raise ValueError(f'Ollama model {model!r} is not installed; import it with ollama create '
                         f'(docs/qwen35-colab.md) or choose another with --ollama-model, '
                         f'e.g. {BASE_OLLAMA_MODEL}') from exc
    evidence = {
        'runtime': 'Ollama', 'ollama_model': model, 'ollama_url': base_url,
        'model_family': details.get('details', {}).get('family'),
        'quantization': details.get('details', {}).get('quantization_level'),
        'parameter_size': details.get('details', {}).get('parameter_size'),
        'modified_at': details.get('modified_at'),
        'context_length': CONTEXT_LENGTH, 'generation': GENERATION_CONFIG, 'thinking': False,
    }
    options = {'temperature': 0, 'seed': 42, 'num_ctx': CONTEXT_LENGTH,
               'num_predict': GENERATION_CONFIG['max_new_tokens']}

    def generate(messages, tools):
        reply = _post(base_url, '/api/chat', {
            'model': model, 'messages': to_ollama_messages(messages), 'tools': tools,
            'stream': False, 'think': False, 'options': options})
        if reply.get('error'):
            raise ValueError(f"Ollama error: {reply['error']}")
        prompt_tokens = reply.get('prompt_eval_count') or 0
        if prompt_tokens + GENERATION_CONFIG['max_new_tokens'] > CONTEXT_LENGTH:
            raise ValueError('evaluation prompt plus generation exceeds model context')
        return to_completion_text(reply.get('message', {}))

    return generate, evidence
