from tunance.context import Context
from tunance.contracts import AssessmentRequest, ModuleResult

MODULE = "tool_guard"


def run(req: AssessmentRequest, ctx: Context) -> ModuleResult:
    return ModuleResult(module=MODULE)  # stub
