from datetime import date

import pytest

from wsdatev import jtl


def test_vorlage_fuellt_nur_sichere_werte():
    sql = jtl.sql_vorlage("amazon_settlements.sql", kusers=[3, 14], von=date(2026, 10, 1),
                          bis=date(2026, 11, 1), einz_von=date(2026, 9, 1), einz_bis=date(2026, 12, 1))
    assert "kUser IN (3,14)" in sql and "'20261001'" in sql and "'20261201'" in sql
    with pytest.raises(ValueError):
        jtl.sql_vorlage("amazon_settlements.sql", kusers=["3); drop table x;--"], von=date(2026, 10, 1),
                        bis=date(2026, 11, 1), einz_von=date(2026, 9, 1), einz_bis=date(2026, 12, 1))
