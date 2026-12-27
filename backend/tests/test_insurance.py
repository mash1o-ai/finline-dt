from types import SimpleNamespace

from app import document_ai
from app.asset_groups import Expense
from app.insurance import POLICY_KINDS


def test_policy_drafts_and_asset_costs(monkeypatch):
    assert len(set(POLICY_KINDS)) == 23
    pages = {1: "\n".join(POLICY_KINDS) + " 12000 2026-01-01"}
    rows = []
    for kind in POLICY_KINDS:
        cost = Expense(kind=kind, label="Policy", amount_paise=1200000,
                       starts_on="2026-01-01", frequency="yearly", estimated=False)
        assert cost.kind == kind
        rows.append(dict(kind=kind, category="insurance", label=kind, page=1,
                         quote=pages[1], balance="12000", date="2026-01-01"))
    monkeypatch.setattr(document_ai, "complete", lambda *_: {"sources": [], "items": rows})
    result = document_ai.analyze(SimpleNamespace(allow_once=True, question=""), pages)
    assert tuple(item.kind for item in result.items) == POLICY_KINDS
    assert all(item.amount_paise is None for item in result.items)
