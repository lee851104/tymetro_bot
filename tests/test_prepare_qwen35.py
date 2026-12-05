"""Turn-level masking for Qwen3.5; the real tokenizer is checked with --check."""

import unittest

from scripts.prepare_qwen35 import ROOT, encode_sample, load_jsonl, turn_samples


class CharTokenizer:
    """Mimics Qwen3.5's think-block rule: only turns after the last user query get it."""

    def apply_chat_template(self, messages, tools, tokenize, add_generation_prompt, enable_thinking):
        last_user = max(i for i, m in enumerate(messages) if m['role'] == 'user')
        text = ''
        for i, m in enumerate(messages):
            body = m.get('content') or ''
            if m.get('tool_calls'):
                body += '<tool_call>' + m['tool_calls'][0]['function']['name'] + '</tool_call>'
            think = '<think></think>' if m['role'] == 'assistant' and i > last_user else ''
            text += f"<|im_start|>{m['role']}\n{think}{body}<|im_end|>\n"
        if add_generation_prompt:
            text += '<|im_start|>assistant\n<think></think>'
        return text

    def __call__(self, text, add_special_tokens):
        return {'input_ids': [ord(c) for c in text]}


class PrepareQwen35Tests(unittest.TestCase):
    def setUp(self):
        self.rows = load_jsonl(ROOT / 'data/training/train.jsonl')

    def test_every_assistant_turn_becomes_one_sample_ending_on_it(self):
        samples = turn_samples(self.rows)
        expected = sum(m['role'] == 'assistant' for r in self.rows for m in r['messages'])
        self.assertEqual(len(samples), expected)
        self.assertTrue(all(s['messages'][-1]['role'] == 'assistant' for s in samples))
        self.assertEqual(len({s['id'] for s in samples}), len(samples))

    def test_loss_covers_only_the_final_assistant_turn(self):
        tokenizer = CharTokenizer()
        sample = next(s for s in turn_samples(self.rows) if s['messages'][-1].get('tool_calls')
                      and any(m['role'] == 'assistant' for m in s['messages'][:-1]))
        item = encode_sample(tokenizer, sample, max_length=100000)
        supervised = ''.join(chr(t) for t in item['labels'] if t != -100)
        self.assertTrue(supervised.startswith('<tool_call>get_next_trains'))
        self.assertTrue(supervised.endswith('<|im_end|>\n'))
        earlier = next(m['content'] for m in sample['messages'][:-1] if m['role'] == 'assistant')
        self.assertNotIn(earlier, supervised)

    def test_sample_longer_than_limit_is_rejected(self):
        with self.assertRaisesRegex(ValueError, 'exceeds'):
            encode_sample(CharTokenizer(), turn_samples(self.rows)[0], max_length=10)


if __name__ == '__main__':
    unittest.main()
