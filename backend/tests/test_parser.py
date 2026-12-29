import pytest

from app.integrations.caixa import parse_caixa_contest
from app.integrations.errors import ContestValidationError
from app.schemas.contest import prize_warnings
from tests.conftest import make_raw


def ok(**kw):
    return make_raw(10, [3, 9, 17, 25, 44, 60], **kw)


def test_valid_contest_is_normalized_and_sorted():
    raw = make_raw(10, [60, 3, 44, 9, 25, 17])
    rec = parse_caixa_contest(raw, expected_number=10)
    assert rec.numbers == (3, 9, 17, 25, 44, 60)
    assert rec.contest_number == 10 and rec.draw_date.year >= 1996
    assert [t.tier for t in rec.prize_tiers] == [1, 2, 3]


@pytest.mark.parametrize("numbers,msg", [
    ([1, 2, 3, 4, 5], "esperadas 6"),
    ([1, 2, 3, 4, 5, 6, 7], "esperadas 6"),
    ([1, 2, 3, 4, 5, 5], "repetidas"),
    ([0, 2, 3, 4, 5, 6], "fora de"),
    ([1, 2, 3, 4, 5, 61], "fora de"),
])
def test_invalid_numbers_are_rejected(numbers, msg):
    with pytest.raises(ContestValidationError, match=msg):
        parse_caixa_contest(make_raw(10, numbers))


def test_missing_required_field_is_rejected():
    raw = ok()
    del raw["listaDezenas"]
    with pytest.raises(ContestValidationError, match="listaDezenas"):
        parse_caixa_contest(raw)


def test_mismatched_contest_number_is_rejected():
    with pytest.raises(ContestValidationError, match="difere do solicitado"):
        parse_caixa_contest(ok(), expected_number=11)


@pytest.mark.parametrize("date_str", ["31/02/2000", "2000-01-01", "10/03/1996", "01/01/2999", ""])
def test_bad_dates_are_rejected(date_str):
    raw = ok()
    raw["dataApuracao"] = date_str
    with pytest.raises(ContestValidationError):
        parse_caixa_contest(raw)


def test_non_numeric_dezena_is_rejected():
    raw = ok()
    raw["listaDezenas"][0] = "xx"
    with pytest.raises(ContestValidationError):
        parse_caixa_contest(raw)


def test_duplicate_tiers_rejected():
    tiers = [{"faixa": 1, "numeroDeGanhadores": 0, "valorPremio": 0}] * 2
    with pytest.raises(ContestValidationError, match="duplicadas"):
        parse_caixa_contest(ok(tiers=tiers))


def test_prize_warnings_flag_inconsistencies_without_rejecting():
    tiers = [{"faixa": 1, "numeroDeGanhadores": 2, "valorPremio": 0.0},
             {"faixa": 2, "numeroDeGanhadores": 1, "valorPremio": 10.0}]
    rec = parse_caixa_contest(ok(accumulated=True, tiers=tiers))
    w = prize_warnings(rec)
    assert any("incoerente" in x for x in w)
    assert any("prêmio zero" in x for x in w)
    assert any("faixas esperadas" in x for x in w)


def test_clean_prizes_have_no_warnings():
    assert prize_warnings(parse_caixa_contest(ok(accumulated=False))) == []
    assert prize_warnings(parse_caixa_contest(ok(accumulated=True))) == []
