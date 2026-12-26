"""Acceptance checks that can also be exercised outside Revit."""

def schedule_result(rows, width, height):
    marks = ['Q'+str(i) for i in range(1, 6)]
    data = [row for row in rows if row and row[0] in marks]
    def parse(value):
        return float(value.replace(' ', '').replace(u'\u00a0', '').replace(',', '.'))
    try:
        passed = sorted(row[0] for row in data) == marks and all(
            len(row) == 3 and abs(parse(row[1])-width) < .1 and abs(parse(row[2])-height) < .1
            for row in data)
    except (ValueError, TypeError, AttributeError):
        passed = False
    return {'cells':rows, 'passed':passed}

def host_result(states):
    return (len(states) == 5 and len(set(s['instanceId'] for s in states)) == 5
            and all(s['passed'] and s['sameType'] and abs(s['wallThicknessMm']-expected) < .1
                    for s, expected in zip(states, [100, 200, 300, 500, 200])))

def complete(report, sizes):
    for group in ['familyCases', 'reopenedFamilyCases', 'projectCases']:
        cases = report.get(group, [])
        if [case['sizeMm'] for case in cases] != [list(size) for size in sizes]:
            return False
        if not all(case['passed'] and case['checks']['passed'] for case in cases):
            return False
    return (report['reopenedFamily']['passed'] and
            all(case.get('reopened', {}).get('passed') for case in report['projectCases']))
