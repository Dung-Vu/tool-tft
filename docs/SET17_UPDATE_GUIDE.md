# TFT Bot - Set 17 Update Guide

## 📋 Checklist Update Set 17

### 1. Champions Templates

**Location:** `assets/champions/`

Download champion templates cho Set 17:
- Chụp ảnh từng champion trong game (dùng `capture_champions.py`)
- Hoặc download từ nguồn online
- Tên file phải khớp với champion name trong config (không khoảng trắng, PascalCase)

**Ví dụ:**
```
assets/champions/Aatrox.png
assets/champions/Ahri.png
assets/champions/Brand.png
...
```

### 2. Comp Configs

**Location:** `comps/`

Update hoặc tạo mới comp configs:
- `set17_template.json` - Template để điền thông tin
- Các comp mạnh meta Set 17

**Lưu ý:**
- Champion names phải khớp với template filenames
- Item names phải có trong `item_data.py`
- Board positions: row (0-3), col (0-6)

### 3. Item Data (Nếu Có Item Mới)

**File:** `item_data.py`

Update nếu Set 17 có item mới:

```python
ITEM_RECIPES = {
    # ... existing recipes ...
    frozenset(("ComponentA", "ComponentB")): "NewItemName",
}
```

### 4. Config Validation

Test comp config:
```bash
python -c "import config; config.load_comp('comps/set17_comp.json')"
```

### 5. Capture New Champions

```bash
python capture_champions.py
```

### 6. Download Missing Items

```bash
python download_items.py
```

---

## 🔧 Quick Setup

```bash
# 1. Check existing configs
python -c "
import config
import os

for f in os.listdir('comps'):
    if f.endswith('.json'):
        try:
            c = config.load_comp(f'comps/{f}')
            print(f'✓ {c[\"name\"]}')
        except Exception as e:
            print(f'✗ {f}: {e}')
"

# 2. Count champion templates
python -c "
import os
champs = len([f for f in os.listdir('assets/champions') if f.endswith('.png')])
print(f'Champion templates: {champs}')
"

# 3. Count item templates  
python -c "
import os
items = len([f for f in os.listdir('assets/items/components') if f.endswith('.png')])
print(f'Item templates: {items}')
"
```

---

## 📝 Notes

- Set 17 có thể có champions/traits mới - cần update configs
- LCU Hybrid vẫn hoạt động bình thường với Set mới
- Bot dùng computer vision nên cần templates mới cho champions mới
