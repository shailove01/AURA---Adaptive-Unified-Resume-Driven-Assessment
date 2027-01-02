from app.interview.enums import InterviewStage, InterviewStatus


class InvalidStageTransition(ValueError):
    pass


LINEAR_NEXT_STAGE = {
    InterviewStage.SETUP: InterviewStage.DEVICE_CHECK,
    InterviewStage.DEVICE_CHECK: InterviewStage.INTRODUCTION,
    InterviewStage.INTRODUCTION: InterviewStage.RESUME_DISCUSSION,
    InterviewStage.RESUME_DISCUSSION: InterviewStage.TECHNICAL,
    InterviewStage.CODING: InterviewStage.CODING_EVALUATION,
    InterviewStage.CODING_EVALUATION: InterviewStage.CODE_DISCUSSION,
    InterviewStage.CODE_DISCUSSION: InterviewStage.CLOSING,
    InterviewStage.CLOSING: InterviewStage.COMPLETED,
}

BLOCKED_STATUSES = {
    InterviewStatus.PAUSED.value,
    InterviewStatus.CANCELLED.value,
    InterviewStatus.INTERRUPTED.value,
    InterviewStatus.FAILED.value,
    InterviewStatus.COMPLETED.value,
}


CODING_CHALLENGE_COUNT = 3

SECTION_STAGE = {
    "APTITUDE": InterviewStage.APTITUDE,
    "REASONING": InterviewStage.REASONING,
    "DSA": InterviewStage.CODING,
    "TECHNICAL": InterviewStage.TECHNICAL,
    "HR": InterviewStage.HR,
}


def get_expected_next_stage(
    interview,
    *,
    coding_turns_completed: int = 0,
    practice_turns_completed: int = 0,
) -> InterviewStage:
    if interview.status in BLOCKED_STATUSES:
        raise InvalidStageTransition(
            f"Interview cannot advance while status is {interview.status}"
        )

    current_stage = InterviewStage(interview.current_stage)

    pattern_sections = getattr(interview, "company_pattern_sections", None)
    if pattern_sections:
        current_index = next(
            (
                index
                for index, section in enumerate(pattern_sections)
                if SECTION_STAGE.get(section.get("section_type")) == current_stage
            ),
            None,
        )
        if current_stage == InterviewStage.SETUP:
            return SECTION_STAGE[pattern_sections[0]["section_type"]]
        if current_index is None:
            if current_stage == InterviewStage.CLOSING:
                return InterviewStage.COMPLETED
            raise InvalidStageTransition("Current stage is not part of the saved company pattern")
        if practice_turns_completed < pattern_sections[current_index]["question_count"]:
            return current_stage
        if current_index + 1 < len(pattern_sections):
            return SECTION_STAGE[pattern_sections[current_index + 1]["section_type"]]
        return InterviewStage.CLOSING

    if getattr(interview, "section_type", "TECHNICAL") == "COMBINED":
        if current_stage == InterviewStage.SETUP:
            return InterviewStage.APTITUDE
        if current_stage == InterviewStage.APTITUDE:
            return InterviewStage.APTITUDE if practice_turns_completed < 5 else InterviewStage.REASONING
        if current_stage == InterviewStage.REASONING:
            return InterviewStage.REASONING if practice_turns_completed < 5 else InterviewStage.DEVICE_CHECK
        if current_stage == InterviewStage.CODING:
            return InterviewStage.CODING if coding_turns_completed < CODING_CHALLENGE_COUNT else InterviewStage.HR
        if current_stage == InterviewStage.HR:
            return InterviewStage.HR if practice_turns_completed < 5 else InterviewStage.CLOSING

    if current_stage == InterviewStage.SETUP:
        first_section_stage = {
            "APTITUDE": InterviewStage.APTITUDE,
            "REASONING": InterviewStage.REASONING,
            "HR": InterviewStage.HR,
        }.get(getattr(interview, "section_type", "TECHNICAL"))
        if first_section_stage is not None:
            return first_section_stage

    if current_stage in {
        InterviewStage.APTITUDE,
        InterviewStage.REASONING,
        InterviewStage.HR,
    }:
        return (
            current_stage
            if practice_turns_completed < 5
            else InterviewStage.CLOSING
        )

    if getattr(interview, "interview_mode", "STANDARD") == "CODING":
        if (
            current_stage == InterviewStage.SETUP
            and getattr(interview, "section_type", "TECHNICAL") == "DSA"
        ):
            return InterviewStage.CODING
        if current_stage == InterviewStage.CODING:
            if coding_turns_completed < CODING_CHALLENGE_COUNT:
                return InterviewStage.CODING
            return InterviewStage.CLOSING

    if current_stage == InterviewStage.TECHNICAL:
        if interview.coding_required:
            return InterviewStage.CODING
        return InterviewStage.CLOSING

    if current_stage == InterviewStage.COMPLETED:
        raise InvalidStageTransition("Interview is already completed")

    return LINEAR_NEXT_STAGE[current_stage]


def validate_stage_transition(
    interview,
    next_stage: InterviewStage,
    *,
    coding_turns_completed: int = 0,
    practice_turns_completed: int = 0,
) -> None:
    expected_stage = get_expected_next_stage(
        interview,
        coding_turns_completed=coding_turns_completed,
        practice_turns_completed=practice_turns_completed,
    )

    if next_stage != expected_stage:
        raise InvalidStageTransition(
            f"Invalid transition. Expected {expected_stage.value}, "
            f"received {next_stage.value}"
        )

LIFECYCLE_TRANSITIONS = {
        InterviewStatus.CREATED.value: {
            InterviewStatus.CANCELLED.value},

        InterviewStatus.IN_PROGRESS.value: {
            InterviewStatus.PAUSED.value,
            InterviewStatus.CANCELLED.value},

        InterviewStatus.PAUSED.value: {
            InterviewStatus.IN_PROGRESS.value,
            InterviewStatus.CANCELLED.value
    }
}


def validate_lifecycle_transition(
    interview,
    target_status: InterviewStatus,
) -> None:
    allowed_statuses = LIFECYCLE_TRANSITIONS.get(
        interview.status,
        set(),
    )

    if target_status.value not in allowed_statuses:
        raise InvalidStageTransition(
            f"Cannot change status from {interview.status} "
            f"to {target_status.value}"
        )
