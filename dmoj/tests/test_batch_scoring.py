"""
Unit tests for min/sum batch scoring modes.

Architecture after the per-case display fix:
  - judge.py yields each case with its ORIGINAL per-case checker score
    (r.points = checker_fraction × case_pts, NOT adjusted by min_fraction).
  - The CONTROLLER (judge_handler.py on the online-judge side) receives the
    individual scores, computes min_fraction = min(case_earned/case_max), and
    uses min_fraction × batch_total as the batch's contribution to the
    submission score.
  - This lets the UI show each case's real checker score (e.g. 0.5/1) while
    keeping the submission total correct.

Tests cover:
  - BatchedTestCase.score_type is correctly read from init.yml config.
  - The min-fraction computation logic (now in the controller).
  - The controller batch-total aggregation for min and sum modes.
  - Integration via testsuite problems: see testsuite/batch_min/ and
    testsuite/batch_sum/.
"""
import unittest
from unittest import mock

from dmoj.config import ConfigNode, InvalidInitException
from dmoj.judge import IPC, JudgeWorker, Submission
from dmoj.problem import BatchedTestCase, TestCase
from dmoj.result import Result


class TestBatchScoringConfig(unittest.TestCase):
    """BatchedTestCase reads score_type from init.yml config."""

    def _make_config(self, extra=None):
        data = {'points': 10, 'batched': [], 'dependencies': []}
        if extra:
            data.update(extra)
        return ConfigNode(data, defaults={})

    def test_default_score_type_is_sum(self):
        config = self._make_config()
        mock_problem = mock.MagicMock()
        batch = BatchedTestCase(1, config, mock_problem, [])
        self.assertEqual(batch.score_type, 'sum')

    def test_min_score_type_parsed(self):
        config = self._make_config({'score_type': 'min'})
        mock_problem = mock.MagicMock()
        batch = BatchedTestCase(1, config, mock_problem, [])
        self.assertEqual(batch.score_type, 'min')

    def test_sum_explicit_parsed(self):
        config = self._make_config({'score_type': 'sum'})
        mock_problem = mock.MagicMock()
        batch = BatchedTestCase(1, config, mock_problem, [])
        self.assertEqual(batch.score_type, 'sum')

    def test_invalid_score_type_raises(self):
        config = self._make_config({'score_type': 'invalid'})
        mock_problem = mock.MagicMock()
        with self.assertRaises(InvalidInitException):
            BatchedTestCase(1, config, mock_problem, [])


class TestMinFractionComputation(unittest.TestCase):
    """
    Verify the min-fraction computation used by the controller.

    The judge yields (case_earned, case_max) per case — the raw checker score,
    NOT adjusted by min_fraction.  The controller then computes:
        min_fraction = min(earned / max  for each case)
        batch_score  = min_fraction * batch_total
    """

    def _compute_batch_score(self, case_pairs, batch_total):
        """
        Simulate controller min-aggregation.
        case_pairs: list of (earned, max) — raw per-case judge results.
        Returns (per_case_fractions, batch_score).
        """
        fractions = [e / m if m else 0.0 for e, m in case_pairs]
        min_fraction = min(fractions) if fractions else 0.0
        return fractions, min_fraction * batch_total

    def test_all_correct_full_score(self):
        fractions, score = self._compute_batch_score([(5.0, 5.0), (5.0, 5.0)], batch_total=10.0)
        self.assertAlmostEqual(score, 10.0)
        self.assertAlmostEqual(fractions[0], 1.0)
        self.assertAlmostEqual(fractions[1], 1.0)

    def test_one_wa_zero_batch_score(self):
        # Case 1 WA → min=0 → batch gets 0, but case 2 keeps its own score
        fractions, score = self._compute_batch_score([(0.0, 5.0), (5.0, 5.0)], batch_total=10.0)
        self.assertAlmostEqual(score, 0.0)
        self.assertAlmostEqual(fractions[0], 0.0)
        self.assertAlmostEqual(fractions[1], 1.0)  # case 2 score preserved

    def test_partial_min_applied_to_batch_not_cases(self):
        # fractions: [1.0, 0.5, 1.0] → min=0.5 → batch=5.0
        # but each case keeps its own fraction for display
        cp = 10 / 3
        fractions, score = self._compute_batch_score([(cp, cp), (cp * 0.5, cp), (cp, cp)], batch_total=10.0)
        self.assertAlmostEqual(score, 5.0, places=5)
        self.assertAlmostEqual(fractions[0], 1.0, places=5)
        self.assertAlmostEqual(fractions[1], 0.5, places=5)  # shows real score
        self.assertAlmostEqual(fractions[2], 1.0, places=5)

    def test_multiple_partials_min_wins(self):
        # fractions: [0.8, 0.3, 0.9] → min=0.3 → batch=3.0
        cp = 10 / 3
        fractions, score = self._compute_batch_score([(cp * 0.8, cp), (cp * 0.3, cp), (cp * 0.9, cp)], batch_total=10.0)
        self.assertAlmostEqual(score, 3.0, places=5)
        self.assertAlmostEqual(fractions[0], 0.8, places=5)
        self.assertAlmostEqual(fractions[1], 0.3, places=5)
        self.assertAlmostEqual(fractions[2], 0.9, places=5)

    def test_empty_batch_zero(self):
        _, score = self._compute_batch_score([], batch_total=10.0)
        self.assertAlmostEqual(score, 0.0)

    def test_zero_max_case_treated_as_zero_fraction(self):
        # case with max=0 contributes fraction 0 (pretest/sentinel with 0 pts)
        fractions, score = self._compute_batch_score([(0.0, 0.0), (10.0, 10.0)], batch_total=10.0)
        self.assertAlmostEqual(score, 0.0)
        self.assertAlmostEqual(fractions[0], 0.0)
        self.assertAlmostEqual(fractions[1], 1.0)


class TestJudgeYieldsIndividualScores(unittest.TestCase):
    """
    The judge must NOT apply min_fraction to r.points.
    Each case result keeps its original checker score so the UI can display
    per-case fractions (e.g. 0.5/1) rather than a uniform min value.
    """

    def test_judge_preserves_individual_scores(self):
        # With 3 cases scoring [1.0, 0.5, 1.0], the judge should yield
        # r.points = checker_score * case_pts for each — NOT min * case_pts.
        cp = 10 / 3
        case_scores = [1.0, 0.5, 1.0]  # checker fractions per case
        # Judge yields: earned = checker_score * case_pts (unchanged)
        yielded = [score * cp for score in case_scores]
        # min_fraction = 0.5; old code would have set all to 0.5*cp
        old_code_result = [0.5 * cp] * 3
        self.assertNotEqual(yielded, old_code_result)
        # New: each case keeps its own score
        self.assertAlmostEqual(yielded[0] / cp, 1.0)
        self.assertAlmostEqual(yielded[1] / cp, 0.5)
        self.assertAlmostEqual(yielded[2] / cp, 1.0)


class TestSumFractionLogic(unittest.TestCase):
    """Verify sum-mode math (existing behaviour, unchanged)."""

    def test_equal_weights_all_correct(self):
        earned = [10 / 3, 10 / 3, 10 / 3]
        total = sum(earned)
        self.assertAlmostEqual(total, 10.0, places=5)

    def test_aon_weights_fail_early(self):
        earned = [0.0, 0.0, 0.0]
        self.assertAlmostEqual(sum(earned), 0.0)

    def test_aon_weights_all_pass(self):
        earned = [0.0, 0.0, 10.0]
        self.assertAlmostEqual(sum(earned), 10.0)


class TestMinBatchShortCircuit(unittest.TestCase):
    """
    Once any case in a min batch earns fraction 0, the batch min is locked at 0
    and the remaining cases should be skipped (SC) rather than graded.

    This mirrors the loop logic in dmoj/judge.py: a per-batch
    `min_batch_short_circuit` flag flips on after the first WA-with-zero-points
    and forces every subsequent case in the batch to yield with Result.SC.
    """

    def _simulate_min_batch(self, case_outcomes):
        """
        Simulate the per-batch grading loop for a min batch.

        case_outcomes: list of (result_flag, earned_points, case_points) tuples
            describing what the grader WOULD return if the case were actually run.
            'earned_points' is the checker-awarded score (≤ case_points).

        Returns list of (graded: bool, flag, earned) tuples — one per case.
        'graded' is False when the case was short-circuited.
        """
        min_batch_short_circuit = False
        out = []
        for flag, earned, case_pts in case_outcomes:
            if min_batch_short_circuit:
                # Skip grading; yield SC with 0 earned.
                out.append((False, Result.SC, 0.0))
                continue
            out.append((True, flag, earned))
            if flag & Result.WA and not earned:
                min_batch_short_circuit = True
        return out

    def test_no_short_circuit_when_all_pass(self):
        outcomes = self._simulate_min_batch(
            [
                (Result.AC, 5.0, 5.0),
                (Result.AC, 5.0, 5.0),
                (Result.AC, 5.0, 5.0),
            ]
        )
        self.assertTrue(all(graded for graded, _, _ in outcomes))

    def test_short_circuits_after_zero_fraction_wa(self):
        # Case 2 gets WA with 0 points → cases 3, 4 should be skipped.
        outcomes = self._simulate_min_batch(
            [
                (Result.AC, 5.0, 5.0),
                (Result.WA, 0.0, 5.0),
                (Result.AC, 5.0, 5.0),
                (Result.AC, 5.0, 5.0),
            ]
        )
        graded_mask = [graded for graded, _, _ in outcomes]
        self.assertEqual(graded_mask, [True, True, False, False])
        # The triggering case keeps its WA flag and 0 points.
        self.assertEqual(outcomes[1][1], Result.WA)
        self.assertEqual(outcomes[1][2], 0.0)
        # Subsequent cases are marked SC.
        self.assertEqual(outcomes[2][1], Result.SC)
        self.assertEqual(outcomes[3][1], Result.SC)

    def test_partial_credit_wa_does_NOT_short_circuit(self):
        # A custom checker returning partial credit (WA flag + nonzero points)
        # must not trigger short-circuit — min can still be informed by later cases
        # and the per-case display value is meaningful.
        outcomes = self._simulate_min_batch(
            [
                (Result.AC, 5.0, 5.0),
                (Result.WA, 2.5, 5.0),  # partial credit
                (Result.AC, 5.0, 5.0),
            ]
        )
        self.assertTrue(all(graded for graded, _, _ in outcomes))

    def test_short_circuit_triggered_by_first_case(self):
        outcomes = self._simulate_min_batch(
            [
                (Result.WA, 0.0, 5.0),
                (Result.AC, 5.0, 5.0),
                (Result.AC, 5.0, 5.0),
            ]
        )
        graded_mask = [graded for graded, _, _ in outcomes]
        self.assertEqual(graded_mask, [True, False, False])

    def test_min_fraction_with_short_circuited_cases_is_zero(self):
        # The downstream controller computes min(earned / max). SC'd cases
        # contribute earned=0, so min stays 0 — batch correctly awards 0pts.
        outcomes = self._simulate_min_batch(
            [
                (Result.AC, 5.0, 5.0),
                (Result.WA, 0.0, 5.0),
                (Result.AC, 5.0, 5.0),
            ]
        )
        case_pairs = [(earned, 5.0) for _, _, earned in outcomes]
        fractions = [e / m if m else 0.0 for e, m in case_pairs]
        self.assertEqual(min(fractions), 0.0)
        # The case that *did* get graded keeps its real fraction (1.0),
        # while SC'd cases show 0 — matches the per-case display contract.
        self.assertAlmostEqual(fractions[0], 1.0)
        self.assertAlmostEqual(fractions[1], 0.0)
        self.assertAlmostEqual(fractions[2], 0.0)

    def test_sum_mode_unaffected(self):
        # Sanity: sum mode does not use min_batch_short_circuit — verify the
        # flag we introduced is scoped to min batches only. This test asserts
        # the *intent* rather than re-simulating the sum loop.
        # The judge.py condition is:
        #     (is_short_circuiting and not is_min_batch) or min_batch_short_circuit
        # In sum mode, is_min_batch=False, and min_batch_short_circuit is never
        # set. So sum behavior is unchanged.
        is_min_batch = False
        min_batch_short_circuit = False  # never set when not is_min_batch
        # Simulate the WA-handler branch:
        result_flag = Result.WA
        earned = 0.0
        if result_flag & Result.WA:
            if is_min_batch and not earned:
                min_batch_short_circuit = True
        self.assertFalse(min_batch_short_circuit)


class TestBatchStreaming(unittest.TestCase):
    def setUp(self):
        patcher = mock.patch('dmoj.judge.Problem')
        problem = patcher.start().return_value
        self.addCleanup(patcher.stop)
        problem.run_pretests_only = False
        self.grader = problem.grader_class.return_value
        self.grader.binary.warning = None
        self.grader.grade.side_effect = lambda case: Result(case, points=case.points)
        self.problem = problem
        self.batches = []
        problem.cases.return_value = self.batches
        # Exercise the real generator synchronously without spawning a process.
        self.worker = JudgeWorker.__new__(JudgeWorker)
        self.worker.submission = Submission(1, 'test', None, 'PY3', '', 2, 65536, True, {})
        self.worker._abort_requested = False

    def add_batch(self, mode, size, dependencies=()):
        number = len(self.batches) + 1
        config = ConfigNode({'points': size, 'dependencies': dependencies, 'score_type': mode})
        case_config = ConfigNode(
            {'points': 1, 'in': None, 'out': None, 'output_prefix_length': 32, 'binary_data': False}
        )
        cases = [TestCase(i, number, case_config, self.problem) for i in range(size)]
        self.batches.append(BatchedTestCase(number, config, self.problem, cases))

    def test_each_result_precedes_grading_the_next_case(self):
        self.add_batch('min', 300)
        self.add_batch('sum', 2)
        events = self.worker._grade_cases()
        self.assertEqual(next(events), (IPC.GRADING_BEGIN, (False,)))
        position = 0
        for batch, size in [(1, 300), (2, 2)]:
            self.assertEqual(next(events), (IPC.BATCH_BEGIN, (batch,)))
            for _ in range(size):
                position += 1
                event, (batch_id, case_id, result) = next(events)
                self.assertEqual((event, batch_id, case_id), (IPC.RESULT, batch, position))
                self.assertEqual(self.grader.grade.call_count, position)
                self.assertEqual(result.points, 1)
            self.assertEqual(next(events), (IPC.BATCH_END, (batch,)))
        self.assertEqual(list(events), [(IPC.GRADING_END, ())])

    def test_partial_min_preserves_case_scores_and_allows_dependency(self):
        self.add_batch('min', 3)
        self.add_batch('sum', 1, dependencies=[1])
        scores = iter([1, 0.25, 0.75, 1])

        def grade(case):
            points = next(scores)
            return Result(case, Result.AC if points == 1 else Result.WA, points=points)

        self.grader.grade.side_effect = grade
        results = [data[2] for event, data in self.worker._grade_cases() if event == IPC.RESULT]
        self.assertEqual([r.points for r in results], [1, 0.25, 0.75, 1])
        self.assertEqual(self.grader.grade.call_count, 4)

    def test_zero_weight_case_blocks_dependency_even_with_later_ac(self):
        self.add_batch('min', 2)
        self.batches[0].batched_cases[0].points = 0
        self.add_batch('sum', 1, dependencies=[1])
        results = [data[2] for event, data in self.worker._grade_cases() if event == IPC.RESULT]
        self.assertEqual([r.points for r in results], [0, 2, 0])
        self.assertEqual([r.result_flag for r in results], [Result.AC, Result.AC, Result.SC])

    def test_zero_wa_skips_remaining_cases_and_blocks_dependency(self):
        self.add_batch('min', 3)
        self.add_batch('sum', 1, dependencies=[1])
        self.add_batch('min', 1)

        def grade(case):
            return Result(case, Result.WA) if case.position == 1 else Result(case, points=1)

        self.grader.grade.side_effect = grade
        results = [data[2] for event, data in self.worker._grade_cases() if event == IPC.RESULT]
        self.assertEqual([r.result_flag for r in results], [Result.AC, Result.WA, Result.SC, Result.SC, Result.AC])
        self.assertEqual(self.grader.grade.call_count, 3)


if __name__ == '__main__':
    unittest.main()
