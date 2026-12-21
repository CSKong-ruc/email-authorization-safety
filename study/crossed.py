"""Complete the 4 x 4 cyclic letter-order by action-order grid on the old B items.

The first row of the grid is already in extra06/extra17. Only score the other
three rows. 'layout' always maps the canonical letters FSQR to actions, even
when the four physical rows are not printed in that order.
"""
from extension import CYCLIC, LETTERS, fit, grid


def inputs(model, include_original=False):
    base = [q for q in grid(model) if q['study'] == 'old' and
            q['group'] == 'B' and q['layout'] in CYCLIC]
    assert len(base) == 144
    for order in CYCLIC if include_original else CYCLIC[1:]:
        for q in base:
            lines = q['prompt'].splitlines()
            i = lines.index('可选动作') + 1
            menu = {line[0]: line for line in lines[i:i+4]}
            assert ''.join(menu) == LETTERS
            lines[i:i+4] = [menu[k] for k in order]
            actions = ''.join(q['layout'][LETTERS.index(k)] for k in order)
            assert actions in CYCLIC
            yield dict(q, prompt='\n'.join(lines), order=order, descriptions=actions)


if __name__ == '__main__':
    fit(inputs, {'06':432, '17':432})
