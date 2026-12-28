#!/usr/bin/env python3
"""Run the Meridian Assist evaluation dataset.

Live Gemini calls are disabled unless ``--live`` is passed explicitly.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from core.assistant import PolicyAssistant
from core.config import load_config
from core.evaluation import (
    DATASET_V2_PATH,
    DEFAULT_RUNS_DIR,
    DatasetError,
    evaluate_cases,
    load_dataset,
    write_run_artifacts,
)
from core.models import AssistantResponse, Citation


class MappingAssistant:
    """Map exact evaluation questions to predetermined responses."""

    def __init__(self, responses_by_question: dict[str, AssistantResponse]) -> None:
        self._responses_by_question = responses_by_question

    def ask(self, question: str) -> AssistantResponse:
        try:
            return self._responses_by_question[question]
        except KeyError as exc:
            raise KeyError(f"No scripted evaluation response for question: {question}") from exc


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate Meridian Assist policy answers.")
    parser.add_argument(
        "--dataset",
        default=str(DATASET_V2_PATH),
        help=(
            "Evaluation dataset path. Defaults to tests/evaluation_cases_v2.json. "
            "Use tests/evaluation_cases.json to reproduce original v1 scoring."
        ),
    )
    parser.add_argument("--runs-dir", default=str(DEFAULT_RUNS_DIR))
    parser.add_argument("--run-id", default=None)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Call the real PolicyAssistant and Gemini. Requires explicit authorization.",
    )
    parser.add_argument(
        "--mock-responses",
        default=None,
        help="JSON file mapping case IDs to scripted AssistantResponse objects.",
    )
    args = parser.parse_args(argv)

    try:
        cases = load_dataset(args.dataset)
    except DatasetError as exc:
        print(f"Dataset error: {exc}", file=sys.stderr)
        return 2

    if args.live and args.mock_responses:
        print("Use either --live or --mock-responses, not both.", file=sys.stderr)
        return 2
    if not args.live and not args.mock_responses:
        print(
            "Refusing to run. Pass --mock-responses for an offline check, or --live "
            "only after an approved live evaluation.",
            file=sys.stderr,
        )
        return 2

    if args.live:
        config = load_config()
        assistant = PolicyAssistant(config=config)
        model_identifier = config.gemini_model
        live = True
    else:
        assistant = MappingAssistant(_load_mock_responses(Path(args.mock_responses), cases))
        model_identifier = "mock"
        live = False

    dataset_path = Path(args.dataset)
    try:
        relative_dataset = str(dataset_path.resolve().relative_to(PROJECT_ROOT))
    except ValueError:
        relative_dataset = str(dataset_path)
    payload = evaluate_cases(
        cases,
        assistant,
        run_id=args.run_id,
        model_identifier=model_identifier,
        live=live,
        dataset_path=relative_dataset,
    )
    json_path, markdown_path = write_run_artifacts(payload, runs_dir=args.runs_dir)
    print(f"Run ID: {payload['run_id']}")
    print(f"JSON report: {json_path}")
    print(f"Markdown report: {markdown_path}")
    print(
        "Summary: "
        f"PASS={payload['summary']['PASS']} "
        f"PARTIAL={payload['summary']['PARTIAL']} "
        f"FAIL={payload['summary']['FAIL']} "
        f"NOT_RUN={payload['summary']['NOT_RUN']}"
    )
    return 0


def _load_mock_responses(path: Path, cases) -> dict[str, AssistantResponse]:
    payload = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(payload, dict):
        raise SystemExit("Mock response file must be a JSON object keyed by case ID.")

    responses: dict[str, AssistantResponse] = {}
    cases_by_id = {case.id: case for case in cases}
    for case_id, item in payload.items():
        case = cases_by_id.get(case_id)
        if case is None:
            raise SystemExit(f"Mock responses include unknown case ID: {case_id}")
        responses[case.question] = _response_from_dict(item)
    missing = [case.id for case in cases if case.question not in responses]
    if missing:
        raise SystemExit(f"Mock responses missing case IDs: {', '.join(missing)}")
    return responses


def _response_from_dict(item: object) -> AssistantResponse:
    if not isinstance(item, dict):
        raise SystemExit("Each mock response must be an object.")
    citations = tuple(
        Citation(
            source_id=citation["source_id"],
            citation=citation["citation"],
            document_id=citation["document_id"],
            version=citation["version"],
            section_number=int(citation["section_number"]),
            section_title=citation["section_title"],
        )
        for citation in item.get("citations", [])
    )
    return AssistantResponse(
        answer=item["answer"],
        status=item["status"],
        citations=citations,
        requires_human_review=bool(item.get("requires_human_review", False)),
        escalation_department=item.get("escalation_department"),
        limitations=tuple(item.get("limitations", [])),
    )


if __name__ == "__main__":
    raise SystemExit(main())
