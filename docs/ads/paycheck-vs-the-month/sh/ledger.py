"""every amount a viewer can see adds up to the cent: the blows of round one, and the plan of round two"""
import json, os, re; from fractions import Fraction as Q
AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'
tl = json.load(open(AD + 'film/tl.json'), parse_float=Q, parse_int=Q); s = open(AD + 'film/data.js', encoding='utf8').read()
P = json.JSONDecoder().raw_decode(s, re.search(r'PLAN\s*=\s*', s).end())[0]; left, day = Q('4200'), Q(0)
for beat, name, amount, d in tl['hits']:
    assert d >= day, 'days run backwards'; day = d; left -= amount; print(f'day {int(d):2d} {name:22s} -{float(amount):9,.2f} -> {float(left):9,.2f}'); assert left >= 0
assert left == 0, 'round one does not end at zero'
q = {k: Q(v) for k, v in P.items() if isinstance(v, str)}; days = {k: sum(Q(d['amt']) for d in P['days'] if d['kind'] == k) for k in ('bill', 'buy')}
assert q['bills'] + q['savings'] + q['everyday'] + q['rest'] == q['income'] == Q('4200'); assert days['bill'] == q['bills'], days; assert days['buy'] + q['flex'] == q['everyday'], 'dated purchases and the monthly limits without dates (gas, clothing) make up the everyday money'
a, b = map(Q, P['sat']); assert q['left23a'] - q['dinner'] == q['left23b']; assert q['dinner'] - a == a - b, 'the next Saturday must give back exactly the difference'
print('plan', {k: float(v) for k, v in q.items()}, 'Saturday', float(a), '->', float(b)); print('PASS')
