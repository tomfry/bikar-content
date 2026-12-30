import json, sys
p = sys.argv[1]
m = json.load(open(p)); r = m['routes'][0]; legs = r['legs']
def at(i):  # height at the start of leg i
    return r['startHeight'] + sum(l['length'] * l['grade'] / 100 for l in legs[:i])
# 1. The gorge's upper stretch (1.88-3.04 km): the terrain data has a void-filled plateau there (flat 176-190 m across
#    the gorge) and drops back to the real gorge floor at 2.85 km, a false 10% descent. A steady climb from the floor at
#    1.88 km to the floor at 3.04 km instead, ending at the same height so the rest of the lap is unchanged.
assert [l['length'] for l in legs[10:15]] == [440, 170, 190, 170, 190], [l['length'] for l in legs[10:15]]
h0, h1 = at(10), at(15)
new = [3.9, 3.6, 3.4, 3.6]
rest = h1 - h0 - sum(l * g / 100 for l, g in zip([440, 170, 190, 170], new))
new.append(round(rest / 190 * 100, 2))
print('legs 10-14 before:', [l['grade'] for l in legs[10:15]], ' after:', new, ' %.1f m -> %.1f m' % (h0, h1))
for l, g in zip(legs[10:15], new): l['grade'] = g
# 2. One timed climb up the gorge, and the other climbs and sprints named for their roads.
assert legs[0].get('name') and legs[15].get('name') and legs[30].get('name') and legs[44].get('name')
assert legs[25].get('kind') == 'sprint' and legs[48].get('kind') == 'sprint'
legs[0]['name'] = 'Cheddar Gorge'
del legs[15]['name']
legs[30]['name'] = 'Mendip Forest Road'
legs[44]['name'] = 'Tynings Lane'
legs[25]['name'] = 'Cliff Road Sprint'
legs[48]['name'] = 'Tynings Lane Sprint'
# 3. The roads' names along the lap (OpenStreetMap's, from the route the GPX was routed over).
r['streets'] = [{'name': n, 'start': s} for n, s in [
    ('The Cliffs', 0), ('Cliff Road', 0.0276), ('B3371', 0.2794), ('Mendip Forest Road', 0.3639), ('Velvet Bottom', 0.4281),
    ('Manor Farm Road', 0.4693), ('Tynings Lane', 0.4909), ('Longbottom', 0.6598), ('Shipham Road', 0.7893),
    ('Axbridge Road', 0.9086), ('The Barrows', 0.9464), ('B3135', 0.9711), ('Tweentown', 0.9886), ('Cliff Street', 0.9957)]]
end = r['startHeight'] + sum(l['length'] * l['grade'] / 100 for l in legs)
print('lap closes to %+.3f m' % (end - r['startHeight']))
json.dump(m, open(p, 'w'), indent=2, ensure_ascii=False)
