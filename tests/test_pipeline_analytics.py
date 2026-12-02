import json
import re

import pytest

from contracts import OUT


def test_analytics_on_real_outputs():
    """Дашборд: показатели считаются по собранным data/out (read-only), без ИНН и названий фирм."""
    if not (OUT / "groups.parquet").exists() or not (OUT / "deals.parquet").exists():
        pytest.skip("нет data/out")
    from pipeline.analytics import compute
    a = compute()
    assert {"coverage", "competition", "concentration", "detection", "groups", "model", "feedback"} <= set(a)
    assert a["coverage"]["n_deals"] > 0 and 0 <= a["competition"]["single_bidder_pct"] <= 100
    assert not re.search(r"\b\d{9}\b", json.dumps(a["groups"], ensure_ascii=False))
