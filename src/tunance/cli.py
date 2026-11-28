import json
import sys
from pathlib import Path

from tunance.agents.llm import offline
from tunance.context import Context
from tunance.contracts import AssessmentRequest
from tunance.engine.decision import assess


def main(argv: list[str] | None = None) -> int:
    a = argv if argv is not None else sys.argv[1:]
    if len(a) != 2 or a[0] != "assess":
        print("usage: tunance assess <request.json>", file=sys.stderr)
        return 2
    req = AssessmentRequest.model_validate_json(Path(a[1]).read_text())
    v = assess(req, Context(offline=offline()))
    print(json.dumps(json.loads(v.model_dump_json()), indent=2, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
