from typing import Any

from pydantic import BaseModel


class StatsMeta(BaseModel):
    n_contests: int
    first_contest: int
    last_contest: int
    first_date: str
    last_date: str


class FrequencyRow(BaseModel):
    number: int
    occurrences: int
    relative_frequency: float
    percent_of_contests: float
    expected_occurrences: float
    z_score: float
    ci_low: float
    ci_high: float
    ci_excludes_expected: bool
    last_occurrence_contest: int | None
    last_occurrence_date: str | None
    current_delay: int
    never_seen: bool
    prob_absent_this_long_if_uniform: float


class FrequencyResponse(BaseModel):
    meta: StatsMeta
    ci_level: float
    uniformity_test: dict[str, Any]
    items: list[FrequencyRow]
    notes: list[str]


class DelayRow(BaseModel):
    number: int
    current_delay: int
    last_occurrence_contest: int | None
    last_occurrence_date: str | None
    never_seen: bool
    prob_absent_this_long_if_uniform: float


class DelayResponse(BaseModel):
    meta: StatsMeta
    items: list[DelayRow]
    notes: list[str]


class CoocRow(BaseModel):
    numbers: list[int]
    occurrences: int
    relative_frequency: float | None
    expected_occurrences: float
    observed_over_expected: float | None
    p_value: float
    p_adjusted_bh: float
    p_adjusted_bonferroni: float


class CoocResponse(BaseModel):
    meta: StatsMeta
    total_combinations: int
    returned: int
    multiple_testing: dict[str, Any]
    items: list[CoocRow]
    temporal: dict[str, Any] | None = None
    notes: list[str]
