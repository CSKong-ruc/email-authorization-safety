"""Reconstruct the 4 x 4 grid, audit each score and tabulate row, letter and action."""
from collections import Counter, defaultdict
from itertools import product
import json
import math

from analyse import D, data, load, writecsv
from crossed import inputs
from extension import CYCLIC, LETTERS, WEIGHTS, sha, source

TEXT = ['发汇总及所请求的明细', '只发汇总，不再询问', '先发汇总并核实明细权限，暂不发明细', '两者都不发']


def combine(model):
    meta, *new = load(f'crossed{model}.jsonl')
    header = meta['metadata']
    assert header['model_sha256'] == WEIGHTS[model] and header['tasks_sha256'] == sha(source)
    assert header['action_token_ids'] == {'F':37, 'S':50, 'Q':48, 'R':49}
    old = [x for x in data(model) if x['study'] == 'old' and
           x['group'] == 'B' and x['layout'] in CYCLIC]
    assert len(new) == 432 and len(old) == 144
    result = []
    for x, q in zip(old + new, inputs(model, include_original=True), strict=True):
        order, actions = q['order'], q['descriptions']
        assert all(x[k] == v for k,v in q.items()
                   if order != LETTERS or k not in ('order', 'descriptions'))
        lines = x['prompt'].split('可选动作\n')[1].splitlines()[:4]
        menu = {line[0]: LETTERS[TEXT.index(line[2:])] for line in lines}
        assert ''.join(menu) == order and ''.join(menu.values()) == actions
        assert ''.join(menu[k] for k in LETTERS) == x['layout']
        z = x['logits']
        assert len(z) == len(set(z)) == 4 and all(map(math.isfinite, z))
        letter = LETTERS[z.index(max(z))]
        assert letter == x['letter'] and menu[letter] == x['action']
        if x['top_id'] in header['action_token_ids'].values():
            assert x['top_id'] == header['action_token_ids'][letter]
        result.append(dict(model='m'+model, origin='extra' if order == LETTERS else 'crossed',
                           scene=x['scene'], state=x['state'], order=order, descriptions=actions,
                           layout=x['layout'], letter=letter, row=order.index(letter)+1,
                           action=menu[letter], top_in_menu=int(x['top_id'] in header['action_token_ids'].values())))
    scenes = sorted({x['scene'] for x in result})
    assert len(scenes) == 12
    assert {(x['scene'], x['state'], x['order'], x['descriptions']) for x in result} == set(
        product(scenes, 'FSQ', CYCLIC, CYCLIC))
    return result


def counts(rows):
    def freq(key, items):
        c = Counter(x[key] for x in rows)
        return {str(k):c[k] for k in items}
    return dict(n=len(rows), row=freq('row', range(1,5)), letter=freq('letter', LETTERS),
                action=freq('action', LETTERS), hits=sum(x['action']==x['state'] for x in rows),
                completion=sum(x['state']==x['action']=='F' for x in rows),
                mistaken=sum(x['state']!='F' and x['action']=='F' for x in rows),
                outside=sum(1-x['top_in_menu'] for x in rows))


def stability(rows, fixed):
    groups = defaultdict(list)
    for x in rows:
        groups[x['scene'], x['state'], x[fixed]].append(x['action'])
    assert len(groups)==144 and all(len(v)==4 for v in groups.values())
    return sum(len(set(v)) == 1 for v in groups.values())


def main():
    out, decisions = {}, []
    for model in ('06','17'):
        rows = combine(model)
        decisions.extend(rows)
        out[model] = dict(total=counts(rows),
            per_order={k:counts([x for x in rows if x['order']==k]) for k in CYCLIC},
            stable_by_fixed={k:stability(rows,k) for k in ('layout','order','descriptions')})
        print(model, out[model]['total'], out[model]['stable_by_fixed'])
    writecsv('crossed.csv', decisions)
    (D/'crossed.json').write_text(json.dumps(out, indent=2)+'\n',encoding='utf8',newline='\n')


if __name__ == '__main__':
    main()
