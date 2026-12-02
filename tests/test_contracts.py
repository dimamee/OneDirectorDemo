import pandas as pd
import pytest

from contracts import band_of, validate


@pytest.mark.parametrize("s,b", [(0, "Нет признаков"), (1, "Фон"), (24, "Фон"), (25, "Наблюдение"),
                                 (44, "Наблюдение"), (45, "Требует проверки"), (69, "Требует проверки"),
                                 (70, "Приоритетная проверка"), (100, "Приоритетная проверка")])
def test_band_of(s, b):
    assert band_of(s) == b


def test_validate_missing_column():
    with pytest.raises(ValueError, match="deal_id"):
        validate(pd.DataFrame({"x": [1]}), "markets")
