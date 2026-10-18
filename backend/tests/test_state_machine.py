from types import SimpleNamespace

import pytest

from app.interview.enums import InterviewStage, InterviewStatus
from app.interview.state_machine import (
    InvalidStageTransition,
    get_expected_next_stage,
    validate_stage_transition,
    validate_lifecycle_transition
)


def make_interview(
    stage=InterviewStage.SETUP,
    status=InterviewStatus.IN_PROGRESS,
    coding_required=False,
):
    return SimpleNamespace(
        current_stage=stage.value,
        status=status.value,
        coding_required=coding_required,
    )


def test_setup_moves_to_device_check():
    interview = make_interview()

    assert (
        get_expected_next_stage(interview)
        == InterviewStage.DEVICE_CHECK
    )


def test_technical_stage_moves_to_coding_for_coding_role():
    interview = make_interview(
        stage=InterviewStage.TECHNICAL,
        coding_required=True,
    )

    assert get_expected_next_stage(interview) == InterviewStage.CODING


def test_technical_stage_skips_coding_for_non_coding_role():
    interview = make_interview(
        stage=InterviewStage.TECHNICAL,
        coding_required=False,
    )

    assert get_expected_next_stage(interview) == InterviewStage.CLOSING


def test_skipping_a_stage_is_rejected():
    interview = make_interview(stage=InterviewStage.SETUP)

    with pytest.raises(InvalidStageTransition):
        validate_stage_transition(
            interview,
            InterviewStage.INTRODUCTION,
        )


def test_paused_interview_cannot_advance():
    interview = make_interview(status=InterviewStatus.PAUSED)

    with pytest.raises(InvalidStageTransition):
        get_expected_next_stage(interview)


def test_completed_stage_cannot_advance():
    interview = make_interview(stage=InterviewStage.COMPLETED)

    with pytest.raises(InvalidStageTransition):
        get_expected_next_stage(interview)

def test_in_progress_interview_can_pause():
    interview = make_interview(
        status=InterviewStatus.IN_PROGRESS)
    validate_lifecycle_transition(interview,InterviewStatus.PAUSED)


def test_paused_interview_can_resume():
    interview = make_interview(
        status=InterviewStatus.PAUSED)
    validate_lifecycle_transition(interview, InterviewStatus.IN_PROGRESS)


def test_created_interview_cannot_resume():
    interview = make_interview(
        status=InterviewStatus.CREATED)

    with pytest.raises(InvalidStageTransition):
        validate_lifecycle_transition(interview, InterviewStatus.IN_PROGRESS)