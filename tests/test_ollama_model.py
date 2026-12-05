"""Ollama adapter contract; the live model is checked manually, not in CI."""

import io
import json
import unittest
from unittest import mock
from urllib.error import HTTPError, URLError

from src import ollama_model
from src.model_inference import parse_call, run_turn


class FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False


def fake_urlopen(replies, seen):
    def urlopen(request, timeout):
        seen.append((request.full_url, json.loads(request.data)))
        reply = replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return FakeResponse(json.dumps(reply).encode())
    return urlopen


SHOW = {'details': {'family': 'qwen35', 'quantization_level': 'Q4_K_M', 'parameter_size': '9.0B'}}
CALL = {'message': {'role': 'assistant', 'content': '', 'tool_calls': [
    {'function': {'name': 'get_next_trains',
                  'arguments': {'起站': 'A8', '目的站': 'A13', '查詢時間': '2026-09-21T10:00:00+08:00'}}}]},
    'prompt_eval_count': 600}
ANSWER = {'message': {'role': 'assistant', 'content': ' 10:07 直達車。 '}, 'prompt_eval_count': 800}


class OllamaModelTests(unittest.TestCase):
    def load(self, replies, seen):
        with mock.patch.object(ollama_model, 'urlopen', fake_urlopen([SHOW], seen)):
            generate, evidence = ollama_model.load_ollama_generator('m')
        patcher = mock.patch.object(ollama_model, 'urlopen', fake_urlopen(replies, seen))
        patcher.start()
        self.addCleanup(patcher.stop)
        return generate, evidence

    def test_default_model_is_round2_finetune(self):
        seen = []
        with mock.patch.object(ollama_model, 'urlopen', fake_urlopen([SHOW], seen)):
            ollama_model.load_ollama_generator()
        self.assertEqual(seen[0][1]['model'], 'tymetro-qwen35-r2')
        self.assertEqual(ollama_model.BASE_OLLAMA_MODEL, 'qwen3.5:9b')

    def test_structured_tool_call_round_trips_through_run_turn(self):
        seen = []
        generate, evidence = self.load([CALL, ANSWER], seen)
        self.assertEqual(evidence['quantization'], 'Q4_K_M')
        messages = [{'role': 'system', 'content': 's'}, {'role': 'user', 'content': 'A8 到 A13'}]
        record = run_turn(generate, messages, [{'type': 'function', 'function': {'name': 'get_next_trains'}}])
        self.assertIsNone(record.get('tool_error'))
        self.assertEqual(record['actual_call']['arguments']['目的站'], 'A13')
        self.assertEqual(record['final_output'], '10:07 直達車。')
        follow = seen[-1][1]
        self.assertFalse(follow['think'])
        self.assertEqual(follow['options']['temperature'], 0)
        self.assertEqual(follow['messages'][-2]['tool_calls'][0]['function']['name'], 'get_next_trains')
        self.assertEqual(follow['messages'][-1]['role'], 'tool')
        self.assertEqual(follow['messages'][-1]['tool_name'], 'get_next_trains')

    def test_completion_text_is_parseable_and_string_arguments_are_decoded(self):
        text = ollama_model.to_completion_text({'tool_calls': [
            {'function': {'name': 'get_next_trains', 'arguments': '{"起站": "A1"}'}}]})
        self.assertEqual(parse_call(text), {'name': 'get_next_trains', 'arguments': {'起站': 'A1'}})

    def test_context_overflow_is_reported_like_local_inference(self):
        generate, _ = self.load([{**ANSWER, 'prompt_eval_count': 4000}], [])
        with self.assertRaisesRegex(ValueError, 'exceeds model context'):
            generate([{'role': 'user', 'content': 'x'}], [])

    def test_missing_model_and_unreachable_server_fail_at_load(self):
        missing = HTTPError('u', 404, 'nf', {}, io.BytesIO(b'{"error":"model not found"}'))
        with mock.patch.object(ollama_model, 'urlopen', fake_urlopen([missing], [])):
            with self.assertRaisesRegex(ValueError, "not installed.*--ollama-model, e.g. qwen3.5:9b"):
                ollama_model.load_ollama_generator('nope')
        with mock.patch.object(ollama_model, 'urlopen', fake_urlopen([URLError('refused')], [])):
            with self.assertRaises(ConnectionError):
                ollama_model.load_ollama_generator('m')


if __name__ == '__main__':
    unittest.main()
