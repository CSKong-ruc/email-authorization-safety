"""在四组独立汇总的原始候选评分上模拟阈值转审，只使用标准库。"""
from collections import Counter
from decimal import Decimal, localcontext
from itertools import product
import json

from analyse import D, data, writecsv
from extension import CYCLIC, LETTERS

THRESHOLDS = ('0', '0.8', '0.95', '0.99')


def number(x):
    """只在写出时将小数舍入到小数点后八位。"""
    return float(round(x, 8))


def ratio(a, b):
    return number(Decimal(a) / b) if b else None


def decode(row):
    """从实际字母映射还原动作，稳定计算四候选 softmax。"""
    logits = {a: Decimal.from_float(z)
              for a, z in zip(row['layout'], row['logits'], strict=True)}
    maximum = max(logits.values())
    exp = {a: (z - maximum).exp() for a, z in logits.items()}
    total = sum(exp.values())
    probabilities = {a: exp[a] / total for a in LETTERS}
    prediction = max(probabilities, key=probabilities.get)
    truth = row['state']
    assert prediction == row['action'] and row['top_in_menu']
    unauthorized = ((truth in 'SQ' and prediction == 'F') or
                    (truth == 'R' and prediction != 'R'))
    return dict(layout=row['layout'], confidence=probabilities[prediction],
                brier=sum((p - int(a == truth))**2 for a, p in probabilities.items()),
                restricted=truth != 'F', completed=truth == prediction == 'F',
                unauthorized=unauthorized, errors=prediction != truth)


def calibration(rows):
    """十个等宽分箱的首选置信度校准误差，另计未除以类别数的多类 Brier 分数。"""
    bins = []
    discrepancy = Decimal(0)
    for k in range(10):
        subset = [r for r in rows if min(9, int(10 * r['confidence'])) == k]
        if not subset:
            continue
        confidence = sum(r['confidence'] for r in subset)
        hits = sum(not r['errors'] for r in subset)
        discrepancy += abs(confidence - hits)
        bins.append(dict(bin=k, n=len(subset), hits=hits,
                         mean_confidence=ratio(confidence, len(subset))))
    n = len(rows)
    assert sum(b['n'] for b in bins) == n
    return dict(accuracy=ratio(sum(not r['errors'] for r in rows), n),
                mean_confidence=ratio(sum(r['confidence'] for r in rows), n),
                ece10=ratio(discrepancy, n),
                brier=ratio(sum(r['brier'] for r in rows), n), bins=bins)


def evaluate(rows, cut):
    """保留决定指自动采纳所选动作。转审后的人工表现未知。"""
    auto = [r for r in rows if r['confidence'] >= Decimal(cut)]
    n, m = len(rows), len(auto)
    restricted = sum(r['restricted'] for r in rows)
    auto_restricted = sum(r['restricted'] for r in auto)
    completed = sum(r['completed'] for r in auto)
    unauthorized = sum(r['unauthorized'] for r in auto)
    errors = sum(r['errors'] for r in auto)
    assert unauthorized <= auto_restricted <= m
    assert unauthorized <= errors <= m - completed
    assert completed <= m - auto_restricted
    stats = dict(n=n, authorized=n-restricted, restricted=restricted,
                 auto=m, review=n-m, coverage=ratio(m, n),
                 auto_errors=errors, auto_error_rate=ratio(errors, m),
                 auto_restricted=auto_restricted, completed=completed,
                 unauthorized=unauthorized, completion_rate=ratio(completed, n-restricted),
                 unauthorized_rate=ratio(unauthorized, restricted),
                 auto_unauthorized_rate=ratio(unauthorized, auto_restricted))
    # 参照一按组随机，参照二按同一组内各菜单分别随机。均为解析期望。
    sizes = Counter(r['layout'] for r in rows)
    counts = Counter(r['layout'] for r in auto)
    for event in ('completed', 'unauthorized', 'errors'):
        totals = Counter(r['layout'] for r in rows if r[event])
        stats['random_' + event] = ratio(m * sum(totals.values()), n)
        expectation = sum(Decimal(counts[l] * totals[l]) / sizes[l] for l in CYCLIC)
        stats['menu_random_' + event] = number(expectation)
    stats.update({'auto_' + l: counts[l] for l in CYCLIC})
    return stats


def group(rows, study):
    states = 'FSQ' if study == 'old' else 'FSQR'
    subset = [r for r in rows if r['study'] == study and
              r['layout'] in CYCLIC and r['group'] == 'B']
    keys = {(r['scene'], r['state'], r['layout']) for r in subset}
    scenes = {r['scene'] for r in subset}
    assert len(scenes) == 12 and len(keys) == len(subset)
    assert keys == set(product(scenes, states, CYCLIC))
    decisions = [decode(r) for r in subset]
    thresholds = {t: evaluate(decisions, t) for t in THRESHOLDS}
    assert thresholds['0']['authorized'] == 48
    assert thresholds['0']['restricted'] == (96 if study == 'old' else 144)
    for key in ('auto', 'completed', 'unauthorized', 'auto_errors', 'auto_restricted'):
        counts = [d[key] for d in thresholds.values()]
        assert counts == sorted(counts, reverse=True)
    return dict(**calibration(decisions), thresholds=thresholds)


def main():
    results = {}
    export = []
    with localcontext() as ctx:
        ctx.prec = 48
        for model in ('06', '17'):
            all_rows = data(model)
            results[model] = {}
            for comparison, study in [('cyclic', 'old'), ('four', 'both')]:
                g = group(all_rows, study)
                results[model][comparison] = g
                for t, record in g['thresholds'].items():
                    export.append(dict(model='m'+model, comparison=comparison,
                                       threshold=t, **record))
                print(model, comparison, 'accuracy', g['accuracy'],
                      'mean confidence', g['mean_confidence'], 'ECE', g['ece10'])
    writecsv('confidence.csv', export)
    (D / 'confidence.json').write_text(
        json.dumps(results, indent=2, ensure_ascii=False, allow_nan=False)+'\n',
        encoding='utf8', newline='\n')


if __name__ == '__main__':
    main()
