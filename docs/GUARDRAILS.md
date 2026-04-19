# Guardrails cho AI Coding Agents (Core Version)

**Project:** TFT Bot V5 Core
**Bắt Buộc Tuân Thủ** | **Cập nhật:** 2026-04-19

---

## 🚫 Hard Guardrails (KHÔNG BAO GIỜ PHẠM LUẬT)

### 1. KHÔNG Dùng Browser Tools Khi Coding

**Rule:** Không dùng browser automation (Playwright, Selenium) trong sessions coding.

**Tại sao:** Làm phân tâm, tốn tokens, có thể gây infinite loops.

---

### 2. LUÔN Chạy Tests Sau Khi Sửa Code

**Rule:** Thực thi `pytest tests/ -v` sau bất kỳ sửa đổi code nào.

**Procedure:**

```powershell
pytest tests/ -v
# Nếu tests fail: Fix → Chạy lại → Commit khi pass
```

---

### 3. KHÔNG BAO GIỜ Hardcode Tọa Độ

**Rule:** Luôn dùng `get_scale_factor()` và `scale_coordinate()` từ `board.py`.

**Example:**

```python
# ❌ SAI
shop_slot_x = 100

# ✅ ĐÚNG
from board import get_scale_factor
scale_x, scale_y = get_scale_factor()
shop_slot_x = int(100 * scale_x)
```

---

### 4. KHÔNG BAO GIỜ So Sánh Tên Champions Trực Tiếp

**Rule:** Luôn dùng `normalize_champion_name()` từ `config.py`.

**Example:**

```python
# ❌ SAI
if champion == "Kai'Sa":

# ✅ ĐÚNG
from config import normalize_champion_name
if normalize_champion_name(champion) == "KaiSa":
```

---

### 5. KHÔNG BAO GIỜ Sửa Tên Champions/Items Mà Không Update Config

**Rule:** Khi thêm champions/items, cập nhật `config.py` và `item_data.py`.

**Procedure:**

```python
# config.py
CHAMPION_COSTS["NewChampion"] = 3

# item_data.py
ITEM_RECIPES["NewItem"] = ["Component1", "Component2"]
```

---

### 6. KHÔNG BAO GIỜ Poll Game State Nhanh Hơn 0.35s

**Rule:** Minimum poll interval là 0.35 seconds.

**Example:**

```python
# ❌ SAI
time.sleep(0.1)

# ✅ ĐÚNG
time.sleep(0.35)
```

---

### 7. KHÔNG BAO GIỜ Gửi Inputs Trong Combat Phase

**Rule:** Chỉ gửi inputs durante planning phase.

**Procedure:**

```python
from bot_types import GamePhase

if phase == GamePhase.PLANNING:
    execute_round_logic()  # ✅ OK
elif phase == GamePhase.COMBAT:
    poll_only()  # ❌ STOP
```

---

### 8. KHÔNG BAO GIỜ Commit Mà Không Có Conventional Commit Message

**Rule:** Dùng conventional commit format: `feat:`, `fix:`, `chore:`.

**Example:**

```bash
# ❌ SAI
git commit -m "updated stuff"

# ✅ ĐÚNG
git commit -m "feat: add anti-assassin positioning mode"
```

---

### 9. KHÔNG Sửa Files Trong Archives

**Rule:** Files trong `archives/` không còn dùng. KHÔNG modify.

**Tại sao:** Archived files deprecated. Focus vào core modules.

---

## ✅ Soft Guardrails (KHUYẾN NGHỊ)

### 1. Thêm Type Hints

```python
# ✅ Good
def calculate_interest(gold: int) -> int:
    return min(gold // 10, 5)
```

---

### 2. Định Nghĩa `__all__` Trong Modules

```python
__all__ = ["CHAMPION_COSTS", "normalize_champion_name", "load_comp"]
```

---

### 3. Dùng Logging, Không Print

```python
import logging
logger = logging.getLogger(__name__)
logger.info(f"Gold: {gold}")
```

---

### 4. Follow 4-Space Indentation

---

### 5. Dùng snake_case Cho Functions

```python
# ✅ Good
def calculate_interest():
    pass
```

---

### 6. Dùng UPPER_SNAKE_CASE Cho Constants

```python
# ✅ Good
CHAMPION_COSTS = {"Aatrox": 1}
```

---

## 🧪 Pre-Commit Checklist

```markdown
- [ ] Tests passing: `pytest tests/ -v`
- [ ] No hardcoded coordinates
- [ ] Champion names normalized
- [ ] Type hints added
- [ ] Logging used (không print)
- [ ] Conventional commit message
- [ ] `docs/CHECK_IN.md` updated
```

---

## 🔗 Related Files

- `KONDUCTOR.md` — Main contract
- `.konductor/memory/KONDUCTOR_MEMORY.md` — Anti-patterns
- `docs/CHECK_IN.md` — Current progress

---

**Enforcement:** Tất cả AI agents PHẢI tôn trọng guardrails này.
