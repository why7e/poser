from datetime import datetime
from pathlib import Path

import pytest
from openpyxl import load_workbook

from app.reports.session_stats import SessionHit, SessionStats


class _BareMatch:
    """Only sets the attributes given — used to test getattr() fallback defaults
    for fields the real MatchResult always has but this stub might not."""

    def __init__(self, **kwargs):
        for key, value in kwargs.items():
            setattr(self, key, value)


class _Patient:
    def __init__(self, full_name="Bruce Wayne", mrn="MRN-0001", rehabilitation_type="shoulder"):
        self.full_name = full_name
        self.mrn = mrn
        self.rehabilitation_type = rehabilitation_type


@pytest.fixture
def stats():
    return SessionStats()


@pytest.fixture
def frozen_time(monkeypatch):
    """Patch session_stats.datetime with a subclass whose now() is controllable.
    Advance it mid-test via frozen_time.set(new_value)."""
    import app.reports.session_stats as module

    class _FixedDateTime(datetime):
        _current = datetime(2024, 1, 1, 12, 0, 0)

        @classmethod
        def now(cls, tz=None):
            return cls._current

        @classmethod
        def set(cls, value):
            cls._current = value

    monkeypatch.setattr(module, "datetime", _FixedDateTime)
    _FixedDateTime.set(datetime(2024, 1, 1, 12, 0, 0))
    return _FixedDateTime


# region total_hits tests

# check that total_hits is 0 on a fresh session
def test_total_hits_zero_on_fresh_session(stats):
    assert stats.total_hits == 0


# check that total_hits reflects the number of recorded hits, not the sum of per-exercise counts
def test_total_hits_counts_all_recorded_hits(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))
    stats.record(_BareMatch(exercise_name="squat"))
    stats.record(_BareMatch(exercise_name="armUp"))

    assert stats.total_hits == 3

# endregion


# region start / end tests

# check that start sets patient_id, started_at, and a null ended_at
def test_start_sets_session_metadata(stats, frozen_time):
    stats.start("batman")

    assert stats.patient_id == "batman"
    assert stats.started_at == frozen_time._current
    assert stats.ended_at is None


# check that start clears data left over from a previous session
def test_start_clears_previous_session_data(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))
    stats.end()

    stats.start("superman")

    assert stats.patient_id == "superman"
    assert stats.ended_at is None
    assert stats.total_hits == 0
    assert stats.target_hits == {}


# check that end() sets ended_at when a session is running
def test_end_sets_ended_at_when_session_started(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 5, 0))
    stats.end()

    assert stats.ended_at == datetime(2024, 1, 1, 12, 5, 0)


# check that calling end() a second time does not move ended_at
def test_end_is_idempotent(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 5, 0))
    stats.end()
    first_end = stats.ended_at

    frozen_time.set(datetime(2024, 1, 1, 12, 10, 0))
    stats.end()

    assert stats.ended_at == first_end


# check that end() before a session has started does nothing
def test_end_before_start_does_nothing(stats):
    stats.end()

    assert stats.ended_at is None

# endregion


# region record() tests

# check that record() returns 0 when no session has been started
def test_record_returns_zero_when_no_session_started(stats):
    result = stats.record(_BareMatch(exercise_name="armUp"))

    assert result == 0
    assert stats.total_hits == 0


# check that record() returns 0 when match is None
def test_record_returns_zero_when_match_is_none(stats, frozen_time):
    stats.start("batman")

    assert stats.record(None) == 0
    assert stats.total_hits == 0


# check that record() returns 0 when exercise_name is missing or falsy
def test_record_returns_zero_when_exercise_name_falsy(stats, frozen_time):
    stats.start("batman")

    assert stats.record(_BareMatch(exercise_name="")) == 0
    assert stats.record(_BareMatch()) == 0
    assert stats.total_hits == 0


# check that a match with pose_type "target" counts
def test_record_counts_target_pose_type(stats, frozen_time):
    stats.start("batman")
    result = stats.record(_BareMatch(exercise_name="armUp", pose_type="target"))

    assert result == 1
    assert stats.total_hits == 1


# check that a match with no pose_type attribute at all still counts, since
# getattr defaults to None and None is in the allowed set
def test_record_counts_when_pose_type_attribute_missing(stats, frozen_time):
    stats.start("batman")
    result = stats.record(_BareMatch(exercise_name="armUp"))

    assert result == 1
    assert stats.total_hits == 1


# check that a match with pose_type "start" does not count
def test_record_ignores_start_pose_type(stats, frozen_time):
    stats.start("batman")
    result = stats.record(_BareMatch(exercise_name="armUp", pose_type="start"))

    assert result == 0
    assert stats.total_hits == 0


# check that any other pose_type value does not count
def test_record_ignores_unrecognised_pose_type(stats, frozen_time):
    stats.start("batman")
    result = stats.record(_BareMatch(exercise_name="armUp", pose_type="something_else"))

    assert result == 0
    assert stats.total_hits == 0


# check that hit_number increments independently per exercise
def test_record_increments_hit_number_per_exercise(stats, frozen_time):
    stats.start("batman")

    assert stats.record(_BareMatch(exercise_name="armUp")) == 1
    assert stats.record(_BareMatch(exercise_name="squat")) == 1
    assert stats.record(_BareMatch(exercise_name="armUp")) == 2
    assert stats.record(_BareMatch(exercise_name="squat")) == 2


# check that pose_name falls back to exercise_name when the match has no name attribute
def test_record_pose_name_falls_back_to_exercise_name(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))

    assert stats.hit_records[0].pose_name == "armUp"


# check that a given pose_name is used as-is when present
def test_record_uses_given_pose_name(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp", name="batman_armUp_targetPose"))

    assert stats.hit_records[0].pose_name == "batman_armUp_targetPose"


# check that score/mean_error_deg/max_error_deg are captured, defaulting to 0.0 when missing or non-numeric
def test_record_captures_numeric_fields_with_safe_defaults(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp", score=0.95, mean_error_deg=3.2, max_error_deg=7.1))
    stats.record(_BareMatch(exercise_name="squat", score="not_a_number"))

    first, second = stats.hit_records
    assert first.score == 0.95
    assert first.mean_error_deg == 3.2
    assert first.max_error_deg == 7.1
    assert second.score == 0.0
    assert second.mean_error_deg == 0.0
    assert second.max_error_deg == 0.0


# check that each hit's timestamp reflects when it was recorded
def test_record_stamps_hit_with_current_time(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 3, 0))
    stats.record(_BareMatch(exercise_name="armUp"))

    assert stats.hit_records[0].timestamp == datetime(2024, 1, 1, 12, 3, 0)

# endregion


# region to_dict() tests

# check the shape of to_dict() when no session has ever been started
def test_to_dict_empty_state_before_any_session(stats):
    data = stats.to_dict()

    assert data["patient_id"] is None
    assert data["started_at"] is None
    assert data["ended_at"] is None
    assert data["duration_seconds"] is None
    assert data["total_hits"] == 0
    assert data["target_hits"] == {}
    assert data["hits"] == []


# check that duration is measured against "now" while the session is still running
def test_to_dict_duration_uses_now_while_session_running(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 0, 30))

    data = stats.to_dict()

    assert data["ended_at"] is None
    assert data["duration_seconds"] == 30.0


# check that duration is measured against ended_at once the session has ended
def test_to_dict_duration_uses_ended_at_once_ended(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 1, 0))
    stats.end()
    frozen_time.set(datetime(2024, 1, 1, 12, 5, 0))  # time moves on after session ends

    data = stats.to_dict()

    assert data["duration_seconds"] == 60.0


# check that started_at / ended_at are serialised as ISO strings
def test_to_dict_serialises_timestamps_as_isoformat(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 1, 0))
    stats.end()

    data = stats.to_dict()

    assert data["started_at"] == datetime(2024, 1, 1, 12, 0, 0).isoformat()
    assert data["ended_at"] == datetime(2024, 1, 1, 12, 1, 0).isoformat()


# check that hits and target_hits reflect recorded data correctly
def test_to_dict_includes_hits_and_target_hits(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp", score=0.9, mean_error_deg=2.0, max_error_deg=4.0))
    stats.record(_BareMatch(exercise_name="armUp", score=0.8, mean_error_deg=3.0, max_error_deg=5.0))

    data = stats.to_dict()

    assert data["target_hits"] == {"armUp": 2}
    assert data["total_hits"] == 2
    assert len(data["hits"]) == 2
    assert data["hits"][1]["hit_number"] == 2
    assert data["hits"][0]["score"] == 0.9

# endregion


# region export_excel() tests

# check that exporting with no session raises
def test_export_excel_raises_when_no_session(stats, tmp_path):
    with pytest.raises(ValueError):
        stats.export_excel(tmp_path / "report.xlsx")


# check that missing parent directories are created
def test_export_excel_creates_missing_parent_directories(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))
    output_path = tmp_path / "nested" / "deeper" / "report.xlsx"

    result = stats.export_excel(output_path)

    assert result == output_path
    assert output_path.exists()


# check the summary sheet without a patient: no name/MRN/rehab rows, correct totals
def test_export_excel_summary_sheet_without_patient(stats, frozen_time, tmp_path):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 1, 0))
    stats.record(_BareMatch(exercise_name="armUp"))
    stats.record(_BareMatch(exercise_name="armUp"))
    stats.record(_BareMatch(exercise_name="squat"))
    stats.end()

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    summary = workbook["Session Summary"]

    labels = [row[0].value for row in summary.iter_rows(min_row=1, max_col=1)]
    assert "Patient name" not in labels
    assert "MRN" not in labels
    assert "Rehabilitation type" not in labels
    assert "Patient ID" in labels
    assert "Total repetitions" in labels

    total_row = labels.index("Total repetitions") + 1
    assert summary.cell(row=total_row, column=2).value == 3


# check the summary sheet with a patient: name/MRN/rehab rows present with correct values
def test_export_excel_summary_sheet_with_patient(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))

    path = stats.export_excel(tmp_path / "report.xlsx", patient=_Patient())
    workbook = load_workbook(path)
    summary = workbook["Session Summary"]

    rows = {row[0].value: row[1].value for row in summary.iter_rows(min_col=1, max_col=2) if row[0].value}
    assert rows["Patient name"] == "Bruce Wayne"
    assert rows["MRN"] == "MRN-0001"
    assert rows["Rehabilitation type"] == "shoulder"


# check that the exercise/count rows are sorted alphabetically by exercise name
def test_export_excel_summary_sheet_sorts_exercises_alphabetically(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="squat"))
    stats.record(_BareMatch(exercise_name="armUp"))

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    summary = workbook["Session Summary"]

    header_row = next(
        row for row in summary.iter_rows(min_col=1, max_col=1)
        if row[0].value == "Exercise"
    )[0].row

    names = [
        summary.cell(row=r, column=1).value
        for r in range(header_row + 1, summary.max_row + 1)
    ]
    assert names == ["armUp", "squat"]


# check that the summary header row is bold, filled, and centred
def test_export_excel_summary_header_row_is_styled(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    summary = workbook["Session Summary"]

    header_row = next(
        row for row in summary.iter_rows(min_col=1, max_col=1)
        if row[0].value == "Exercise"
    )[0].row
    header_cell = summary.cell(row=header_row, column=1)

    assert header_cell.font.bold is True
    assert header_cell.alignment.horizontal == "center"


# check that the detail sheet has the correct name, headers, and row content in recorded order
def test_export_excel_detail_sheet_content(stats, frozen_time, tmp_path):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 0, 10))
    stats.record(_BareMatch(exercise_name="armUp", name="armUp_targetPose", score=0.9, mean_error_deg=2.0, max_error_deg=4.0))
    frozen_time.set(datetime(2024, 1, 1, 12, 0, 20))
    stats.record(_BareMatch(exercise_name="armUp", name="armUp_targetPose", score=0.8, mean_error_deg=3.0, max_error_deg=5.0))

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    detail = workbook["Repetition Details"]

    assert [c.value for c in detail[1]] == [
        "Exercise", "Target pose", "Repetition", "Timestamp",
        "Score", "Mean error (degrees)", "Maximum error (degrees)",
    ]
    assert detail.cell(row=2, column=1).value == "armUp"
    assert detail.cell(row=2, column=3).value == 1
    assert detail.cell(row=3, column=3).value == 2
    assert detail.cell(row=2, column=5).value == 0.9


# check that the score column uses percentage formatting on data rows
def test_export_excel_detail_sheet_score_column_is_percent_formatted(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    detail = workbook["Repetition Details"]

    assert detail.cell(row=2, column=5).number_format == "0.00%"


# check that the detail sheet freezes the header row and has an autofilter applied
def test_export_excel_detail_sheet_has_frozen_header_and_autofilter(stats, frozen_time, tmp_path):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))

    path = stats.export_excel(tmp_path / "report.xlsx")
    workbook = load_workbook(path)
    detail = workbook["Repetition Details"]

    assert detail.freeze_panes == "A2"
    assert detail.auto_filter.ref is not None

# endregion


# region copy() tests

# check that copy() produces an independent snapshot of scalar session fields
def test_copy_preserves_scalar_fields(stats, frozen_time):
    stats.start("batman")
    frozen_time.set(datetime(2024, 1, 1, 12, 1, 0))
    stats.end()

    snapshot = stats.copy()

    assert snapshot.patient_id == "batman"
    assert snapshot.started_at == stats.started_at
    assert snapshot.ended_at == stats.ended_at


# check that mutating the original after copy() does not affect the snapshot
def test_copy_is_independent_of_later_mutation(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))
    snapshot = stats.copy()

    stats.record(_BareMatch(exercise_name="armUp"))
    stats.record(_BareMatch(exercise_name="squat"))

    assert snapshot.total_hits == 1
    assert snapshot.target_hits == {"armUp": 1}
    assert stats.total_hits == 3


# check that mutating the snapshot's records does not affect the original
def test_copy_snapshot_mutation_does_not_affect_original(stats, frozen_time):
    stats.start("batman")
    stats.record(_BareMatch(exercise_name="armUp"))
    snapshot = stats.copy()

    snapshot.hit_records.append(
        SessionHit(
            exercise_name="squat", pose_name="squat", hit_number=1,
            timestamp=datetime.now(), score=1.0, mean_error_deg=0.0, max_error_deg=0.0,
        )
    )

    assert stats.total_hits == 1

# endregion


# region _safe_float() tests

# check that a valid numeric value converts correctly
def test_safe_float_converts_valid_numbers():
    assert SessionStats._safe_float(0.75) == 0.75
    assert SessionStats._safe_float("2.5") == 2.5
    assert SessionStats._safe_float(3) == 3.0


# check that a non-numeric value falls back to 0.0 rather than raising
def test_safe_float_returns_zero_for_invalid_input():
    assert SessionStats._safe_float("not_a_number") == 0.0
    assert SessionStats._safe_float(None) == 0.0

# endregion
