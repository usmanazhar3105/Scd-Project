import enum


class ComputeEnum(str, enum.Enum):
    laptop = "laptop"
    free_gpu = "free_gpu"
    paid = "paid"


class GoalEnum(str, enum.Enum):
    startup = "startup"
    portfolio = "portfolio"
    course_project = "course_project"


class IdeaSourceEnum(str, enum.Enum):
    own = "own"
    generated = "generated"


class VerdictEnum(str, enum.Enum):
    GO = "GO"
    PIVOT = "PIVOT"
    NO_GO = "NO-GO"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ApprovalDecisionEnum(str, enum.Enum):
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    PENDING = "PENDING"
