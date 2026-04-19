# Custom Skills — TFT Bot V5

**Konductor Workflow Extension** | **Created:** 2026-04-19

---

## 🎯 Custom Skills Là Gì?

Custom skills là **project-specific capabilities** mà AI agents có thể dùng thay vì generic tools. Chúng cung cấp:

- Project logic được scope an toàn
- Deterministic behavior
- Không hallucination risk
- Reusable patterns

---

## 📚 Available Skills

### 1. `sync_knowledge_base` — Đồng Bộ Documentation Mới

**Mục đích:** Tự động sync markdown blogs/docs mới vào project knowledge base

**Cách dùng:**

```markdown
Khi thêm documentation mới:

1. Tạo file trong folder `docs/`
2. Thêm reference trong `KONDUCTOR.md`
3. Update `docs/CHECK_IN.md` với sync log
```

**Example:**

```python
# Pseudo-code for skill execution
def sync_knowledge_base(doc_path: str):
    # 1. Validate markdown
    # 2. Copy to docs/
    # 3. Update index
    # 4. Log in CHECK_IN.md
    pass
```

---

### 2. `validate_comp_config` — Validate Comp JSON

**Mục đích:** Đảm bảo composition configs hợp lệ trước khi load

**Validation Rules:**

- Required fields: `name`, `champions`, `board_positions`
- Champion names phải tồn tại trong `CHAMPION_COSTS`
- Board positions phải hợp lệ (row 0-5, col 0-6)
- Level targets phải có valid stage keys

**Cách dùng:**

```powershell
python -c "from config import load_comp; load_comp('comps/my_comp.json')"
```

**Checklist:**

- [ ] `name` field present
- [ ] `champions` list not empty
- [ ] `board_positions` có coordinates hợp lệ
- [ ] Tất cả champions tồn tại trong `config.py`
- [ ] Economy settings hợp lệ (nếu có)
- [ ] Positioning settings hợp lệ (nếu có)

---

### 3. `capture_ui_region` — Calibrate UI Region

**Mục đích:** Capture và calibrate UI regions cho vision system

**Supported Regions:**

- Shop slots (5 positions)
- Bench slots (9 positions)
- Item bench slots (10 positions)
- Board hex coordinates
- OCR regions (gold, level, stage, timer, HP)

**Cách dùng:**

```powershell
python calibrate.py
python capture_champions.py
python capture_items.py
python capture_digits.py
```

**Post-Capture:**

1. Verify templates trong `assets/`
2. Test với `python main.py --diagnose`
3. Update `calibration.json` nếu cần

---

### 4. `run_diagnostics` — Full System Diagnostic

**Mục đích:** Comprehensive system check trước khi deployment

**Diagnostic Steps:**

1. Load comp config
2. Capture screenshot
3. Run OCR (gold, level, stage, timer, HP)
4. Detect shop champions
5. Detect bench champions
6. Detect item bench
7. Detect board state
8. Validate calibration

**Cách dùng:**

```powershell
python main.py --diagnose
python main.py --calibration-report
```

**Output:**

- `debug_frames/diagnostic_*.png` — annotated screenshot
- `logs/tft_bot.log` — diagnostic logs
- Console output — summary report

---

### 5. `test_vision_pipeline` — Test Vision Functions

**Mục đích:** Validate vision pipeline với test images

**Test Cases:**

- Template matching (champions, items, digits)
- OCR accuracy (gold, level, stage, timer)
- Phase detection (planning, combat, carousel)
- Board state detection (occupied slots)

**Cách dùng:**

```powershell
pytest tests/test_vision.py -v
pytest tests/test_ocr.py -v
```

**Success Criteria:**

- All tests pass
- OCR accuracy > 95%
- Template match score > threshold
- Phase detection correct

---

### 6. `analyze_economy_performance` — Analyze Economy Logs

**Mục đích:** Review economy decisions từ JSONL logs

**Log Location:** `logs/tft_rounds.jsonl`

**Analysis:**

```python
import json

with open('logs/tft_rounds.jsonl') as f:
    rounds = [json.loads(line) for line in f]

# Check economy decisions
for round in rounds:
    gold = round['gold']
    level = round['level']
    actions = round['actions']

    # Did bot hold 50+ for interest?
    # Did bot roll at right stage?
    # Did bot buy XP optimally?
```

**Metrics:**

- Average gold per round
- Interest gold earned
- XP spend efficiency
- Roll-down timing

---

### 7. `validate_positioning` — Check Positioning Logic

**Mục đích:** Đảm bảo positioning AI hoạt động đúng

**Test Scenarios:**

- Default mode (spread positioning)
- Anti-assassin mode (corners + bodyguards)
- Anti-shroud mode (staggered)
- Adaptive mode (context-aware)

**Cách dùng:**

```powershell
python main.py --debug
# Position units manually
# Verify overlay shows correct positions
```

**Validation:**

- Units ở expected positions
- Carries được bảo vệ
- Tanks ở phía trước
- Không clumping (trừ khi intentional)

---

### 8. `check_guardrail_compliance` — Enforce Guardrails

**Mục đích:** Verify code changes tôn trọng guardrails

**Guardrail Checklist:**

- [ ] Tests passing (`pytest tests/ -v`)
- [ ] Diagnosis clean (`python main.py --diagnose`)
- [ ] No hardcoded coordinates (dùng `get_scale_factor()`)
- [ ] Champion names normalized (`normalize_champion_name()`)
- [ ] Type hints added
- [ ] `__all__` defined trong modules
- [ ] Conventional commit message

**Cách dùng:**

```powershell
# Pre-commit checklist
pytest tests/ -v
python main.py --diagnose
git diff --check
git commit -m "feat: description"
```

---

## 🛠️ Tạo Custom Skills Mới

### Template

````markdown
### `skill_name` — Skill Description

**Mục đích:** Skill này làm gì

**Cách dùng:**

```powershell
command to run
```
````

**Steps:**

1. Step 1
2. Step 2
3. Step 3

**Success Criteria:**

- Criterion 1
- Criterion 2
- Criterion 3

**Example:**

```python
# Example code
def skill_name(param1, param2):
    # Implementation
    pass
```

```

### Guidelines
- Keep skills focused (single responsibility)
- Document usage clearly
- Provide examples
- Define success criteria
- Link to related files

---

## 📊 Skill Usage Tracking

| Skill | Frequency | Last Used | Status |
|-------|-----------|-----------|--------|
| `sync_knowledge_base` | Weekly | 2026-04-19 | ✅ Active |
| `validate_comp_config` | Per-comp | 2026-04-19 | ✅ Active |
| `capture_ui_region` | Per-patch | 2026-04-19 | ✅ Active |
| `run_diagnostics` | Per-session | 2026-04-19 | ✅ Active |
| `test_vision_pipeline` | Per-change | 2026-04-19 | ✅ Active |
| `analyze_economy_performance` | Post-game | - | 🔄 TBD |
| `validate_positioning` | Per-comp | 2026-04-19 | ✅ Active |
| `check_guardrail_compliance` | Per-commit | 2026-04-19 | ✅ Active |

---

## 🔗 Integration với AI Agents

### Cho Claude/Cursor/Gemini

Khi làm việc trên TFT bot, AI agents nên:

1. **Đọc skills trước khi coding:**
```

@KONDUCTOR.md
@docs/CUSTOM_SKILLS.md

Task: [Describe task]

I'll use skill: `skill_name`
Steps: [Follow skill documentation]

````

2. **Execute skill steps:**
- Follow documented procedure
- Validate results
- Update `docs/CHECK_IN.md`

3. **Log skill usage:**
```markdown
## Skills Used
- `skill_name` — [Purpose]
````

---

**Cập nhật cuối:** 2026-04-19  
**Maintained By:** AI agents + human oversight
