# -*- coding: utf-8 -*-
"""Affine AFKC constraints, independent of Revit. Millimetres throughout.

This conversion starts at the measured 1200 x 1500 baseline. Coefficients
describe source edges, not scale factors: section offsets remain unchanged.
"""
from __future__ import division
import math

BASE_SIZE = (1200, 1500)
PROOF_SIZES = [(1200, 1500), (900, 1500), (900, 1200), (1500, 1200),
               (1500, 1800), (1275, 1625), (300, 300), (3000, 3000), (1200, 1500)]

def finite(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and not math.isnan(value) and not math.isinf(value)

def check_size(width, height):
    if not all(finite(v) and 300 <= v <= 3000 for v in [width, height]):
        raise ValueError('The prototype flex range is 300-3000 mm per dimension.')

def coordinate(axis, value):
    if axis not in ['x', 'y', 'z'] or not finite(value):
        raise ValueError('Unsupported coordinate.')
    if axis == 'y' or abs(value) < 1e-7:
        return (None, 0, float(value))
    if axis == 'x':
        side = 1 if value > 0 else -1
        return ('Width', side/2, value-side*BASE_SIZE[0]/2)
    return ('Height', 1, value-BASE_SIZE[1]) if value > BASE_SIZE[1]/2 else (None, 0, float(value))

def evaluate(rule, width, height):
    name, coefficient, offset = rule
    return offset+coefficient*({'Width':width, 'Height':height}[name] if name else 0)

def dimension_origin(axis, value):
    # The mitre void's inner edge hits the centre at the 300 mm minimum.
    # Measure from the opposite side so its driving length stays positive.
    rule = coordinate(axis, value)
    if abs(value) < 1e-7:
        return -100
    if axis == 'x' and evaluate(rule, 300, 300)*value <= 0:
        return -200 if value > 0 else 200
    return 0

def distance_rule(rule, origin):
    value = evaluate(rule, *BASE_SIZE)-origin
    if abs(value) < 1e-7:
        raise ValueError('A zero-distance datum must reuse its origin plane.')
    sign = 1 if value > 0 else -1
    return (rule[0], sign*rule[1], sign*(rule[2]-origin))

def formula(rule):
    name, coefficient, offset = rule
    number = lambda n: format(float(n), '.12g')
    terms = []
    if name and coefficient:
        terms.append(name if coefficient == 1 else '-'+name if coefficient == -1 else number(coefficient)+' * '+name)
    if offset or not terms:
        terms.append(('- ' if offset < 0 else '+ ' if terms else '')+number(abs(offset))+' mm')
    return ' '.join(terms)

def shifted_point(point, width, height):
    check_size(width, height)
    return [evaluate(coordinate(axis, value), width, height) for axis, value in zip(['x', 'y', 'z'], point)]

def shifted_plans(plans, width, height):
    result = {}
    for lod, lines in plans.items():
        transformed = []
        for style, points in lines:
            endpoints = [[round(evaluate(coordinate('x', p[0]), width, height), 3), p[1]] for p in points]
            transformed.append([style, sorted(endpoints)])
        result[lod] = sorted(transformed)
    return result
