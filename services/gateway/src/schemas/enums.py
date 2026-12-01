from enum import Enum


class ComputeEnum(str, Enum):
    laptop = "laptop"
    free_gpu = "free_gpu"
    paid = "paid"


class GoalEnum(str, Enum):
    startup = "startup"
    portfolio = "portfolio"
    course_project = "course_project"


class IdeaSourceEnum(str, Enum):
    own = "own"
    generated = "generated"


class VerdictEnum(str, Enum):
    GO = "GO"
    PIVOT = "PIVOT"
    NO_GO = "NO-GO"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ApprovalDecisionEnum(str, Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"
