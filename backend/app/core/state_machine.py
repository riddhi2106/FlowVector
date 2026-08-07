from enum import Enum


class AnalysisRunStatus(str, Enum):
    CREATED = "CREATED"
    VALIDATING_DATA = "VALIDATING_DATA"
    RUNNING_ANALYSIS = "RUNNING_ANALYSIS"
    VALIDATING_RESULTS = "VALIDATING_RESULTS"
    GENERATING_INSIGHTS = "GENERATING_INSIGHTS"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"


# Valid state transitions for the AnalysisRun lifecycle (FR-3.1)
VALID_TRANSITIONS: dict[AnalysisRunStatus, list[AnalysisRunStatus]] = {
    AnalysisRunStatus.CREATED: [AnalysisRunStatus.VALIDATING_DATA, AnalysisRunStatus.FAILED],
    AnalysisRunStatus.VALIDATING_DATA: [
        AnalysisRunStatus.RUNNING_ANALYSIS,
        AnalysisRunStatus.FAILED,
    ],
    AnalysisRunStatus.RUNNING_ANALYSIS: [
        AnalysisRunStatus.VALIDATING_RESULTS,
        AnalysisRunStatus.FAILED,
    ],
    AnalysisRunStatus.VALIDATING_RESULTS: [
        AnalysisRunStatus.GENERATING_INSIGHTS,
        AnalysisRunStatus.COMPLETED,
        AnalysisRunStatus.FAILED,
    ],
    AnalysisRunStatus.GENERATING_INSIGHTS: [
        AnalysisRunStatus.COMPLETED,
        AnalysisRunStatus.FAILED,
    ],
    AnalysisRunStatus.COMPLETED: [],
    AnalysisRunStatus.FAILED: [],
}


def can_transition(current: AnalysisRunStatus, next_status: AnalysisRunStatus) -> bool:
    return next_status in VALID_TRANSITIONS.get(current, [])
