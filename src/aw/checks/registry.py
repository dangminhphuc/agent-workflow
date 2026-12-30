"""The checker registry (spec SP4a §5.3, F2): every `machine` capability and every invariant of the
contract has exactly one entry, a checker or a line "not done yet, slice X"; the `human` capabilities
have theirs in `HUMAN` (their mark or † field still matches the content).

A checker runs `pre` (before the agent judges and the person decides) and/or `post` (after them: what
the person must have done). A code that is `Pending` at the stage being run is a blocking finding: a
stage never ends on a rule that is not kept (E4).
"""

from __future__ import annotations

from dataclasses import dataclass, field, replace
from typing import Callable, Dict, List, Mapping, Optional, Set, Tuple, Union

from aw import journal
from aw.checks import Context, Finding
from aw.checks import invariants as inv
from aw.checks import breakdown, deploy, design, implement, operate, plan, require, verify
from aw.contract import Contract
from aw.secrets import scan_secrets

CheckFn = Callable[[Context], List[Finding]]
PRE, POST = "pre", "post"
IMPLEMENTED = ("plan", "require", "design", "breakdown", "implement", "verify", "deploy", "operate")
# the slice that implements each later stage
SLICE: Dict[str, str] = {
    "design": "SP4b1",
    "breakdown": "SP4b1",
    "implement": "SP4b2",
    "verify": "SP4c1",
    "deploy": "SP4c2",
    "operate": "SP4d",
}


@dataclass(frozen=True)
class Check:
    """`stages`: where it runs; `pending_stages`: stage -> slice, where the code applies too but is not
    done yet."""

    stages: Tuple[str, ...]
    pre: Optional[CheckFn] = None
    post: Optional[CheckFn] = None
    warn: Optional[CheckFn] = None  # said beside `pre`, never blocking
    pending_stages: Mapping[str, str] = field(default_factory=dict)


@dataclass(frozen=True)
class Pending:
    slice: str


Entry = Union[Check, Pending]


def _later(stages: Tuple[str, ...]) -> Dict[str, str]:
    return {s: SLICE[s] for s in stages}


_ALL_LATER = _later(tuple(s for s in SLICE if s not in IMPLEMENTED))


def _per_stage(fn: Callable[[Context, str], List[Finding]], stage: str) -> CheckFn:
    return lambda ctx: fn(ctx, stage)


@dataclass(frozen=True)
class _Staged(Check):
    """A check whose functions take the stage: `run` hands it."""

    staged_pre: Optional[Callable[[Context, str], List[Finding]]] = None
    staged_post: Optional[Callable[[Context, str], List[Finding]]] = None


def _staged(
    pre: Optional[Callable[[Context, str], List[Finding]]] = None,
    post: Optional[Callable[[Context, str], List[Finding]]] = None,
) -> Check:
    return _Staged(IMPLEMENTED, pending_stages=_ALL_LATER, staged_pre=pre, staged_post=post)


def _invariant(fn: CheckFn) -> Check:
    return Check(IMPLEMENTED, pre=fn, pending_stages=_ALL_LATER)


def _inv_009(ctx: Context, stage: str) -> List[Finding]:
    """A warning at the stages before `implement`; there the test of each requirement that keeps behaviour."""
    return implement.inv_009(ctx) if stage == "implement" else require.inv_009(ctx)


def _inv_018_warn(ctx: Context, stage: str) -> List[Finding]:
    """A warning at `implement`; the block is at `verify`, after the person has had the chance to mark."""
    return implement.inv_018_warn(ctx) if stage == "implement" else []


def _inv_018(ctx: Context, stage: str) -> List[Finding]:
    return implement.inv_018(ctx) if stage == "verify" else []


def _inv_019(ctx: Context, stage: str) -> List[Finding]:
    from aw import ruled  # it reads what the loop keeps, and the loop reads this

    return ruled.inv_019(ctx, stage)


REGISTRY: Dict[str, Entry] = {
    # plan
    "CAP-plan-01": Check(("plan",), pre=plan.plan_01),
    "CAP-plan-04": Check(("plan",), pre=plan.plan_04),
    "CAP-plan-05": Check(("plan",), pre=plan.plan_05),
    "CAP-plan-06": Check(("plan",), pre=plan.plan_06),
    "CAP-plan-07": Check(("plan",), pre=plan.plan_07),
    "CAP-plan-08": Check(("plan",), pre=plan.plan_08),
    # require
    "CAP-require-01": Check(("require",), pre=require.require_01),
    "CAP-require-03": Check(("require",), pre=require.require_03, post=require.require_03_answered),
    "CAP-require-06": Check(("require",), pre=require.require_06),
    "CAP-require-07": Check(("require",), pre=require.require_07),
    "CAP-require-10": Check(("require",), pre=require.require_10, warn=breakdown.warn_skips),
    "CAP-require-12": Check(("require",), pre=require.require_12),
    # design
    "CAP-design-01": Check(("design",), pre=design.design_01),
    "CAP-design-08": Check(("design",), pre=design.design_08),
    "CAP-design-09": Check(("design",), pre=design.design_09),
    # breakdown
    "CAP-breakdown-01": Check(("breakdown",), pre=breakdown.breakdown_01),
    "CAP-breakdown-04": Check(("breakdown",), pre=breakdown.breakdown_04, warn=breakdown.warn_04),
    "CAP-breakdown-06": Check(("breakdown",), post=breakdown.breakdown_06),
    # implement
    "CAP-implement-01": Check(("implement",), pre=implement.implement_01),
    "CAP-implement-02": Check(("implement",), pre=implement.implement_02),
    "CAP-implement-03": Check(("implement",), pre=implement.implement_03),
    "CAP-implement-04": Check(("implement",), pre=implement.implement_04),
    "CAP-implement-05": Check(("implement",), pre=implement.implement_05),
    "CAP-implement-06": Check(("implement",), pre=implement.implement_06),
    "CAP-implement-07": Check(("implement",), pre=implement.implement_07),
    "CAP-implement-08": Check(("implement",), pre=implement.implement_08),
    "CAP-implement-09": Check(("implement",), pre=implement.implement_09),
    "CAP-implement-11": Check(("implement",), pre=implement.implement_11),
    "CAP-implement-12": Check(("implement",), pre=implement.implement_12),
    "CAP-implement-14": Check(("implement",), pre=implement.implement_14),
    # verify
    "CAP-verify-02": Check(("verify",), pre=verify.report_checks),
    **{
        "CAP-verify-%s" % n: Check(("verify",), pre=getattr(verify, "verify_%s" % n))
        for n in ("04", "05", "13", "14", "18")
    },
    "CAP-verify-17": Check(("verify",), post=verify.verify_17),
    "CAP-deploy-01": Check(("deploy",), pre=deploy.gate_problems),
    "CAP-deploy-04": Check(("deploy",), post=deploy.deploy_04),
    "CAP-operate-01": Check(("operate",), pre=operate.operate_01),
    # invariants
    "INV-001": _staged(pre=inv.inv_001_inputs, post=inv.inv_001_outputs),
    "INV-002": Check(("verify",), post=verify.inv_002),
    "INV-003": Check(("breakdown",), pre=breakdown.inv_003),
    "INV-004": Check(("breakdown",), pre=breakdown.inv_004),
    "INV-005": Check(("design", "breakdown", "implement", "verify"), pre=breakdown.inv_005),
    "INV-006": Check(("implement",), pre=implement.inv_006),
    "INV-007": Check(("verify",), pre=verify.inv_007),
    "INV-008": Check(("implement",), pre=implement.inv_008),
    "INV-009": _Staged(("require", "design", "breakdown", "implement"), staged_pre=_inv_009),
    "INV-010": Check(("implement",), pre=implement.inv_010),
    "INV-011": Check(("implement",), pre=implement.inv_011),
    "INV-012": Check(("implement",), pre=implement.inv_012),
    "INV-013": Check(("breakdown",), pre=breakdown.inv_013),
    "INV-014": _invariant(inv.inv_014),
    "INV-015": _invariant(inv.inv_015),
    "INV-016": _invariant(inv.inv_016),
    "INV-017": _staged(pre=inv.inv_017),
    "INV-018": _Staged(("implement", "verify"), staged_pre=_inv_018_warn, staged_post=_inv_018),
    # `post`: only the person mends a decision that does not hold, by deciding themself
    "INV-019": _staged(post=_inv_019),
}

# capabilities judged by a person: their mark or † field still matches the content
HUMAN: Dict[str, Entry] = {
    "CAP-plan-03": Check(("plan",), post=plan.plan_03),
    "CAP-require-04": Check(("require",), pre=require.require_04_alerts, post=require.require_04),
    "CAP-require-11": Check(("require",), post=require.require_11),
    "CAP-design-04": Check(("design",), post=design.design_04),
    "CAP-design-06": Check(("design",), post=design.design_06),
    "CAP-design-07": Check(("design",), post=design.design_07),
    "CAP-breakdown-05": Check(("breakdown",), post=breakdown.breakdown_05),
    "CAP-implement-10": Check(("implement",), post=implement.implement_10),
    "CAP-implement-13": Check(("implement",), post=implement.implement_13),
    "CAP-deploy-02": Check(("deploy",), post=deploy.deploy_02),  # the person merges; the agent has no command that merges
    "CAP-deploy-03": Check(("deploy",), post=deploy.deploy_03),
    "CAP-operate-03": Check(("operate",), post=operate.operate_03),
    **{
        "CAP-verify-%s" % n: Check(("verify",), post=getattr(verify, "verify_%s" % n))
        for n in ("06", "07", "08", "15", "16")
    },
}


def stages_of(contract: Contract, code: str) -> Tuple[Set[str], Set[str]]:
    """(stages where the contract checks `code`, stages where it only warns)."""
    for stage in contract.stage_ids():
        if any(c["id"] == code for c in contract.capabilities(stage)):
            return {stage}, set()
    for found in contract.invariants():
        if found["id"] == code:
            checked = set(found["checked_at"])
            warned: Set[str] = set()
            if found.get("warned_from"):
                # from that stage on, up to the first one it is checked at (`interface/invariants.md`)
                order = contract.stage_ids()
                for stage in order[order.index(found["warned_from"]) :]:
                    if stage in checked:
                        break
                    warned.add(stage)
            return checked, warned
    return set(), set()


def _applies(ctx: Context, code: str) -> bool:
    """False for an invariant `Only for` other job types (an unknown job type: it applies)."""
    for found in ctx.contract.invariants():
        if found["id"] == code and found.get("only_for"):
            job = ctx.job_type()
            return job is None or job in found["only_for"]
    return True


def _function(entry: Check, phase: str, stage: str) -> Optional[CheckFn]:
    if isinstance(entry, _Staged):
        staged = entry.staged_pre if phase == PRE else entry.staged_post
        return _per_stage(staged, stage) if staged is not None else None
    return entry.pre if phase == PRE else entry.post


def _call(code: str, fn: CheckFn, ctx: Context) -> List[Finding]:
    """A checker that fails is a finding, never a pass nor a traceback; its message names no content.

    No message carries what looks like a secret: one that would is replaced (a hand-edited file may
    hold one the save path never scanned).
    """
    try:
        found = fn(ctx)
    except Exception as e:  # noqa: BLE001 — fail closed on whatever the input made the checker do
        journal.crash(e, code)
        return [Finding(code, "kiểm không chạy được (%s); sửa chỗ sai khuôn rồi chạy lại" % type(e).__name__)]
    out = []
    for f in found:
        if scan_secrets(f.message):
            f = replace(f, message="chỗ sai có chữ giống secret nên không in ra; xem file và dòng")
        if f.path is not None and scan_secrets(f.path):
            f = replace(f, path="(đường dẫn giống secret, không in ra)")
        out.append(f)
    return out


def run(stage: str, phase: str, ctx: Context) -> Tuple[List[Finding], List[Finding]]:
    """(blocking, warnings) of every rule of `stage` in `phase` (`pre` or `post`), in code order."""
    if phase not in (PRE, POST):
        raise ValueError("phase phải là pre hay post")
    blocking: List[Finding] = []
    warnings: List[Finding] = []
    for code, entry in sorted({**REGISTRY, **HUMAN}.items()):
        checked, warned = stages_of(ctx.contract, code)
        if stage not in checked | warned or not _applies(ctx, code):
            continue
        pending = entry.slice if isinstance(entry, Pending) else (None if stage in entry.stages else entry.pending_stages.get(stage))
        if isinstance(entry, Pending) or stage not in entry.stages:
            if phase == PRE:
                blocking.append(Finding(code, "chưa làm, thuộc lát %s" % (pending or SLICE.get(stage, "sau"))))
            continue
        if phase == PRE and entry.warn is not None:
            warnings.extend(_call(code, entry.warn, ctx))
        fn = _function(entry, phase, stage)
        if fn is None:
            continue
        found = _call(code, fn, ctx)
        (warnings if stage in warned else blocking).extend(found)
    return blocking, warnings
