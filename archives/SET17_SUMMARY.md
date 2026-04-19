# TFT Bot - Set 17 (Space Gods) Setup Summary
# Updated: 2026-04-17

## ✅ COMPLETE - Ready to Use

### 1. Champion Pool (65 units)
- File: `config.py`
- Status: ✅ Updated for Set 17

### 2. Champion Icons (65 units)
- Folder: `assets/champions/`
- Status: ✅ 65/65 icons (Set 17 only)

### 3. Comps
- Folder: `comps/`
- Status: ✅ 6 comps archived as `*_SET16.json`
- Active: `set17_template.json`, `custom_comp.json`

### 4. Item Components (10 base items)
- Folder: `assets/items/components/`
- Status: ✅ 10/10 components (100%)

### 5. Calibration
- File: `calibration.json`
- Status: ⚠️ May need recalibration for Set 17 UI

## 📁 Archives Structure

```
archives/
├── SET16/                          # ALL Set 16 data
│   ├── CHAMPION_POOL_SET16.txt      # Champion list reference
│   ├── icons/                       # 65 champion icons (Set 16)
│   ├── kaisa_fast8_SET16.json
│   ├── kog_slow_roll_SET16.json
│   ├── missfortune_fast9_SET16.json
│   ├── seraphine_ap_flex_SET16.json
│   ├── vayne_reroll_SET16.json
│   └── xerath_legendary_cap_SET16.json
│
├── SET16/icons/                     # 65 champion icons (archived)
│
└── SET17_SUMMARY.md                 # This file
```

## 🎮 Active Data (Set 17)

| Data | Path | Count |
|------|------|-------|
| Champions Pool | `config.py` | 65 |
| Champion Icons | `assets/champions/` | 65 |
| Item Components | `assets/items/components/` | 10 |
| Comps | `comps/*.json` | 2 active |

## 🚀 Quick Start

1. Open TFT Set 17
2. Recalibrate if needed: `python calibrate.py`
3. Create comp in `comps/set17_template.json`
4. Run: `python main.py --comp comps/your_comp.json`

## ⚠️ Notes

- Set 17 uses "Realm of the Gods" mechanic
- Bot vision may need recalibration for new UI
