"""Policy kinds shared by asset costs and document review."""
from typing import Literal, get_args

PolicyKind = Literal[
    "Insurance", "Life insurance", "Term insurance", "Health insurance", "Vehicle insurance", "Home insurance",
    "ULIP", "Endowment plan", "Money-back plan", "Child plan",
    "Family floater", "Critical illness", "Super top-up", "Personal accident",
    "Pension policy", "Annuity policy",
    "Travel insurance", "Jewellery insurance", "Gadget insurance", "Commercial property insurance",
    "Home loan protection", "Credit insurance", "Professional indemnity",
]
POLICY_KINDS = get_args(PolicyKind)
