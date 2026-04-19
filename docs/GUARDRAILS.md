# Guardrails cho AI Coding Agents

**Project:** TFT Bot V5  
**Bắt Buộc Tuân Thủ** | **Cập nhật:** 2026-04-19

---

## 🚫 Hard Guardrails (KHÔNG BAO GIỜ PHẠM LUẬT)

Những rule này **không thể thương lượng**. Vi phạm sẽ làm bot chạy sai hoặc performance tệ.

### 1. KHÔNG Dùng Browser Tools Khi Coding

**Rule:** Không dùng browser automation (Playwright, Selenium, Puppeteer) trong sessions coding.

**Tại sao:**

- Làm phân tâm khỏi task chính
- Tốn tokens không cần thiết
- Có thể gây infinite loops

**Ngoại lệ:** Chạy tests headless để verify:

```powershell
# ✅ OK: Automated test
pytest tests/test_vision.py -v

# ❌ KHÔNG OK: Manual browser exploration
```

---

### 2. LUÔN Chạy Tests Sau Khi Sửa Code

**Rule:** Thực thi `pytest tests/ -v` sau bất kỳ sửa đổi code nào.

**Tại sao:**

- Bắt regressions sớm
- Đảm bảo functionality cũ không mất
- Validate features mới hoạt động

**Procedure:**

```powershell
# Sau khi sửa bất kỳ file .py nào:
pytest tests/ -v

# Nếu tests fail:
# 1. Fix lỗi
# 2. Chạy lại tests
# 3. Chỉ commit khi tất cả pass
```

---

### 3. LUÔN Chạy Diagnostic Trước Khi Deploy

**Rule:** Thực thi `python main.py --diagnose` trước khi deploy changes.

**Tại sao:**

- Validate vision pipeline
- Check OCR accuracy
- Verify calibration
- Bắt integration issues

**Procedure:**

```powershell
# Pre-deployment checklist:
python main.py --diagnose
# Review output:
# - OCR results correct?
# - Shop detection working?
# - Bench detection working?
# - No errors in logs?
```

---

### 4. KHÔNG BAO GIỜ Hardcode Tọa Độ

**Rule:** Luôn dùng `get_scale_factor()` và `scale_coordinate()` từ `board.py`.

**Tại sao:**

- Hỗ trợ resolutions khác 1920x1080
- Future-proof khi resolution thay đổi
- Enables dynamic scaling

**Example:**

```python
# ❌ SAI: Hardcoded coordinates
shop_slot_x = 100
shop_slot_y = 200

# ✅ ĐÚNG: Scaled coordinates
from board import get_scale_factor
scale_x, scale_y = get_scale_factor()
shop_slot_x = int(100 * scale_x)
shop_slot_y = int(200 * scale_y)
```

---

### 5. KHÔNG BAO GIỜ So Sánh Tên Champions Trực Tiếp

**Rule:** Luôn dùng `normalize_champion_name()` từ `config.py`.

**Tại sao:**

- Xử lý apostrophes (`Kai'Sa` → `KaiSa`)
- Xử lý spaces (`Twisted Fate` → `TwistedFate`)
- Xử lý aliases (`Miss Fortune` → `MissFortune`)

**Example:**

```python
# ❌ SAI: Direct comparison
if champion == "Kai'Sa":
    buy_champion()

# ✅ ĐÚNG: Normalized comparison
from config import normalize_champion_name
if normalize_champion_name(champion) == "KaiSa":
    buy_champion()
```

---

### 6. KHÔNG BAO GIỜ Sửa Tên Champions/Items Mà Không Update Config

**Rule:** Khi thêm champions hoặc items mới, cập nhật `config.py` và `item_data.py`.

**Tại sao:**

- Đảm bảo consistency trong codebase
- Prevent buy/sell errors
- Maintains canonical name mapping

**Procedure:**

```python
# 1. Thêm vào CHAMPION_COSTS trong config.py
CHAMPION_COSTS = {
    "NewChampion": 3,
    # ... existing champions
}

# 2. Thêm vào NAME_ALIASES nếu cần
NAME_ALIASES = {
    "NewChampion Alias": "NewChampion",
}

# 3. Thêm vào ITEM_RECIPES trong item_data.py (nếu item mới)
ITEM_RECIPES["NewItem"] = ["Component1", "Component2"]
```

---

### 7. KHÔNG BAO GIỜ Poll Game State Nhanh Hơn 0.35s

**Rule:** Minimum poll interval là 0.35 seconds (350ms).

**Tại sao:**

- Prevent CPU overload
- Mimics human reaction time
- Avoid race conditions

**Example:**

```python
# ❌ SAI: Too fast (100ms)
while True:
    snapshot = capture_ui()
    time.sleep(0.1)

# ✅ ĐÚNG: 350ms interval
while True:
    snapshot = capture_ui()
    time.sleep(0.35)
```

---

### 8. KHÔNG BAO GIỜ Gửi Inputs Trong Combat Phase

**Rule:** Chỉ gửi mouse/keyboard inputs durante planning phase.

**Tại sao:**

- Inputs trong combat bị waste (shop locked)
- Có thể gây misclicks
- Breaks game flow

**Procedure:**

```python
from bot_types import GamePhase

phase = detect_game_phase(snapshot)

if phase == GamePhase.PLANNING:
    # ✅ OK: Execute actions
    execute_round_logic()
elif phase == GamePhase.COMBAT:
    # ❌ STOP: No actions during combat
    poll_only()
```

---

### 9. KHÔNG BAO GIỜ Commit Mà Không Có Conventional Commit Message

**Rule:** Dùng conventional commit format: `feat:`, `fix:`, `chore:`, etc.

**Tại sao:**

- Clear commit history
- Easy to revert/identify changes
- Professional project maintenance

**Example:**

```bash
# ❌ SAI: Vague message
git commit -m "updated stuff"

# ✅ ĐÚNG: Conventional commit
git commit -m "feat: add anti-assassin positioning mode"
git commit -m "fix: OCR threshold for gold detection"
git commit -m "chore: update champion costs for patch 17.2"
```

---

## ✅ Soft Guardrails (KHUYẾN NGHỊ)

Những best practices này cải thiện code quality và maintainability.

### 1. Thêm Type Hints

**Guideline:** Dùng type hints cho tất cả functions mới.

**Example:**

```python
# ✅ Good: Type hints
def calculate_interest(gold: int) -> int:
    return min(gold // 10, 5)

# ❌ Avoid: No type hints
def calculate_interest(gold):
    return min(gold // 10, 5)
```

---

### 2. Định Nghĩa `__all__` Trong Modules

**Guideline:** Explicitly declare public API với `__all__`.

**Example:**

```python
# config.py
__all__ = [
    "CHAMPION_COSTS",
    "NAME_ALIASES",
    "normalize_champion_name",
    "load_comp",
    "get_champion_cost",
]
```

---

### 3. Dùng Logging, Không Print

**Guideline:** Dùng `logging.getLogger(__name__)` thay vì `print()`.

**Example:**

```python
import logging
logger = logging.getLogger(__name__)

# ✅ Good: Logging
logger.info(f"Gold: {gold}, Level: {level}")

# ❌ Avoid: Print
print(f"Gold: {gold}, Level: {level}")
```

---

### 4. Follow 4-Space Indentation

**Guideline:** Dùng 4 spaces cho indentation (không tabs, không 2 spaces).

**Example:**

```python
# ✅ Good: 4 spaces
def calculate_gold():
    if gold >= 50:
        interest = 5
    else:
        interest = gold // 10

# ❌ Avoid: Tabs or 2 spaces
```

---

### 5. Dùng snake_case Cho Functions/Modules

**Guideline:** Function và module names dùng snake_case.

**Example:**

```python
# ✅ Good: snake_case
def calculate_interest():
    pass

# ❌ Avoid: camelCase
def calculateInterest():
    pass
```

---

### 6. Dùng UPPER_SNAKE_CASE Cho Constants

**Guideline:** Constants dùng UPPER_SNAKE_CASE.

**Example:**

```python
# ✅ Good: UPPER_SNAKE_CASE
CHAMPION_COSTS = {"Aatrox": 1}
DEFAULT_ECONOMY_CONFIG = {"strategy": "fast_8"}

# ❌ Avoid: camelCase or lowercase
championCosts = {"Aatrox": 1}
default_economy_config = {"strategy": "fast_8"}
```

---

## 🧪 Pre-Commit Checklist

Trước khi commit bất kỳ changes nào:

```markdown
- [ ] Tests passing: `pytest tests/ -v`
- [ ] Diagnostic clean: `python main.py --diagnose`
- [ ] No hardcoded coordinates (dùng `get_scale_factor()`)
- [ ] Champion names normalized (dùng `normalize_champion_name()`)
- [ ] Type hints added cho new functions
- [ ] `__all__` defined trong new modules
- [ ] Logging used (không print)
- [ ] 4-space indentation
- [ ] Conventional commit message
- [ ] `docs/CHECK_IN.md` updated
```

---

## 🚨 Xử Lý Vi Phạm Guardrail

### Nếu Thấy Violation

1. **Dừng ngay lập tức** — Không continue với violated guardrails
2. **Fix violation** — Revert hoặc correct code
3. **Run tests** — Verify no damage done
4. **Document lesson** — Thêm vào `KONDUCTOR_MEMORY.md`

### Example Fix

```python
# ❌ Violation found: Hardcoded coordinates
shop_x = 100
shop_y = 200

# ✅ Fix applied:
from board import get_scale_factor
scale_x, scale_y = get_scale_factor()
shop_x = int(100 * scale_x)
shop_y = int(200 * scale_y)

# ✅ Tests run:
pytest tests/test_vision.py -v  # All pass

# ✅ Diagnostic run:
python main.py --diagnose  # No errors
```

---

## 📊 Guardrail Compliance Tracking

| Guardrail                                 | Compliance Rate | Last Violation | Status       |
| ----------------------------------------- | --------------- | -------------- | ------------ |
| NO Browser Tools                          | 100%            | -              | ✅ Excellent |
| ALWAYS Run Tests                          | 100%            | -              | ✅ Excellent |
| ALWAYS Run Diagnostic                     | 100%            | -              | ✅ Excellent |
| NO Hardcoded Coords                       | 98%             | 2026-04-15     | ⚠️ Minor     |
| NO Direct Champion Compare                | 100%            | -              | ✅ Excellent |
| NEVER Modify Names Without Config         | 100%            | -              | ✅ Excellent |
| NEVER Poll < 0.35s                        | 100%            | -              | ✅ Excellent |
| NEVER Input During Combat                 | 100%            | -              | ✅ Excellent |
| NEVER Commit Without Conventional Message | 100%            | -              | ✅ Excellent |

---

## 🔗 Related Files

- `KONDUCTOR.md` — Main contract với core rules
- `.konductor/memory/KONDUCTOR_MEMORY.md` — Anti-patterns and best practices
- `.konductor/memory/KONDUCTOR_ADR_HISTORY.md` — Architecture decisions
- `docs/CHECK_IN.md` — Current session progress
- `docs/CUSTOM_SKILLS.md` — Project-specific skills

---

**Enforcement:** Tất cả AI agents PHẢI tôn trọng guardrails này.  
**Review:** Guardrails reviewed weekly và updated khi cần.
