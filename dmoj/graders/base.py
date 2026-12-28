from typing import Optional, TYPE_CHECKING

from dmoj.cptbox import TracedPopen
from dmoj.executors.base_executor import BaseExecutor
from dmoj.problem import Problem, TestCase
from dmoj.result import Result
from dmoj.utils.unicode import utf8bytes

if TYPE_CHECKING:
    from dmoj.judge import JudgeWorker


# Runtimes eligible for signature grading, keyed by language family. Shared by
# StandardGrader and CommunicationGrader so the two cannot drift apart when a
# new language is added (e.g. CPP23). Keep these in sync with dmoj/executors/.
SIGNATURE_GRADER_LANGUAGES = {
    'cpp': (
        'C',
        'C11',
        'C23',
        'CPP03',
        'CPP11',
        'CPP14',
        'CPP17',
        'CPP20',
        'CPP23',
        'CPPTHEMIS',
        'CLANG',
        'CLPP14',
        'CLPP17',
        'CLPP20',
        'CLPP23',
    ),
    'java': ('JAVA', 'JAVA8', 'JAVA9', 'JAVA10', 'JAVA11', 'JAVA15', 'JAVA17'),
    'python': ('PY2', 'PY3', 'PYPY', 'PYPY3'),
    'go': ('GO',),
    'javascript': ('NODEJS',),
    'csharp': ('MONOCS',),
    'kotlin': ('KOTLIN',),
    'rust': ('RUST',),
    'pascal': ('PAS', 'PASTHEMIS'),
}


class BaseGrader:
    source: bytes
    language: str
    problem: Problem
    judge: 'JudgeWorker'
    binary: BaseExecutor
    _current_proc: Optional[TracedPopen]

    def __init__(self, judge: 'JudgeWorker', problem: Problem, language: str, source: bytes) -> None:
        self.source = utf8bytes(source)
        self.language = language
        self.problem = problem
        self.judge = judge
        self.binary = self._generate_binary()
        self._abort_requested = False
        self._current_proc = None

    def grade(self, case: TestCase) -> Result:
        raise NotImplementedError

    def _generate_binary(self) -> BaseExecutor:
        raise NotImplementedError

    def abort_grading(self) -> None:
        self._abort_requested = True
        if self._current_proc:
            try:
                self._current_proc.kill()
            except OSError:
                pass
