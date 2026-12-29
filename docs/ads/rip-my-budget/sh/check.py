"""check.py film.mp4 [mix.wav]: the sums against what MITA answered (plan/month.json), and the words of the paid version; then the file itself with look() of the-23rd-is-calling"""
import importlib.util, json, os, re, sys; H = os.path.dirname(os.path.dirname(os.path.abspath(__file__))); s = importlib.util.spec_from_file_location('check23', H + '/../the-23rd-is-calling/sh/check.py'); C = importlib.util.module_from_spec(s); s.loader.exec_module(C)
def sums():
    P = json.load(open(H + '/plan/month.json')); code = open(H + '/film/scenes.js').read() + open(H + '/film/parts.js').read(); b, a = P['before'], P['after']; day = lambda v, d: v['days']['2027-02-%02d' % d]; n = lambda x: float(x or 0)
    now = int(P['today'][-2:]); over = n(day(a, now)['spent']) - n(day(b, now)['planned']); moved = {int(d[-2:]): n(a['days'][d]['planned']) - n(b['days'][d]['planned']) for d in b['days'] if a['days'][d] != b['days'][d]}; dated = sum(n(v['planned']) for v in b['days'].values()); S = b['summary']
    rows = {k: float(v) for k, v in re.findall(r"row\('(\w+)', '\$(\d+)'", code)}; signs = set(re.findall(r"'([+−✓] ?\$\d+)'", code))
    fact = {'it is the 6th': now == 6 and "leaf(906" in code and "'6', { head: 'FEB'" in code, 'over by': over, 'days that change': moved, 'rent': n(day(a, 1)['planned']), 'savings kept': n(a['savings_held']), 'left to spend': (n(b['left_to_spend']), n(a['left_to_spend']))}
    ok = fact['it is the 6th'] and over == 20 and moved == {6: 20., 13: -20.} and signs == {'+$20', '−$20', '✓ $20'} and rows == {'Rent': fact['rent'], 'Savings': fact['savings kept']} and b['savings_held'] == a['savings_held'] and b['bills_held'] == a['bills_held'] and dated + n(S['set_aside_planned']) == n(S['total_planned']) == n(S['stated_monthly_income']) and n(b['left_to_spend']) - n(a['left_to_spend']) == n(P['recorded']['amount'])
    print(fact, '| shown', sorted(signs), rows, '| dated', dated, '+ savings', S['set_aside_planned'], '= income', S['stated_monthly_income'], '|', 'right' if ok else 'WRONG'); return [] if ok else ['sums']
def paid():   # no word about death where ADS is set: neither in the picture nor in the voice
    code = open(H + '/film/scenes.js').read(); T = importlib.util.spec_from_file_location('phones', H + '/sh/phones.py'); sys.path.insert(0, H + '/sh'); M = importlib.util.module_from_spec(T)
    try: T.loader.exec_module(M); said = {k: v for k, v in M.TEXT.items() if k not in ('b1', 'v2')}
    except ImportError: said = {}
    pairs = re.findall(r"ADS \? (?:say\('b1s', \[)?'([^']*)'(?:, '([^']*)')?|if \(ADS\) say\('b1s', \['([^']*)', '([^']*)'\]", code); words = ' '.join(' '.join(p) for p in pairs) + ' ' + ' '.join(map(str, said.values())); hit = re.findall(r'\b(?:dead|death|die|dies|died|kill\w*|suicid\w*)\b', words, re.I)
    print('paid version:', [' '.join(filter(None, p)) for p in pairs], '| lines looked at', len(said), '|', 'no such word' if not hit else hit); return ['words of the paid version'] if hit or not pairs else []
if __name__ == '__main__':
    bad = sums() + paid() + C.look(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else None, json.loads(re.search(r'\{.*\}', open(H + '/film/tl.js').read(), re.S).group(0))['dur']); print('RESULT', 'PASS' if not bad else 'LOOK AT ' + ', '.join(bad))
