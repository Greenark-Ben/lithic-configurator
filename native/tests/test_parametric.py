from pathlib import Path
import ast
import importlib.util
import math
import sys
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT/'native/parametric'))
from coordinate_rules import BASE_SIZE, PROOF_SIZES, check_size, coordinate, distance_rule, evaluate, formula, shifted_plans

def load_contract():
    spec = importlib.util.spec_from_file_location('parametric_contract', ROOT/'public/native/contract.py')
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module

class ParametricRulesTests(unittest.TestCase):
    def test_bounds_follow_source_geometry_without_scaling_sections(self):
        import json
        source = json.loads((ROOT/'public/native/afkc-source.json').read_text())
        contract = load_contract()
        baseline = contract.native_specs(source, *BASE_SIZE)
        for width, height in PROOF_SIZES:
            targets = {part['id']:part for part in contract.native_specs(source, width, height)}
            for part in baseline:
                target = targets[part['id']]
                for axis, index in [('x',0), ('y',2), ('z',1)]:
                    for side in [-1,1]:
                        old = part['position'][index]+side*part['size'][index]/2
                        expected = target['position'][index]+side*target['size'][index]/2
                        actual = evaluate(coordinate(axis,old),width,height)
                        with self.subTest(size=(width,height), part=part['id'], axis=axis, side=side):
                            self.assertAlmostEqual(actual, expected, places=6)
    def test_negative_side_uses_positive_dimension_distance(self):
        rule = distance_rule(coordinate('x',-546.5),0)
        self.assertEqual(formula(rule),'0.5 * Width - 53.5 mm')
        self.assertAlmostEqual(evaluate(rule,900,1200),396.5)
        self.assertEqual(formula(distance_rule(coordinate('z',0),-100)),'100 mm')
    def test_depth_and_source_offsets_stay_fixed(self):
        for width,height in PROOF_SIZES:
            self.assertEqual(evaluate(coordinate('y',62.5),width,height),62.5)
            self.assertAlmostEqual(width/2-evaluate(coordinate('x',559.5),width,height),40.5)
            self.assertAlmostEqual(height-evaluate(coordinate('z',1446.5),width,height),53.5)
    def test_plan_coordinates_move_without_changing_depth_style_or_count(self):
        plans={'fine':[['Frame',[[-600,-52.5],[-546.5,-52.5]]],['Glazing',[[-546.5,37.5],[546.5,37.5]]]]}
        shifted=shifted_plans(plans,900,1200)
        self.assertEqual(shifted,{'fine':[['Frame',[[-450.0,-52.5],[-396.5,-52.5]]],['Glazing',[[-396.5,37.5],[396.5,37.5]]]]})
    def test_rejects_nonfinite_boolean_and_unsupported_sizes(self):
        for size in [(True,1500),(float('nan'),1500),(299,1500),(1200,3001)]:
            with self.assertRaises(ValueError):check_size(*size)
    def test_flex_function_cannot_rebuild_or_move_geometry(self):
        tree=ast.parse((ROOT/'native/parametric/proof.py').read_text())
        function=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='set_family_size')
        calls=[n.func.attr if isinstance(n.func,ast.Attribute) else n.func.id for n in ast.walk(function) if isinstance(n,ast.Call)]
        self.assertEqual(calls.count('Set'),2)
        self.assertIn('Regenerate',calls)
        self.assertFalse(any(name in calls for name in ['NewExtrusion','NewSweep','Delete','LoadFamily','SetGeometryCurve','MoveElement','create_forms']))
    def test_pending_candidate_does_not_change_the_accepted_native_source(self):
        # Existing accepted-source hash tests remain authoritative and unchanged.
        self.assertNotIn('parametric', (ROOT/'public/native/contract.py').read_text())
        self.assertIn("'nativeParameterFlex':False",(ROOT/'native/parametric/proof.py').read_text())

if __name__ == '__main__':unittest.main()
