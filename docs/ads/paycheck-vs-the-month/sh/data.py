"""data.js for the page: timeline, frame lists, mouth timings, the plan MITA computed; and the loose sprites (glove)"""
import sys, os; AD = os.path.dirname(os.path.dirname(os.path.abspath(__file__))) + '/'; PV = AD + '../../chatgpt-app/promo-video/'
import json, sys, os, glob; D = AD; S = D + '../data/story2/'
seq = {os.path.basename(os.path.dirname(p)): json.load(open(p)) for p in glob.glob(D + 'stk/*/index.json')}
for k, v in seq.items():
    if 'at' in v: v['at'] = [round(p * 1e4) for p in v['at']]
cal = lambda f: json.load(open(S + f))['_meta']['mita/calendar']['month']['days']; a, b, c = cal('02_calendar_jan01.json'), cal('20_saturday_calendar_before.json'), cal('23_saturday_calendar_after.json')
bills = {int(x['date'][-2:]): (x['name'], x['amount']) for x in json.load(open(S + '21_saturday_month_before.json'))['structuredContent']['bills']} if True else {}
days = [dict(d=i + 1, kind='bill' if i + 1 in bills else 'buy' if float(x['planned_scheduled']) else 'free', amt=x['planned_scheduled'], name=bills.get(i + 1, ('', ''))[0], what=[p['category'].replace('my:', '') for p in x['purchases']]) for i, x in enumerate(a)]
m = lambda f: json.load(open(S + f))['structuredContent']['summary']; s0, s1, s2 = m('02_calendar_jan01.json'), m('20_saturday_calendar_before.json'), m('23_saturday_calendar_after.json')
plan = dict(income=s0['stated_monthly_income'], bills=s0['commitments_planned'], savings=s0['set_aside_planned'], everyday=s0['everyday_planned'], rest=s0['income_not_in_plan'], flex=f"{sum(round(float(x['planned_flexible'])*100) for x in a)/100:.2f}", days=days, left1=s0.get('left_to_spend'), left23a=s1['left_to_spend'], left23b=s2['left_to_spend'], sat=[p['planned'] for p in b[29]['purchases'] if 'Dining' in p['category']] + [f"{float(p['planned']) - float(p['paid']):.2f}" for p in c[29]['purchases'] if 'Dining' in p['category']], dinner=json.load(open(S + '22_add_dinner.json'))['structuredContent']['total'])
lips = json.load(open(D + 'voice/final/lips.json')); tl = json.load(open(D + 'film/tl.json')); ph = json.load(open(D + 'cut/phone.json'))
open(D + 'film/data.js', 'w').write('window.TL=' + json.dumps(tl, ensure_ascii=False) + ';\nwindow.SEQ=' + json.dumps(seq) + ';\nwindow.LIPS=' + json.dumps(lips) + ';\nwindow.PHONE=' + json.dumps(ph) + ';\nwindow.PLAN=' + json.dumps(plan) + ';\n'); print({k: v for k, v in plan.items() if k != 'days'}); print([(x['d'], x['kind'], x['amt'], x['name'] or x['what']) for x in days if x['kind'] != 'free'])
