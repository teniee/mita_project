"""Every figure and every day in the film against MITA's own answers (data/plan.json)."""
import json, os, re, sys; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); sys.path.insert(0, H + '/sh'); import plan as P
M = json.load(open(H + '/data/plan.json')); J = open(H + '/film/film.js', encoding='utf8').read(); n = 0
def ok(c, what):
    global n; n += 1; assert c, what
bill = {b['name']: (int(b['date'][-2:]), float(b['amount'])) for b in M['bills']}; day = {n: d for n, a, d, *_ in P.ITEMS}; per = {int(d['date'][-2:]): d for d in M['before']}; aft = {int(d['date'][-2:]): d for d in M['after']}
SHOWN = re.findall(r"one\('(\w+)', (\d+), '([^']+)', '\$([\d,.]+)'", J); NAME = {'Power': 'Power', 'Rent': 'Rent', 'Phone': 'Phone', 'Car insurance': 'Car insurance', 'Car loan': 'Car loan'}; print(SHOWN); ok(len(SHOWN) == 5 == len(bill), 'five bills')
for thing, d, name, amt in SHOWN: ok(bill[NAME[name]] == (int(d), float(amt.replace(',', ''))), name); ok(day[thing] == int(d), thing + ' lies on its day')
KIND = {'my:Coffee and treats': ('Little treats', 'mug donut cupcake cookie'), 'my:Fun Friday': ('Fun Friday', 'popcorn gamepad tickets headphones'), 'my:Groceries': ('Groceries', 'bag eggs tomatoes avocado'), 'my:Dining out': ('Dinner out', 'burger pizza sushi onigiri')}
lies = {}; [lies.setdefault(d, []).append(n) for n, a, d, *_ in P.ITEMS]; lies.setdefault(P.SUSHI['day'], []).append('sushi'); seen = set()
for d in range(1, 29):
    pu = per[d]['purchases']; ok(len(pu) == 1, f'day {d} has one planned purchase'); label, things = KIND[pu[0]['category']]; got = [x for x in lies[d] if x in things.split()]; ok(len(got) == 1, f'day {d}: {lies[d]}'); m = re.search(r"'" + label + r"', '\$(\d+)'", J); ok(m and float(m[1]) == float(pu[0]['planned']), f'{label} {m and m[1]} / {pu[0]["planned"]}'); seen.add((label, m[1]))
    rest = [x for x in lies[d] if x not in things.split()]; ok(len(rest) == (d in [b[0] for b in bill.values()]), f'day {d} bills {rest}')
print(sorted(seen)); ok('money(v)' in J and 'Math.round(500 * n)' in J and float(M['savings']) == 500, 'savings')
ok(float(M['dinner']['amount']) == 84 and M['dinner']['date'][-2:] == '20' and "'Big dinner', '$84'" in J, 'dinner'); mv = aft[20]['paid_here'][0]; ok(float(mv['amount']) == 24 and mv['planned_for'][-2:] == '27' and 'Math.round(24 * u)' in J, 'moved 24 from the 27th'); ok(float(aft[27]['planned_scheduled']) == 36 == 60 - 24 and 60 + 24 == 84, '36 stay'); ok(P.SLIDE == 24 / 60, 'the wall moves two fifths'); ok(M['before'][0]['date'] == '2027-02-01' and len(per) == 28, 'four whole weeks')
import datetime; ok(datetime.date(2027, 2, 1).weekday() == 0, 'starts on a Monday'); print('all', n, 'comparisons agree')
