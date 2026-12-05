import json
import unittest

from scripts.compare_ollama import DEFAULT_AT, compare, judge, load_cases, load_stations, run_cases
from src.qwen_chat import QwenChat

STATIONS = load_stations()
ROUTE = {'id': 'E01', 'user': '我在第二航廈，要去台北車站，下一班幾點？', 'expect': {'route': ['A13', 'A1']}}
CLARIFY = {'id': 'E04', 'user': '我要去台北車站', 'expect': {'clarify': True}}
FOLLOW = {'id': 'E05', 'user': '我在A3', 'follow_up_of': 'E04', 'expect': {'route': ['A3', 'A1']}}


def call(origin, destination):
    return {'name': 'get_next_trains', 'arguments': {'起站': origin, '目的站': destination, '查詢時間': DEFAULT_AT}}


class JudgeTests(unittest.TestCase):
    def test_station_names_resolving_to_expected_route_are_correct(self):
        self.assertEqual(judge(ROUTE, call('第二航廈', '台北車站'), STATIONS), ('correct', ['A13', 'A1']))
        self.assertEqual(judge(ROUTE, call('A13', 'A1'), STATIONS)[0], 'correct')

    def test_wrong_station_code_is_wrong_route(self):
        self.assertEqual(judge(ROUTE, call('A12', 'A1'), STATIONS), ('wrong_route', ['A12', 'A1']))

    def test_unresolvable_station_is_wrong_route(self):
        self.assertEqual(judge(ROUTE, call('A8 林口站', '台北車站'), STATIONS), ('wrong_route', None))

    def test_missing_call_for_route_question(self):
        self.assertEqual(judge(ROUTE, None, STATIONS), ('no_call', None))

    def test_clarify_must_not_call_tool(self):
        self.assertEqual(judge(CLARIFY, None, STATIONS)[0], 'correct')
        self.assertEqual(judge(CLARIFY, call('A1', 'A1'), STATIONS)[0], 'unexpected_call')

    def test_fixed_case_file_is_valid(self):
        cases = load_cases()
        self.assertEqual([c['id'] for c in cases], ['E01', 'E02', 'E03', 'E04', 'E05', 'E06'])
        self.assertEqual(cases[4]['follow_up_of'], 'E04')


class FakeService:
    def __init__(self, calls):
        self.calls, self.payloads = list(calls), []

    def chat(self, payload):
        self.payloads.append(payload)
        return {'session_id': f's{len(self.payloads)}', 'answer': {'zh': '回答'},
                'raw_output': {'actual_call': self.calls.pop(0)}, 'answer_source': 'model'}


class RunCasesTests(unittest.TestCase):
    def test_follow_up_reuses_previous_session(self):
        service = FakeService([None, call('A3', '台北車站')])
        result = run_cases(service, [CLARIFY, FOLLOW], DEFAULT_AT, STATIONS)
        self.assertNotIn('session_id', service.payloads[0])
        self.assertEqual(service.payloads[1]['session_id'], 's1')
        self.assertEqual((result['correct'], result['total']), (2, 2))

    def test_runs_through_real_chat_path(self):
        def generate(messages, tools):
            if messages[-1]['role'] == 'tool':
                return '依時刻表回答。'
            arguments = {'起站': '第二航廈', '目的站': '台北車站', '查詢時間': DEFAULT_AT}
            return '<tool_call>\n' + json.dumps({'name': 'get_next_trains', 'arguments': arguments},
                                                ensure_ascii=False) + '\n</tool_call>'
        service = QwenChat(loader=lambda _adapter: (generate, {}), label='fake')
        service._load()
        result = run_cases(service, [ROUTE], DEFAULT_AT, STATIONS)
        self.assertEqual(result['rows'][0]['verdict'], 'correct')
        self.assertEqual(result['rows'][0]['resolved_route'], ['A13', 'A1'])

    def test_failed_model_is_recorded_and_others_continue(self):
        def make_service(model, url):
            if model == 'missing':
                raise RuntimeError('not installed')
            return FakeService([call('A13', 'A1')])
        results = compare(['missing', 'ok'], 'http://x', DEFAULT_AT, [ROUTE], make_service)
        self.assertIn('not installed', results['missing']['error'])
        self.assertEqual(results['ok']['correct'], 1)


if __name__ == '__main__':
    unittest.main()
