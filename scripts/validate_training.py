"""Validate the exact SFT partitions, source hashes, and tool conversations."""

import hashlib
import json
import unicodedata
from pathlib import Path

from scripts.validate_data import load_jsonl
from src.bot_tools import TOOL_SCHEMA
from src.station_routes import resolve_station


ROOT = Path(__file__).resolve().parents[1]
# Results that mean the tool could not settle the station from the wording.
STATION_UNRESOLVED = {"station_needs_clarification", "invalid_station"}


def _nfkc(text):
    return unicodedata.normalize("NFKC", text)


def content_sha256(path):
    """SHA-256 of a text file as Git stores it, with CRLF counted as LF.

    Windows checkouts (core.autocrlf) turn LF into CRLF, so hashing the raw
    bytes gives each machine a different value for the same commit.
    """
    return hashlib.sha256(Path(path).read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def check_station_arguments(label, args, said, route_codes, stations, aliases_path):
    """Arguments copy the traveler's wording and resolve to the reviewed stations."""
    errors = []
    for slot in ("起站", "目的站"):
        value = args.get(slot)
        if not isinstance(value, str):
            continue
        if not any(_nfkc(value) in _nfkc(text) for text in said):
            errors.append(f"{label}: {slot} {value!r} is not the traveler's wording")
    if route_codes:
        for slot, code in zip(("起站", "目的站"), route_codes):
            try:
                got = resolve_station(args.get(slot, ""), stations, aliases_path)
            except ValueError as exc:
                got = f"unresolved ({exc})"
            if got != code:
                errors.append(f"{label}: {slot} {args.get(slot)!r} resolves to {got}, expected {code}")
    return errors


def validate_bundle(root=ROOT, data_dir=None):
    root = Path(root)
    data_dir = Path(data_dir) if data_dir else root / "data/training"
    try:
        all_rows, train, val = [load_jsonl(data_dir / name) for name in
                                ("all.jsonl", "train.jsonl", "val.jsonl")]
        manifest = json.loads((data_dir / "manifest.json").read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return [str(exc)]
    errors = []
    canonical = {r["id"]: r for r in all_rows}
    if not all_rows or len(canonical) != len(all_rows):
        errors.append("missing records or duplicate IDs")
    for name, rows in (("train", train), ("val", val)):
        ids = [r["id"] for r in rows]
        if not rows or len(set(ids)) != len(ids) or manifest.get(name + "_ids") != ids:
            errors.append(f"{name}: empty, duplicate, or manifest ID mismatch")
        for row in rows:
            if row != canonical.get(row["id"]):
                errors.append(f"{name}/{row['id']}: content differs from all.jsonl")
    if ({r["id"] for r in train} & {r["id"] for r in val}
            or len(train) + len(val) != len(all_rows)
            or {r["id"] for r in train + val} != set(canonical)):
        errors.append("split IDs overlap or records are missing")
    if {r["scenario_group"] for r in train} & {r["scenario_group"] for r in val}:
        errors.append("scenario group leakage")
    train_content = {json.dumps(r["messages"], ensure_ascii=False, sort_keys=True) for r in train}
    val_content = {json.dumps(r["messages"], ensure_ascii=False, sort_keys=True) for r in val}
    if train_content & val_content:
        errors.append("identical conversation leakage across train and validation")
    for mapping, base in (("source_sha256", root), ("file_sha256", data_dir)):
        if not manifest.get(mapping):
            errors.append(f"missing {mapping}")
        for name, expected in manifest.get(mapping, {}).items():
            path = (base / name).resolve()
            if not path.is_relative_to(base.resolve()):
                errors.append(f"invalid manifest path: {name}")
                continue
            if not path.exists() or content_sha256(path) != expected:
                errors.append(f"changed input/output: {name}; rebuild training bundle")
    aliases_path = root / "data/station_aliases.json"
    try:
        stations = json.loads((root / "data/timetable/cache.json").read_text(encoding="utf-8"))["stations"]
    except (OSError, ValueError, KeyError) as exc:
        return errors + [f"station list unavailable: {exc}"]
    for row in all_rows:
        label = row["id"]
        messages = row.get("messages", [])
        route_codes = (row.get("provenance") or {}).get("route_codes")
        said = []
        if row.get("tools") != [TOOL_SCHEMA]:
            errors.append(f"{label}: unexpected tool schema")
        if (len(messages) < 3 or messages[0].get("role") != "system"
                or messages[1].get("role") != "user"
                or messages[-1].get("role") != "assistant"
                or not messages[-1].get("content")):
            errors.append(f"{label}: invalid conversation boundaries")
            continue
        waiting = None
        previous = "system"
        for message in messages[1:]:
            role = message.get("role")
            allowed = {"system": {"user"}, "user": {"assistant"},
                       "assistant": {"user", "tool"}, "tool": {"assistant"}}
            if role not in allowed.get(previous, set()):
                errors.append(f"{label}: invalid role order")
            if waiting is not None and role != "tool":
                errors.append(f"{label}: unanswered tool call")
            if role == "user" and isinstance(message.get("content"), str):
                said.append(message["content"])
            if message.get("tool_calls"):
                calls = message["tool_calls"]
                if role != "assistant" or len(calls) != 1:
                    errors.append(f"{label}: invalid tool calls")
                    continue
                function = calls[0].get("function", {})
                args = function.get("arguments", {})
                if (function.get("name") != "get_next_trains"
                        or set(args) != {"起站", "目的站", "查詢時間"}
                        or not all(isinstance(v, str) and v for v in args.values())):
                    errors.append(f"{label}: invalid tool arguments")
                if args.get("查詢時間", "not supplied") not in messages[0]["content"]:
                    errors.append(f"{label}: query time lacks runtime context")
                if isinstance(args, dict):
                    errors += check_station_arguments(label, args, said, route_codes, stations, aliases_path)
                waiting = args
            elif role == "tool":
                if waiting is None or message.get("name") != "get_next_trains":
                    errors.append(f"{label}: unexpected tool result")
                try:
                    output = json.loads(message["content"])
                    if output.get("query_time") != (waiting or {}).get("查詢時間"):
                        errors.append(f"{label}: query/result time mismatch")
                    if (output.get("service_status") != "unknown"
                            or output.get("source_type") != "scheduled"
                            or output.get("arrival_time_available") is not False
                            or output.get("direct_only") is not True):
                        errors.append(f"{label}: fabricated capabilities")
                    status = output.get("status")
                    if not route_codes and status not in STATION_UNRESOLVED:
                        errors.append(f"{label}: resolved tool case lacks route_codes")
                    if (route_codes and status == "ok"
                            and [output.get("origin"), output.get("destination")] != list(route_codes)):
                        errors.append(f"{label}: tool result stations differ from route_codes")
                    trains = output["next_trains"]
                    if (not isinstance(trains, list) or len(trains) > 2
                            or bool(trains) != (output.get("status") == "ok")):
                        errors.append(f"{label}: train list/status mismatch")
                except (ValueError, KeyError, TypeError):
                    errors.append(f"{label}: invalid tool JSON")
                waiting = None
            previous = role
        if waiting is not None:
            errors.append(f"{label}: unanswered tool call")
        if "{{" in json.dumps(row, ensure_ascii=False) or "2099-" in json.dumps(row):
            errors.append(f"{label}: unresolved placeholder or legacy mock data")
    return errors


def main():
    errors = validate_bundle()
    if errors:
        raise SystemExit("\n".join(errors))
    print("SFT data, exact partitions, sources, and tool conversations validated")


if __name__ == "__main__":
    main()
