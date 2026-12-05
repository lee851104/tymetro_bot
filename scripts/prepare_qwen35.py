"""Turn-level SFT samples for Qwen3.5 (non-thinking mode).

Qwen3.5's chat template renders an assistant turn differently depending on
whether it comes after the latest user message: only those turns get the empty
``<think>\\n\\n</think>\\n\\n`` block. A whole multi-turn conversation therefore
is not a prefix of itself, and per-span masking over one rendering would train
earlier turns in a format the model never sees at inference.

Instead, every assistant turn becomes its own sample: the conversation up to
that turn, rendered exactly as inference renders it (``enable_thinking=False``),
with loss only on that final assistant turn. Used by the Colab notebook and
checked locally by ``--check``.
"""

import argparse
import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_ID = 'unsloth/Qwen3.5-9B'
MAX_LENGTH = 2048


def load_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding='utf-8').splitlines() if line.strip()]


def turn_samples(rows):
    """One sample per assistant message, keeping only the history before it."""
    samples = []
    for row in rows:
        for index, message in enumerate(row['messages']):
            if message['role'] == 'assistant':
                samples.append({'id': f"{row['id']}#{index}", 'source_id': row['id'],
                                'messages': row['messages'][:index + 1], 'tools': row['tools']})
    return samples


def render(tokenizer, messages, tools, generation_prompt):
    return tokenizer.apply_chat_template(messages, tools=tools, tokenize=False,
                                         add_generation_prompt=generation_prompt, enable_thinking=False)


def encode_sample(tokenizer, sample, max_length=MAX_LENGTH):
    """Return input_ids/labels with loss only on the last assistant turn."""
    prompt = render(tokenizer, sample['messages'][:-1], sample['tools'], True)
    full = render(tokenizer, sample['messages'], sample['tools'], False)
    if not full.startswith(prompt):
        raise ValueError(f"{sample['id']}: inference prompt is not a prefix of the training text")
    target = full[len(prompt):]
    if not target.strip() or '<|im_end|>' not in target:
        raise ValueError(f"{sample['id']}: empty or unterminated assistant turn")
    if sample['messages'][-1].get('tool_calls') and '<tool_call>' not in target:
        raise ValueError(f"{sample['id']}: tool call missing from supervised text")
    prompt_ids = tokenizer(prompt, add_special_tokens=False)['input_ids']
    full_ids = tokenizer(full, add_special_tokens=False)['input_ids']
    if full_ids[:len(prompt_ids)] != prompt_ids:
        raise ValueError(f"{sample['id']}: tokenization splits the prompt/answer boundary")
    if len(full_ids) > max_length:
        raise ValueError(f"{sample['id']}: {len(full_ids)} tokens exceeds {max_length}")
    labels = [-100] * len(prompt_ids) + full_ids[len(prompt_ids):]
    return {'input_ids': full_ids, 'attention_mask': [1] * len(full_ids), 'labels': labels}


def build(tokenizer, data_dir=ROOT / 'data/training', max_length=MAX_LENGTH):
    """Encode train/val; raises on any template or masking problem."""
    out, report = {}, {}
    for split in ('train', 'val'):
        rows = load_jsonl(Path(data_dir) / f'{split}.jsonl')
        samples = turn_samples(rows)
        encoded = [encode_sample(tokenizer, sample, max_length) for sample in samples]
        lengths = [len(item['input_ids']) for item in encoded]
        supervised = [sum(label != -100 for label in item['labels']) for item in encoded]
        out[split] = (samples, encoded)
        report[split] = {'conversations': len(rows), 'samples': len(samples),
                         'tool_call_samples': sum(bool(s['messages'][-1].get('tool_calls')) for s in samples),
                         'max_tokens': max(lengths), 'median_tokens': statistics.median(lengths),
                         'supervised_tokens': sum(supervised)}
    return out, report


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--check', action='store_true', help='encode everything and print a report')
    parser.add_argument('--model', default=MODEL_ID)
    parser.add_argument('--show', type=int, default=1, help='print this many decoded samples')
    args = parser.parse_args()
    from transformers import AutoTokenizer
    tokenizer = AutoTokenizer.from_pretrained(args.model)
    out, report = build(tokenizer)
    print(json.dumps(report, ensure_ascii=False, indent=2))
    samples, encoded = out['train']
    shown = [i for i, s in enumerate(samples) if s['messages'][-1].get('tool_calls')][:args.show]
    for i in shown:
        item = encoded[i]
        print(f"\n=== {samples[i]['id']} (full text) ===\n{tokenizer.decode(item['input_ids'])}")
        kept = [t for t in item['labels'] if t != -100]
        print(f"=== supervised part ===\n{tokenizer.decode(kept)}")


if __name__ == '__main__':
    main()
