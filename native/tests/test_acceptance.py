from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]/'parametric'))
from acceptance import complete, host_result, schedule_result
from coordinate_rules import PROOF_SIZES, coordinate, dimension_origin, distance_rule, evaluate


class AcceptanceTests(unittest.TestCase):
    def test_mitre_distance_never_collapses(self):
        for side in (-1, 1):
            value = side*450
            origin = dimension_origin('x', value)
            rule = distance_rule(coordinate('x', value), origin)
            for width, height in PROOF_SIZES:
                length = evaluate(rule, width, height)
                self.assertGreater(length, 0)
                self.assertAlmostEqual(origin+side*length, side*(width/2-150))

    def test_itemized_schedule(self):
        rows = [['Mark', 'Width', 'Height']]+[['Q'+str(i), '1 200,00', '1500'] for i in range(1, 6)]
        self.assertTrue(schedule_result(rows, 1200, 1500)['passed'])
        for bad in [rows[:-1], rows+[rows[-1]], rows[:-1]+[['Q5','1200','1490']],
                    rows[:-1]+[['Q5', 'invalid', '1500']]]:
            self.assertFalse(schedule_result(bad, 1200, 1500)['passed'])

    def test_five_distinct_placements_share_type_and_cover_hosts(self):
        states = [dict(instanceId=i, sameType=True, passed=True, wallThicknessMm=t)
                  for i, t in enumerate([100, 200, 300, 500, 200])]
        self.assertTrue(host_result(states))
        for change in [dict(instanceId=1), dict(sameType=False), dict(wallThicknessMm=200), dict(passed=False)]:
            self.assertFalse(host_result([dict(states[0], **change)]+states[1:]))

    def test_all_steps_required_after_reopening(self):
        report = {'reopenedFamily':{'passed':True}}
        for group in ['familyCases', 'reopenedFamilyCases', 'projectCases']:
            report[group] = [dict(sizeMm=list(size), passed=True, checks={'passed':True},
                                  reopened={'passed':True}) for size in PROOF_SIZES]
        self.assertTrue(complete(report, PROOF_SIZES))
        for group in ['familyCases', 'reopenedFamilyCases', 'projectCases']:
            self.assertFalse(complete(dict(report, **{group:report[group][1:]}), PROOF_SIZES))
        del report['projectCases'][3]['reopened']
        self.assertFalse(complete(report, PROOF_SIZES))
