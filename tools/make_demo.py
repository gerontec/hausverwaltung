#!/usr/bin/env python3
"""make_demo.py - data set for the public demo (config.ini [app] demo = 1), modelled on a live installation.

  python3 tools/make_demo.py --live data/my.cnf --out DIR [--plans PDFDIR]   # writes DIR/demo.sql, DIR/inbox, DIR/uploads

--plans: Wohnung_<no>_*.pdf (attached to the flats) and Grundrisse_*.pdf (attached to the property), already neutralised.

Taken from the live database is ONLY the structure (whitelist in STRUCTURE): houses, units, WEG units, cost types,
maintenance plans, kind and room of the meters, areas (they are printed on the plans). Persons, addresses, rents, dates, bank transactions, postings,
expenses, meter numbers and readings are invented. Replacing names alone would not be enough: flat + payment
history would still identify a tenant. At the end every sensitive value of the live database (all text of person,
bank, lease ... and all amounts of the leases / investments) is searched in the output; a hit aborts the run.
"""
import argparse
import calendar
import datetime as dt
import hashlib
import os
import random
import re
import subprocess
import sys

ap = argparse.ArgumentParser()
ap.add_argument('--live', required=True)
ap.add_argument('--out', required=True)
ap.add_argument('--plans')
A = ap.parse_args()


def live(sql):
    r = subprocess.run(['mariadb', f'--defaults-file={A.live}', '--default-character-set=utf8mb4', '-N', '-B', '-e', sql],
                       capture_output=True, text=True, check=True)
    return [[None if c == 'NULL' else c for c in line.split('\t')] for line in r.stdout.splitlines()]


STRUCTURE = {
    'building': 'id', 'weg_unit': 'id,no,kind,building_id',
    'unit': 'id,building_id,weg_unit_id,no,kind,floor,position,mandatory_parking,living_area,net_area,rooms',
    'cost_type': 'id,code,name,betrkv_no,allocatable,alloc_key,consumption_share,meter_kind,is_heating,weg_key,tax35a,datev_account,allocatable_until,heat_plant,sort',
    'maintenance_plan': 'building_id,title,interval_months,legal_basis,allocatable',
    'meter': 'unit_id,kind,location',
}
S = {t: live(f'SELECT {c} FROM {t} ORDER BY id') for t, c in STRUCTURE.items()}

rnd = random.Random(20261221)
TODAY = dt.date.today()
Y0, Y1 = 2023, TODAY.year
out = []


def q(v):
    if v is None:
        return 'NULL'
    if isinstance(v, float):
        return repr(round(v, 3))
    return str(v) if isinstance(v, int) else "'" + str(v).replace('\\', '\\\\').replace("'", "''") + "'"


def ins(table, cols, rows):
    for i in range(0, len(rows), 500):
        out.append(f"INSERT INTO {table} ({cols}) VALUES\n" + ',\n'.join('(' + ','.join(q(x) for x in r) + ')' for r in rows[i:i + 500]) + ';')


def day(y, m, d):
    return dt.date(y, m, min(d, calendar.monthrange(y, m)[1]))


def iban():   # check digits 00 are never valid: no real account
    return 'DE00' + ''.join(rnd.choice('0123456789') for _ in range(18))


out.append('-- FICTIONAL demo data (tools/make_demo.py) - no real persons, amounts or bookings\nSET NAMES utf8mb4;')
ins('app_user', 'username,full_name,pw_hash,is_admin', [('demo', 'Demo', '!', 0)])
ins('property', 'id,name,street,zip,city,parcel,land_area,note',
    [(1, 'Musterstraße 1, 1a, 1b', 'Musterstraße 1, 1a, 1b', '12345', 'Musterstadt', 'Flur-Nr. 100/1', 2980.0, 'Demo – frei erfundene Daten')])
HOUSE = {1: 'Haus 1', 2: 'Haus 1a', 3: 'Haus 1b'}
ins('building', 'id,property_id,name,street,built_year,heating',
    [(int(b[0]), 1, HOUSE[int(b[0])], 'Musterstraße ' + HOUSE[int(b[0])][5:], 1972, 'Gas-Brennwert, zentrale Warmwasserbereitung (Haus 1)') for b in S['building']])

# ---- persons
persons = []
P = 'id,is_tenant,is_owner,is_vendor,company,first_name,last_name,street,zip,city,email,phone,iban,trade'


def phone():   # 030 23125 000-999: reserved for fiction by the Bundesnetzagentur
    return f'030 23125 {rnd.randint(0, 999):03d}'


vendors = [('Stadtwerke Musterstadt', 'Gas / Wasser / Strom'), ('Stadt Musterstadt', 'Grundsteuer / Gebühren'), ('Messdienst Beispiel GmbH', 'Messdienst'),
           ('Hausmeisterdienst Sauber & Flink', 'Hausmeister'), ('Heizungsbau Warmbold GmbH', 'Heizung / Sanitär'), ('Musterschutz Versicherung AG', 'Versicherung'),
           ('Elektro Funkenflug', 'Elektro'), ('Malerbetrieb Farbenfroh', 'Maler'), ('Muster Hausverwaltung GmbH', 'Verwaltung')]
for i, (c, t) in enumerate(vendors, 1):
    persons.append((i, 0, 0, 1, c, None, None, f'Gewerbeweg {i}', '12345', 'Musterstadt', f'info{i}@example.org', phone(), iban(), t))
V = {'STW': 1, 'STADT': 2, 'MESS': 3, 'HM': 4, 'HZG': 5, 'VERS': 6, 'EL': 7, 'MAL': 8, 'VW': 9}
owners = [('Anna', 'Eigenheim'), ('Bernd', 'Besitzer'), ('Clara', 'Grundmann')]
for i, (f, l) in enumerate(owners, 11):
    persons.append((i, 0, 1, 0, None, f, l, f'Beispielweg {i}', '12345', 'Musterstadt', f'{f.lower()}.{l.lower()}@example.org', phone(), iban(), None))
FIRST = 'Mia Ben Lena Finn Hannah Leon Marta Emil Paula Ansgar Nora Felix Ida Oskar Greta Theo Frieda Jannik Lotte Henrik Klara Mattis Romy Linus Edda Bruno Selma Aylin Kemal Ivana Milan Zofia Pavel'.split()
LAST = 'Musterfrau Mustermann Beispiel Probst Testino Sandvoss Quellmalz Birnstiel Apfelbeck Kirschbaum Himmelreich Sonnenfeld Regenbogen Winterstein Sommerfeld Fruehauf Nachtigall Zeisig Buchfink Goldammer Lerchenfeld Eichenlaub Tannhaus Lindenblatt Rosenstiel Veilchen Tulpenfeld Ahornsen Birkenhain Haselnuss Muschelkalk Seestern Wellenreiter'.split()
rnd.shuffle(FIRST)

# ---- units, WEG units
units, flats, spaces, wegarea = [], [], [], {}
for uid, b, wu, no, kind, floor, pos, mand, la, na, ro in S['unit']:
    uid, b, wu = int(uid), int(b) if b else None, int(wu) if wu else None
    area = net = rooms = ref = None
    if kind == 'apartment':
        side = 'E' if pos.startswith('Ost') else 'W'
        pos = 'Dachgeschoss' if floor == 'DG' else ('Ost' if side == 'E' else 'West')
        area, net, rooms, ref = float(la), float(na), float(ro) if ro else None, f'Messdienst {uid:04d}'
        flats.append((uid, b, area, floor))
        wegarea[wu] = wegarea.get(wu, 0) + area
    else:
        pos = 'Garagenhof' if no.startswith('Z') else ('Westseite' if no.startswith('W') else 'Nebenstraße' if no.startswith('Q') else 'Südseite')
        net = 18.0 if kind == 'garage' else 12.5
        if no.startswith('Z'):
            no = ('G' if kind == 'garage' else 'P') + str(len(spaces) + 1)
            spaces.append((uid, kind))
    units.append((uid, b, 1, wu, no, kind, floor, pos, area, net, rooms, int(mand), ref))
tot = sum(wegarea.values())
mea = {w: round(985 * a / tot) for w, a in wegarea.items()}
rest = [int(w[0]) for w in S['weg_unit'] if int(w[0]) not in mea]
for w in rest:
    mea[w] = 1000 - 985 - 5 * (len(rest) - 1) if w == rest[0] else 5
mea[max(wegarea, key=wegarea.get)] += 1000 - sum(mea.values())
KIND = {'apartment': 'Wohnung', 'whole_house': 'ganzes Haus', 'parking': 'Stellplätze', 'garage': 'Garage'}
weg = [(int(i), 1, no, k, int(b) if b else None, mea[int(i)], f"{KIND.get(k, k)} {HOUSE[int(b)] if b else ''}".strip(), 11 + n % 3, float(round(mea[int(i)] * 3.1)), float(round(mea[int(i)] * 0.8)))
       for n, (i, no, k, b) in enumerate(S['weg_unit'])]

ct_rows, CT = [], {}
RENAME = {'HPV': 'Energielieferung Photovoltaik', 'STB': 'Sammelbescheid Stadt (aufteilen!)'}
for c in S['cost_type']:
    CT[c[1]] = int(c[0])
    c[2] = RENAME.get(c[1], c[2])
    ct_rows.append(tuple(c))

# ---- leases: (unit, start, end); some flats changed hands, one is vacant
leases, lr = [], []
tid = 100


def lease(unit, start, end, base, op, heat, park, pers):
    global tid
    n = tid - 100
    persons.append((tid, 1, 0, 0, None, FIRST[n % len(FIRST)], LAST[n % len(LAST)], None, None, None, f'mieter{n + 1}@example.org', phone(), iban(), None))
    lid = len(leases) + 1
    leases.append(dict(id=lid, unit=unit, tenant=tid, start=start, end=end, pers=pers, dep=float(round(3 * base, -1)) if op else 0.0, rents=[]))
    tid += 1
    r = [(start, base, op, heat, park, 'Vertragsbeginn')]
    if op and start < dt.date(2023, 1, 1) and rnd.random() < 0.7:
        r.append((dt.date(rnd.choice([2024, 2025]), rnd.choice([1, 4, 7]), 1), float(round(base * rnd.uniform(1.03, 1.08))), op + 10.0, heat + 10.0, park, 'Mieterhöhung § 558 BGB'))
    leases[-1]['rents'] = r
    lr.extend((lid, x[0].isoformat(), *x[1:]) for x in r)


change = {f[0]: None for f in rnd.sample(flats, 7)}
vacant = list(change)[0]
for uid, b, area, floor in flats:
    m2 = rnd.uniform(8.8, 11.9)
    base, op, heat = float(round(area * m2)), float(5 * round(area * 1.7 / 5)), float(5 * round(area * 1.35 / 5))
    start = dt.date(rnd.randint(2012, 2022), rnd.randint(1, 12), 1)
    if uid in change:
        y, m = rnd.randint(2023, 2025), rnd.randint(2, 11)
        if uid == vacant:
            y, m = Y1, max(1, TODAY.month - 2)
        lease(uid, start, day(y, m, 31), base, op, heat, 0.0, rnd.randint(1, 4))
        if uid != vacant:
            s2 = dt.date(y, m + 1, 1)
            lease(uid, s2, None, float(round(base * 1.07)), op, heat, 0.0, rnd.randint(1, 4))
    else:
        lease(uid, start, None, base, op, heat, 0.0, rnd.randint(1, 4))
for uid, kind in spaces[:8] + [s for s in spaces if s[1] == 'garage'][:2]:
    if uid not in {l['unit'] for l in leases}:
        lease(uid, dt.date(rnd.randint(2015, 2022), rnd.randint(1, 12), 1), None, 0.0, 0.0, 0.0, 70.0 if kind == 'garage' else 30.0, 1)

ins('person', P, persons)
ins('weg_unit', 'id,property_id,no,kind,building_id,mea,description,owner_id,hausgeld_monthly,reserve_monthly', weg)
ins('unit', 'id,building_id,property_id,weg_unit_id,no,kind,floor,position,living_area,net_area,rooms,mandatory_parking,ext_ref', units)
ins('cost_type', STRUCTURE['cost_type'], ct_rows)
ins('lease', 'id,unit_id,tenant_id,start_date,end_date,persons,deposit,deposit_paid,deposit_account,due_day',
    [(l['id'], l['unit'], l['tenant'], l['start'].isoformat(), l['end'].isoformat() if l['end'] else None, l['pers'], l['dep'], l['dep'], 'Kautionskonto Musterbank' if l['dep'] else None, 3) for l in leases])
ins('lease_rent', 'lease_id,valid_from,base_rent,operating_advance,heating_advance,parking_rent,reason', lr)

# ---- charges, payments, bank
pname = {p[0]: (f'{p[5]} {p[6]}' if p[6] else p[4], p[12]) for p in persons}
ACC = 'DE00000000000000000001'
bank, post, exp = [], [], []


def tx(d, amount, pid, purpose, status='booked', note=None):
    n, ib = pname[pid]
    bank.append((len(bank) + 1, ACC, d.isoformat(), amount, n, ib, purpose, hashlib.sha1(f'demo{len(bank)}'.encode()).hexdigest(), status, note))
    return len(bank)


LABEL = {'rent': 'Kaltmiete', 'operating_advance': 'NK-Vorauszahlung', 'heating_advance': 'HK-Vorauszahlung', 'parking': 'Stellplatz/Garage', 'hausgeld': 'Hausgeld', 'reserve': 'Erhaltungsrücklage'}
active = [l['id'] for l in leases if not l['end']]
late, skipper, partial = rnd.sample(active[:20], 3)
months = [dt.date(y, m, 1) for y in range(Y0, Y1 + 1) for m in range(1, 13) if dt.date(y, m, 1) <= TODAY]
for d in months:
    for l in leases:
        if l['start'] > d or (l['end'] and l['end'] < d):
            continue
        r = [x for x in l['rents'] if x[0] <= d][-1]
        total = 0.0
        for cat, a in zip(('rent', 'operating_advance', 'heating_advance', 'parking'), r[1:5]):
            if a:
                total += a
                post.append((l['id'], None, day(d.year, d.month, 3).isoformat(), 'charge', cat, a, f'{d:%Y-%m}', f'{LABEL[cat]} {d:%m/%Y}', None, f"L{l['id']}-{d:%Y-%m}-{cat}", 'soll'))
        ago = (TODAY.year - d.year) * 12 + TODAY.month - d.month
        if l['id'] == skipper and ago in (0, 1):
            continue
        if l['id'] == partial and ago in (0, 2, 3):
            total = float(round(total * 0.7))
        pd = day(d.year, d.month, 14 if l['id'] == late else rnd.randint(1, 4))
        if pd > TODAY:
            continue
        t = tx(pd, total, l['tenant'], f'Miete {d:%m/%Y}')
        post.append((l['id'], None, pd.isoformat(), 'payment', 'other', total, None, f'Miete {d:%m/%Y}', t, None, 'bank'))
    if d.year >= Y1 - 1:
        for w in weg:
            for cat, a in (('hausgeld', w[8]), ('reserve', w[9])):
                post.append((None, w[0], day(d.year, d.month, 3).isoformat(), 'charge', cat, a, f'{d:%Y-%m}', f'{LABEL[cat]} {d:%m/%Y}', None, f'W{w[0]}-{d:%Y-%m}-{cat}', 'soll'))
            if d.day <= TODAY.day:
                post.append((None, w[0], day(d.year, d.month, 2).isoformat(), 'payment', 'hausgeld', w[8] + w[9], None, f'Hausgeld {d:%m/%Y}', None, None, 'manuell'))

# ---- expenses: (code, vendor, months, amount per invoice, labour share, text)
YEARLY = [('GS', 'STADT', (2, 5, 8, 11), 1390, 0, 'Grundsteuer Quartal'), ('WA', 'STW', (4, 10), 2350, 0, 'Wasser Abschlag'), ('EW', 'STADT', (4, 10), 2280, 0, 'Abwasser / Niederschlagswasser'),
          ('HZ', 'STW', (3, 6, 9, 12), 5450, 0, 'Erdgas Abschlag'), ('HZ', 'MESS', (6,), 2380, 0, 'Heizkostenabrechnung und Gerätemiete'), ('HZ', 'HZG', (9,), 690, .7, 'Wartung Heizkessel'),
          ('MU', 'STADT', (3,), 4150, 0, 'Müllgebühren'), ('GR', 'HM', (3, 6, 9, 12), 980, .95, 'Treppenhausreinigung'), ('GA', 'HM', (5, 11), 1240, .85, 'Gartenpflege / Winterdienst'),
          ('AS', 'STW', (7,), 1120, 0, 'Allgemeinstrom'), ('VS', 'VERS', (1,), 5870, 0, 'Gebäude- und Haftpflichtversicherung'), ('HW', 'HM', tuple(range(1, 13)), 540, 1, 'Hausmeister'),
          ('SO', 'HZG', (10,), 610, .6, 'Rauchmelder-Prüfung, Rückstausicherung'), ('VW', 'VW', (3, 6, 9, 12), 1510, 0, 'Verwaltervergütung'), ('BK', None, (12,), 84, 0, 'Kontoführung')]
REPAIR = [(2023, 5, 1, 'HZG', 1180, 'Umwälzpumpe erneuert'), (2023, 10, 3, 'EL', 640, 'Treppenhausbeleuchtung LED'), (2024, 3, 2, 'MAL', 4320, 'Treppenhaus gestrichen'),
          (2024, 8, 1, 'HZG', 760, 'Steigleitung abgedichtet'), (2025, 6, 3, 'HZG', 2140, 'Bad-Armaturen und Eckventile'), (2025, 11, 1, 'EL', 890, 'Klingelanlage repariert'), (2026, 4, 2, 'MAL', 1980, 'Kellerdecke ausgebessert')]


def expense(code, v, d, amount, lab, text, b=None):
    n = len(exp) + 1
    vid = V[v] if v else None
    t = tx(d, -amount, vid, f'Rechnung {d.year}-{n:04d} {text}') if vid else None
    exp.append((1, b, CT[code], vid, d.isoformat(), f'{d.year}-01-01', f'{d.year}-12-31', amount, round(amount * lab, 2), d.isoformat(), f'{d.year}-{n:04d}', text, t, 'bank' if t else 'manuell'))


for y in range(Y0, Y1 + 1):
    for code, v, ms, a, lab, text in YEARLY:
        for m in ms:
            d = dt.date(y, m, rnd.randint(5, 20))
            if d <= TODAY:
                expense(code, v, d, round(a * (1 + 0.03 * (y - Y0)) * rnd.uniform(0.96, 1.04), 2), lab, f'{text} {y}' if len(ms) == 1 else f'{text} {m:02d}/{y}')
for y, m, b, v, a, t in REPAIR:
    if dt.date(y, m, 12) <= TODAY:
        expense('IH', v, dt.date(y, m, 12), a + rnd.randint(1, 90) + .5, .6, t, b)
sk = [l for l in leases if l['id'] == skipper][0]
tx(TODAY - dt.timedelta(3), 400.0, sk['tenant'], 'Teilzahlung Rest folgt', 'open')
tx(TODAY - dt.timedelta(2), -318.4, V['EL'], 'Rechnung E-4711 Bewegungsmelder Haus 1a', 'open')
tx(TODAY - dt.timedelta(1), -96.2, V['HM'], 'Streusalz und Kleinmaterial', 'open')
ins('bank_tx', 'id,account,booking_date,amount,counterparty,iban,purpose,hash,status,note', bank)
ins('posting', 'lease_id,weg_unit_id,posting_date,kind,category,amount,period,text,bank_tx_id,auto_key,source', post)
ins('expense', 'property_id,building_id,cost_type_id,vendor_id,invoice_date,period_from,period_to,amount,labour_cost,paid_date,invoice_no,text,bank_tx_id,source', exp)
ins('bank_rule', 'pattern,direction,action,cost_type_id,vendor_id,priority,note',
    [('Stadtwerke Musterstadt', 'out', 'expense', CT['HZ'], V['STW'], 50, 'Demo-Regel'), ('Hausmeisterdienst', 'out', 'expense', CT['HW'], V['HM'], 50, 'Demo-Regel'),
     ('Muster Hausverwaltung', 'out', 'expense', CT['VW'], V['VW'], 50, 'Demo-Regel')])
attic = [f[0] for f in flats if f[3] == 'DG']
old = ','.join(str(f[0]) for f in flats if f[3] != 'DG')
ins('investment', 'property_id,building_id,unit_ids,kind,title,acquired_date,amount,afa_rate,source',
    [(1, None, old, 'land', 'Grundstück Musterstraße', '2017-09-01', 540000.0, 0.0, 'Demo'), (1, None, old, 'purchase', 'Kauf Gebäude', '2017-09-01', 1450000.0, 2.0, 'Demo'),
     (1, None, old, 'renovation', 'Fenster und Fassade', '2019-05-01', 185000.0, 2.0, 'Demo'), (1, None, ','.join(map(str, attic)), 'extension', 'Dachgeschossausbau 3 Wohnungen', '2020-10-01', 330000.0, 2.0, 'Demo')])

# ---- meters: yearly readings, cumulative, intermediate reading at a tenant change
meters, reads = [], []
mid, vww = 0, {y: 0.0 for y in range(Y0, Y1)}
b_of = {f[0]: f[1] for f in flats}
for uid, kind, loc in S['meter']:
    if uid is None:
        continue
    uid, mid = int(uid), mid + 1
    pre = {'heat': 'H', 'water_cold': 'K', 'water_hot': 'W'}[kind]
    meters.append((mid, b_of[uid], uid, kind, '', f'{pre}-{rnd.randint(100000, 999999)}', loc, None if kind == 'heat' else f'{rnd.randint(Y1 + 1, Y1 + 5)}-12-31', 1.0, {'heat': 'Heizkostenverteiler', 'water_cold': 'Kaltwasserzähler', 'water_hot': 'Warmwasserzähler'}[kind]))
    per = {'heat': rnd.uniform(200, 1100) * (1.6 if loc == 'Wohnzimmer' else 1), 'water_cold': rnd.uniform(28, 62), 'water_hot': rnd.uniform(9, 27)}[kind]
    v, nd = (0.0, 0) if kind == 'heat' else (rnd.uniform(20, 200), 3)
    for y in range(Y0, Y1):
        use = per * rnd.uniform(0.9, 1.1)
        reads.append((mid, f'{y}-01-01', round(v, nd), 'regular'))
        for l in leases:
            if l['unit'] == uid and l['end'] and l['end'].year == y and l['end'].month < 12:
                reads.append((mid, l['end'].isoformat(), round(v + use * l['end'].timetuple().tm_yday / 365, nd), 'move_out'))
        v += use
        reads.append((mid, f'{y}-12-31', round(v, nd), 'regular'))
        if kind == 'water_hot':
            vww[y] += use
mid += 1
meters.append((mid, 1, None, 'heat', 'ww_energy', 'WMZ-0001', 'Heizungsraum Haus 1', f'{Y1 + 2}-12-31', 1000.0, 'Wärmezähler Warmwasserbereitung (MWh)'))
v = 88.0
for y in range(Y0, Y1):
    reads.append((mid, f'{y}-01-01', round(v, 3), 'regular'))
    v += vww[y] * 0.115
    reads.append((mid, f'{y}-12-31', round(v, 3), 'regular'))
ins('meter', 'id,building_id,unit_id,kind,purpose,number,location,calibrated_until,factor,note', meters)
ins('meter_reading', 'meter_id,reading_date,value,reason', reads)
ins('hk_setting', 'period_from,period_to,mode,advances,fuel_kind,fuel_kwh,ww_method,ww_temp,co2_kg,co2_cost,note',
    [(f'{y}-01-01', f'{y}-12-31', 'own', 'ist', 'gas_hs', 176000.0 + 2500 * (y - Y0), 'meter', 60, 32000.0 + 450 * (y - Y0), 960.0 + 480 * (y - Y0), 'Demo: eigene Abrechnung nach HeizkostenV') for y in range(Y0, Y1)])

# ---- facility management
ins('asset', 'id,building_id,name,category,manufacturer,model,location,installed,warranty_until',
    [(1, 1, 'Gas-Brennwertkessel 120 kW', 'Heizung', 'Beispieltherm', 'BT 120', 'Heizungsraum Haus 1', '2018-10-01', '2023-10-01'), (2, 1, 'Warmwasserspeicher 800 l', 'Trinkwasser', 'Beispieltherm', 'WS 800', 'Heizungsraum Haus 1', '2018-10-01', None)])
mp, ml = [], []
for b, title, iv, legal, alloc in S['maintenance_plan']:
    if 'enthärtung' in title:
        continue
    iv = int(iv)
    last = TODAY - dt.timedelta(rnd.randint(20, int(iv * 31)))
    nm = last.year * 12 + last.month - 1 + iv
    legal = 'Ortssatzung' if legal and legal.startswith('Ortssatzung') else legal
    v = V['HZG'] if re.search('Heizung|Trinkwasser|Rückstau', title) else V['EL'] if 'Elektro' in title else V['HM']
    mp.append((len(mp) + 1, int(b), 1 if 'Heizung' in title and b == '1' else None, title, iv, last.isoformat(), day(nm // 12, nm % 12 + 1, last.day).isoformat(), v, legal, int(alloc)))
    ml.append((len(mp), last.isoformat(), v, 'ohne Beanstandung'))
ins('maintenance_plan', 'id,building_id,asset_id,title,interval_months,last_done,next_due,vendor_id,legal_basis,allocatable', mp)
ins('maintenance_log', 'plan_id,done_date,vendor_id,result', ml)
ago = lambda n: (TODAY - dt.timedelta(n)).isoformat()
T = {l['unit']: l['tenant'] for l in leases if not l['end']}
fl = [f for f in flats if f[0] in T]
ins('ticket', 'title,building_id,unit_id,reported_by,description,priority,status,vendor_id,created_at,due_date,closed_at,cost,bearer',
    [('Heizkörper Bad wird nicht warm', fl[2][1], fl[2][0], T[fl[2][0]], 'Thermostatventil klemmt.', 'normal', 'in_progress', V['HZG'], ago(12), ago(-4), None, None, 'community'),
     ('Wasserfleck an der Decke im Treppenhaus', 2, None, T[fl[9][0]], 'Im 1. OG, vermutlich aus einem Bad.', 'high', 'open', None, ago(5), ago(-2), None, None, None),
     ('Rollladen im Schlafzimmer klemmt', fl[14][1], fl[14][0], T[fl[14][0]], 'Gurt gerissen.', 'low', 'waiting', V['HM'], ago(20), ago(-10), None, None, 'owner'),
     ('Haustür schließt nicht selbst', 1, None, T[fl[0][0]], 'Türschließer eingestellt.', 'low', 'done', V['HM'], ago(90), None, ago(82), 45.0, 'community')])
nx = lambda n: (TODAY + dt.timedelta(n)).isoformat()
ins('expected_invoice', 'property_id,vendor_id,cost_type_id,title,interval_months,next_expected,typical_amount',
    [(1, V['STW'], CT['HZ'], 'Gas-Jahresabrechnung', 12, nx(30), 23000.0), (1, V['STADT'], CT['GS'], 'Grundsteuer (Quartalsrate)', 3, nx(40), 1500.0), (1, V['VERS'], CT['VS'], 'Gebäudeversicherung', 12, nx(20), 6400.0)])
budget = []
for y in (Y1, Y1 + 1):
    budget += [(1, y, None, CT[c], float(a), 'Plan') for c, a in (('VS', 6500), ('GS', 6100), ('HZ', 26500), ('HW', 7200), ('VW', 6600), ('GA', 2700), ('MU', 4600))]
    budget += [(1, y, b, None, float(a), f'Erhaltungsrücklage {HOUSE[b]}') for b, a in ((1, 5000), (2, 4500), (3, 4000))]
ins('weg_budget', 'property_id,year,building_id,cost_type_id,amount,note', budget)

# ---- Posteingang: three invented letters
from reportlab.lib.pagesizes import A4   # noqa: E402
from reportlab.pdfgen import canvas      # noqa: E402
os.makedirs(f'{A.out}/inbox', exist_ok=True)
D = lambda n: f'{TODAY - dt.timedelta(n):%d.%m.%Y}'
letters = [('Rechnung Heizungswartung', 'Heizungsbau Warmbold GmbH', f'Rechnung Nr. HW-2207\nRechnungsdatum: {D(4)}\n\nWartung Gas-Brennwertkessel, Haus 1\nArbeitslohn 480,00 EUR, Material 105,00 EUR\n\nGesamtbetrag: 696,15'),
           ('Beitragsrechnung Gebäudeversicherung', 'Musterschutz Versicherung AG', f'Beitragsrechnung\nDatum: {D(6)}\nRechnungsnummer: MV-90817\n\nVersicherung Gebäude und Haftpflicht, Musterstraße 1, 1a, 1b\n\nGesamtbetrag: 6.412,80'),
           ('Schreiben Mieter: Rollladen', pname[T[fl[14][0]]][0], f'Datum: {D(20)}\n\nSehr geehrte Damen und Herren,\n\nin meiner Wohnung klemmt der Rollladen im Schlafzimmer.\nBitte schicken Sie jemanden vorbei.\n\nMit freundlichen Grüßen\n{pname[T[fl[14][0]]][0]}')]
rows = []
for i, (label, sender, text) in enumerate(letters, 1):
    fn = f'demo_{i}.pdf'
    c = canvas.Canvas(f'{A.out}/inbox/{fn}', pagesize=A4, invariant=1)
    c.setTitle(label)
    c.setFont('Helvetica-Bold', 14)
    c.drawString(60, 770, sender)
    c.setFont('Helvetica', 11)
    y = 720
    for line in ['Musterstraße 1, 12345 Musterstadt', ''] + text.split('\n') + ['', '(Demo – frei erfunden)']:
        c.drawString(60, y, line)
        y -= 18
    c.save()
    rows.append((i, i, label, ago(5 - i) + ' 09:00:00', 'Musterstraße', f'absender{i}@example.org', label, fn, fn, 'application/pdf', os.path.getsize(f'{A.out}/inbox/{fn}'), f'{sender}\n{text}', 'new', TODAY.isoformat() + ' 08:00:00'))
ins('inbox_doc', 'id,mayan_id,label,received_at,cabinet,mail_from,mail_subject,filename,stored_name,mime,size,text,status,fetched_at', rows)

# ---- ArchLang plans
if A.plans:
    import shutil
    docs = []
    for fn in sorted(os.listdir(A.plans)):
        m = re.match(r'Wohnung_(\d+)_.*\.pdf$', fn)
        ent, eid, title = ('unit', int(m[1]), 'Wohnungsplan (ArchLang)') if m else ('property', 1, 'Grundrisse aller Geschosse (ArchLang)')
        os.makedirs(f'{A.out}/uploads/{ent}/{eid}', exist_ok=True)
        shutil.copyfile(f'{A.plans}/{fn}', f'{A.out}/uploads/{ent}/{eid}/{fn}')
        docs.append((ent, eid, fn, fn, 'application/pdf', os.path.getsize(f'{A.plans}/{fn}'), title))
    ins('document', 'entity,entity_id,filename,stored_name,mime,size,title', docs)

# ---- leak check against the live database
sql = '\n'.join(out)
low = sql.lower()
bad = set()
for col in ('company', 'last_name', 'email', 'phone', 'mobile', 'iban', 'bic', 'street', 'city'):
    bad |= {r[0] for r in live(f'SELECT DISTINCT {col} FROM person WHERE {col} IS NOT NULL')}
for t, c in (('bank_tx', 'counterparty'), ('bank_tx', 'iban'), ('bank_tx', 'account'), ('property', 'name'), ('property', 'street'), ('property', 'city'), ('property', 'zip'), ('property', 'parcel'),
             ('hk_result', 'user_name'), ('meter', 'number'), ('lease', 'ext_account'), ('import_check', 'name'), ('unit', 'ext_ref'), ('asset', 'model')):
    bad |= {r[0] for r in live(f'SELECT DISTINCT {c} FROM {t} WHERE {c} IS NOT NULL')}
for note in live("SELECT DISTINCT note FROM meter_reading WHERE note LIKE '%: %'"):
    bad.add(note[0].split(': ', 1)[1])
words = {w for b in bad for w in re.split(r'[^\wäöüßÄÖÜ@.]+', b) if len(w) >= 4 and not w.isdigit()} | {b for b in bad if len(b) >= 5}
words |= {r[0] for r in live('SELECT amount FROM investment')}
generic = set('gmbh stadt stadtwerke versicherung hausmeister hausverwaltung wasser wärme heizung elektro maler verwaltung haus miete bank immobilien service leerstand dienst abs. abrechnung flur garage heizkostenv iban kaltmiete rechts sach stellplatz strom wohnung bitte rest'.split())
hits = sorted(w for w in words if w.lower() not in generic and re.search(r'(?<![\w.])' + re.escape(w.lower()) + r'(?![\w])', low))
print(f'{len(words)} live values checked, {len(leases)} leases, {len(bank)} bank transactions, {len(post)} postings, {len(reads)} readings')
if hits:
    sys.exit('LEAK CHECK FAILED: ' + ' | '.join(hits))
open(f'{A.out}/demo.sql', 'w').write(sql + '\n')
print('leak check ok ->', f'{A.out}/demo.sql')
