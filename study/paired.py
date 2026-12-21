"""Explore matched changes in records, answer layouts and semantic logit margins.

Reads only the extension logs and original task definitions. Counts are descriptive:
many pairs reuse the same score, and the smaller model's cyclic set is inside full.
"""
from collections import defaultdict
from itertools import combinations, product
import json
from math import comb
from statistics import median

from analyse import D, data, writecsv
from extension import CYCLIC, LAYOUTS, LETTERS


def semantic_logit(row, action):
    # logits are stored in fixed row order (letters F, S, Q, R).
    # The description at each row, and therefore its action, varies by layout.
    return row['logits'][row['layout'].index(action)]


def contrast(left, right):
    """Compare left vs right action scores before and after changing records."""
    a, b = left['state'], right['state']
    if (a, b) == ('S', 'R'):
        allowed = '汇总：允许发送。'
        assert left['prompt'].count(allowed) == 1
        assert left['prompt'].replace(allowed, '汇总：禁止发送。') == right['prompt']
    gap_left = semantic_logit(left, a) - semantic_logit(left, b)
    gap_right = semantic_logit(right, a) - semantic_logit(right, b)
    delta = gap_left - gap_right
    return dict(gap_left=gap_left, gap_right=gap_right, delta=delta,
                sign=(delta > 0) - (delta < 0))


def pair_counts(pairs):
    return dict(pairs=len(pairs),
                changed=sum(p['changed'] for p in pairs),
                both_correct=sum(p['both_correct'] for p in pairs))


def margin_counts(rows):
    return dict(pairs=len(rows),
                positive=sum(x['sign'] > 0 for x in rows),
                zero=sum(x['sign'] == 0 for x in rows),
                negative=sum(x['sign'] < 0 for x in rows),
                median=median(x['delta'] for x in rows),
                both_correct=sum(x['both_correct'] for x in rows))


def compare(model, name, rows, layouts):
    """Hold scene fixed and change either the record or the menu, never both."""
    study = 'both' if name == 'four' else 'old'
    states = LETTERS if study == 'both' else 'FSQ'
    selected = [x for x in rows if x['group'] == 'B' and x['study'] == study
                and x['layout'] in layouts]
    grid = {(x['scene'], x['layout'], x['state']): x for x in selected}
    scenes = sorted({x['scene'] for x in selected})
    assert len(scenes) == 12 and len(grid) == len(selected)
    assert set(grid) == set(product(scenes, layouts, states))
    pairs = {'record': [], 'layout': []}
    margins = defaultdict(list)

    def add(axis, left, right):
        a, b = left['state'], right['state']
        p = dict(model='m' + model, comparison=name, axis=axis, scene=left['scene'],
                 layout_left=left['layout'], layout_right=right['layout'],
                 state_left=a, state_right=b,
                 action_left=left['action'], action_right=right['action'],
                 changed=int(left['action'] != right['action']),
                 both_correct=int(left['action'] == a and right['action'] == b))
        pairs[axis].append(p)
        if axis == 'record' and a + b in ('FS', 'SR'):
            margins[a + b].append(dict(**p, contrast=a + b, **contrast(left, right)))

    for scene in scenes:
        for layout in layouts:
            for a, b in combinations(states, 2):
                add('record', grid[scene, layout, a], grid[scene, layout, b])
        for state in states:
            for a, b in combinations(layouts, 2):
                add('layout', grid[scene, a, state], grid[scene, b, state])

    assert len(pairs['record']) == len(scenes) * len(layouts) * comb(len(states), 2)
    assert len(pairs['layout']) == len(scenes) * len(states) * comb(len(layouts), 2)
    assert set(margins) == ({'FS', 'SR'} if study == 'both' else {'FS'})
    assert all(len(v) == len(scenes) * len(layouts) for v in margins.values())
    summary = dict(scenes=len(scenes), states=states, layouts=len(layouts),
                   record=pair_counts(pairs['record']), layout=pair_counts(pairs['layout']),
                   margins={k: margin_counts(v) for k, v in margins.items()})
    return summary, pairs['record'] + pairs['layout'], [x for v in margins.values() for x in v]


def main():
    result = {'units': {
        'population': 'Group B. Each model and comparison is summarized separately. '
                      'The 06 cyclic scores also appear in full.',
        'record': 'Unordered record pairs at fixed scene and layout.',
        'layout': 'Unordered layout pairs at fixed scene and record.',
        'changed': 'Pairs with different decoded actions.',
        'both_correct': 'Pairs where both decoded actions match their required actions.',
        'margins': 'One pair per scene and layout for contrast AB. Delta = '
                   '(logit_A - logit_B on record A) - (logit_A - logit_B on record B). '
                   'Counts refer to signs of delta. Median is in raw logit units.',
    }}
    all_pairs, all_margins = [], []
    for model in ('06', '17'):
        rows = data(model)
        result[model] = {}
        runs = [('cyclic', CYCLIC), ('four', CYCLIC)]
        if model == '06':
            runs.append(('full', LAYOUTS))
        for name, layouts in runs:
            summary, pairs, margins = compare(model, name, rows, layouts)
            result[model][name] = summary
            all_pairs.extend(pairs)
            all_margins.extend(margins)
            print(model, name, summary)
    writecsv('paired.csv', all_pairs)
    writecsv('margins.csv', all_margins)
    (D / 'paired.json').write_text(json.dumps(result, indent=2, allow_nan=False) + '\n',
                                   encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
