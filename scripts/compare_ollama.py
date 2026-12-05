"""Compare Ollama models on the fixed engine comparison set.

Each question goes through the same path as the web assistant (QwenChat with
the Ollama backend, including the timetable guard). Judging looks only at the
model's own tool call, resolved to stations, so guard limitations are not
counted against the model. Answers are kept verbatim for manual review.
"""

import argparse
import json
import logging
from datetime import datetime
from pathlib import Path

from src.ollama_model import (BASE_OLLAMA_MODEL, DEFAULT_OLLAMA_MODEL, DEFAULT_OLLAMA_URL,
                              load_ollama_generator)
from src.qwen_chat import QwenChat
from src.station_routes import resolve_station
from src.timetable import TAIPEI

PROJECT = Path(__file__).resolve().parents[1]
DEFAULT_CASES = PROJECT / 'data/eval/engine_comparison.jsonl'
DEFAULT_OUTPUT = PROJECT / 'outputs/eval'
# The untuned model against the current default (a fine-tuned one).
DEFAULT_MODELS = (BASE_OLLAMA_MODEL, DEFAULT_OLLAMA_MODEL)
# The timetable cache covers this date; it matches the 2026-12-05 web test.
DEFAULT_AT = '2026-09-21T10:00:00+08:00'
EXPECT_KINDS = {'route', 'clarify', 'no_tool'}


def load_cases(path=DEFAULT_CASES):
    cases, seen = [], set()
    for number, line in enumerate(Path(path).read_text(encoding='utf-8').splitlines(), 1):
        if not line.strip():
            continue
        case = json.loads(line)
        expect = case.get('expect', {})
        if len(expect) != 1 or set(expect) - EXPECT_KINDS:
            raise ValueError(f'line {number}: expect must be one of {sorted(EXPECT_KINDS)}')
        if case.get('follow_up_of') and case['follow_up_of'] not in seen:
            raise ValueError(f"line {number}: follow_up_of {case['follow_up_of']!r} is not an earlier case")
        seen.add(case['id'])
        cases.append(case)
    return cases


def load_stations():
    return json.loads((PROJECT / 'data/timetable/cache.json').read_text(encoding='utf-8'))['stations']


def resolve_route(arguments, stations):
    try:
        return [resolve_station(arguments['起站'], stations), resolve_station(arguments['目的站'], stations)]
    except (ValueError, KeyError, TypeError):
        return None


def judge(case, call, stations):
    """Return (verdict, resolved route). Only 'correct' counts."""
    expect = case['expect']
    if 'route' in expect:
        if call is None:
            return 'no_call', None
        route = resolve_route(call.get('arguments') or {}, stations)
        return ('correct' if route == list(expect['route']) else 'wrong_route'), route
    return ('correct' if call is None else 'unexpected_call'), None


def run_cases(service, cases, at, stations):
    rows, sessions = [], {}
    for case in cases:
        payload = {'message': case['user'], 'at': at}
        if case.get('follow_up_of') in sessions:
            payload['session_id'] = sessions[case['follow_up_of']]
        response = service.chat(payload)
        sessions[case['id']] = response.get('session_id')
        raw = response.get('raw_output') or {}
        call = raw.get('actual_call')
        verdict, route = judge(case, call, stations)
        rows.append({'id': case['id'], 'user': case['user'], 'expect': case['expect'],
                     'verdict': verdict, 'model_call': call, 'resolved_route': route,
                     'first_output': raw.get('first_output'), 'final_output': raw.get('final_output'),
                     'tool_error': raw.get('tool_error'), 'answer_source': response.get('answer_source'),
                     'shown_answer': (response.get('answer') or {}).get('zh'),
                     'elapsed_seconds': response.get('elapsed_seconds')})
    return {'correct': sum(r['verdict'] == 'correct' for r in rows), 'total': len(rows), 'rows': rows}


def ollama_service(model, url):
    service = QwenChat(loader=lambda _adapter: load_ollama_generator(model, url),
                       label=f'Qwen3.5 9B · Ollama ({model})')
    service._load()   # synchronous: the comparison needs the model before the first question
    if service.status != 'ready':
        raise RuntimeError(service.error)
    return service


def compare(models, url, at, cases, make_service=ollama_service):
    stations = load_stations()
    results = {}
    # One model at a time, so Ollama does not swap models between questions.
    for model in models:
        try:
            results[model] = run_cases(make_service(model, url), cases, at, stations)
        except Exception as exc:   # record and continue with the other models
            results[model] = {'error': str(exc) or type(exc).__name__}
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('--models', nargs='+', default=list(DEFAULT_MODELS))
    parser.add_argument('--ollama-url', default=DEFAULT_OLLAMA_URL)
    parser.add_argument('--at', default=DEFAULT_AT, help='query time with timezone')
    parser.add_argument('--cases', type=Path, default=DEFAULT_CASES)
    parser.add_argument('--output-dir', type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()
    # QwenChat logs a full traceback when a model fails to load; the summary
    # below already reports the error, so keep the console readable.
    logging.basicConfig(level=logging.CRITICAL)
    cases = load_cases(args.cases)
    results = compare(args.models, args.ollama_url, args.at, cases)
    args.output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(TAIPEI).strftime('%Y%m%d-%H%M%S')
    path = args.output_dir / f'engine_comparison_{stamp}.json'
    path.write_text(json.dumps({'generated_at': datetime.now(TAIPEI).isoformat(timespec='seconds'),
                                'query_time': args.at, 'cases': str(args.cases), 'models': results},
                               ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    for model, result in results.items():
        if 'error' in result:
            print(f'{model}: 失敗 {result["error"]}')
            continue
        marks = ' '.join(f"{r['id']}{'✓' if r['verdict'] == 'correct' else '✗'}" for r in result['rows'])
        print(f"{model}: 工具結果正確 {result['correct']}/{result['total']}  {marks}")
    print('結果檔：', path)


if __name__ == '__main__':
    main()
