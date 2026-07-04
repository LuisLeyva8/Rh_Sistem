from typing import Any
from uuid import uuid4

from app.modules.analytics.schemas import RankingWeights
from app.modules.analytics.service import compute_entries


def _row(**components: Any) -> dict[str, Any]:
    return {
        "candidate_id": uuid4(),
        "full_name": "X",
        "state": "new",
        "ai_match": None,
        "psychometric": None,
        "technical_exam": None,
        "interview": None,
        **components,
    }


def test_weights_renormalize_over_present_components() -> None:
    weights = RankingWeights()  # 40/30/20/10
    rows = [
        _row(ai_match=70.0, psychometric=80.0, technical_exam=90.0, interview=100.0),
        _row(ai_match=80.0, psychometric=90.0),  # solo 2 componentes
        _row(),  # sin componentes
    ]
    entries = compute_entries(rows, weights)

    # Completo: (40*70 + 30*80 + 20*90 + 10*100) / 100 = 80.
    # Parcial: (40*80 + 30*90) / 70 = 84.29 → gana sin castigo por lo no evaluado.
    assert [e.position for e in entries] == [1, 2, 3]
    assert entries[0].total_score == 84.29
    assert entries[1].total_score == 80.0
    assert entries[2].total_score is None


def test_zero_weight_component_ignored() -> None:
    weights = RankingWeights(ai_match=0, psychometric=100, technical_exam=0, interview=0)
    entries = compute_entries([_row(ai_match=100.0, psychometric=60.0)], weights)
    assert entries[0].total_score == 60.0
