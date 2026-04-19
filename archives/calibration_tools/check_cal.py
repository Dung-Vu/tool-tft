import json
with open('calibration.json') as f:
    cal = json.load(f)
print('Shop slots from calibration:')
for i, slot in enumerate(cal['shop_slots']):
    print(f'  Slot {i}: {slot}')
