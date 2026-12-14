from dataclasses import dataclass, field
from enum import Enum
from .metrics import AEBMetrics

class TestVerdict(str, Enum):

    __test__= False
    PASS = "PASS"
    FAIL = "FAIL"
    ERROR = "ERROR"
    NOT_EXECUTED = "NOT_EXECUTED"


@dataclass
class TestResult:

    __test__ = False  # prevents pytest from attempting to collect TestResult dataclass as a test class

    test_id: str
    scenario_id: str
    software_version: str
    configuration_id: str # Identify the comparable test configuration otherwise the newer software performs worse if the test conditions differ.

    verdict: TestVerdict

    metrics: list[AEBMetrics] = field(default_factory=list) # Store previously extracted engineering metrics

    def __post_init__(self):

        for value in [
            self.test_id,
            self.scenario_id,
            self.software_version,
            self.configuration_id,
        ]:

            if not isinstance(value, str) or not value.strip():
                raise ValueError("Test metadata must be non-empty strings.")

        self.verdict = TestVerdict(self.verdict)
