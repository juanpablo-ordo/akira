"""Evaluate closed-bar alerts. Input JSON rows [timestamp,open,high,low,close,volume]."""
import argparse
import json
from collections import Counter
from pathlib import Path
from strategy import Bar
from movement import movement


def evaluate(rows):
    counts = Counter()
    index = 13
    while index + 6 < len(rows):
        last = rows[index]
        outcome = movement(rows[index-13:index+1], last.time+300)
        future = rows[index+1:index+7]
        if not outcome or not outcome.side or any(b.time != last.time+j*300 for j,b in enumerate(future,1)):
            index += 1
            continue
        result = 'sin cruce'
        for bar in future:
            up, down = bar.high-last.close, last.close-bar.low
            favorable, adverse = (up,down) if outcome.side>0 else (down,up)
            if max(favorable,adverse) >= outcome.unit:
                if min(favorable,adverse) >= outcome.unit: result = 'ambigua'
                else: result = 'continuación' if favorable>=outcome.unit else 'reversión'
                break
        counts[result] += 1
        index += 7
    return dict(counts)


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('file',type=Path)
    parser.add_argument('--time-unit',choices=('s','ms','ns'),default='s')
    args=parser.parse_args()
    unit={'s':1,'ms':1000,'ns':1000000000}[args.time_unit]
    rows=[Bar(int(t//unit),o,h,l,c,v) for t,o,h,l,c,v in json.loads(args.file.read_text())]
    print(json.dumps({'bars':len(rows),'alerts':evaluate(rows)},ensure_ascii=False,indent=2))
