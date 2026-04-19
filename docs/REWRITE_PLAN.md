# TFT Bot V5 - Rewrite Plan

**Version:** 2.0  
**Date:** 2026-04-19  
**Status:** 🚧 Planning  
**Target:** PC Native (Windows 10/11)

---

## 🎯 MỤC TIÊU

Xây dựng lại TFT Bot từ đầu với focus vào:
1. **Học tập & Research** - Hiểu sâu về computer vision, game automation
2. **Code sạch, maintainable** - Dễ debug, dễ mở rộng
3. **Reliable** - Hoạt động ổn định với Set 17
4. **PC Native** - Không cần emulator, trải nghiệm mượt mà

---

## 📊 PHÂN TÍCH HIỆN TRẠNG

### ✅ Những gì ĐANG HOẠT ĐỘNG

1. **Project structure** - Tốt, modular
2. **Type hints** - Đầy đủ (`bot_types.py`)
3. **Config system** - JSON-based cho comps
4. **Calibration system** - Có foundation

### ❌ Những gì KHÔNG HOẠT ĐỘNG

#### 1. Vision Core (`vision_core.py`)

**Vấn đề:**
- Template matching threshold quá thấp (`0.65`) → false positives
- Champion templates từ Set 11, không khớp Set 17
- Cost border colors đã thay đổi (Set 17 có màu khác)
- OCR regions hardcoded, không dynamic theo resolution
- Không có confidence scoring → khó debug

**Screenshot analysis:**
```
Set 17 UI khác biệt:
- Shop: Có "Mua KN" button, "Đổi lại" button (reroll)
- Gold: Hiển thị trong box xanh lá
- Level: Hiển thị bên cạnh gold
- Stage: Top center (2-1)
- Board: Hex grid vẫn giữ nguyên
- Champion names: Có dấu tiếng Việt (Teemo, Caitlyn, AstroX...)
```

#### 2. Strategy Engine (`strategy.py`)

**Vấn đề:**
- Tính toán phức tạp nhưng input từ vision sai → output sai
- Economy logic quá nhiều rules nhưng không test real
- Positioning plan không áp dụng được vì board detection fail
- Không có fallback khi vision fail

#### 3. Board Calibration (`board.py`)

**Vấn đề:**
- Hardcoded coordinates cho 1920x1080
- `calibration.json` có nhưng không được validate
- Không có auto-detect regions từ screenshot
- Hex grid detection không hoạt động

#### 4. Game State Machine

**Vấn đề:**
- Không có explicit state machine
- Phase transitions không clear (Planning → Combat)
- Không handle: leaver, reconnect, AFK warning
- No timeout handling

#### 5. Error Handling & Logging

**Vấn đề:**
- Logging không đủ chi tiết
- Không có structured logging (JSON)
- Khó trace bug từ logs
- No metrics/analytics

---

## 🔧 GIẢI PHÁP REWRITE

### Phase 1: Vision Core Rewrite (ƯU TIÊN CAO) ⭐

#### 1.1 Architecture mới

```
vision_v2/
├── __init__.py          # Public API
├── capture.py           # Screenshot capture (mss, PIL)
├── ocr.py               # OCR engine (Tesseract, PaddleOCR)
├── template.py          # Template matching (OpenCV)
├── color.py             # Color detection (cost borders)
├── regions.py           # UI region detection
└── types.py             # Vision data types
```

#### 1.2 OCR-First Approach

**Thay vì:**
```python
# Template matching - fail với Set 17
champ = match_template(slot, "kaisa_set11.png")
```

**Dùng:**
```python
# OCR + Color detection - works với mọi set
name = ocr_champion_name(slot_roi)      # "Kai'Sa"
cost = detect_cost_color(border_roi)     # 5 (gold border)
stars = detect_star_count(slot_roi)      # 2 (two stars)
```

**Lợi ích:**
- Không cần capture 100+ champion templates
- Works với mọi set, mọi language
- Fast hơn (1 OCR call vs 100 template matches)

#### 1.3 Dynamic Region Detection

**Auto-detect UI regions từ screenshot:**

```python
def detect_ui_regions(screenshot: np.ndarray) -> UIRegions:
    # Detect shop: Find 5 horizontal slots at bottom
    shop_y = find_shop_y(screenshot)  # Scan bottom 20%
    shop_slots = detect_shop_slots(screenshot, shop_y)
    
    # Detect gold: Find green box with number
    gold_region = detect_gold_box(screenshot)
    
    # Detect stage: Find text at top center
    stage_region = detect_stage_text(screenshot)
    
    return UIRegions(
        shop_slots=shop_slots,
        gold=gold_region,
        stage=stage_region,
        # ...
    )
```

#### 1.4 Confidence Scoring

```python
@dataclass
class DetectionResult:
    name: str
    confidence: float  # 0.0 - 1.0
    bbox: tuple[int, int, int, int]
    metadata: dict
    
    @property
    def is_reliable(self) -> bool:
        return self.confidence > 0.85

# Usage
champ = detect_champion(slot)
if champ.is_reliable:
    buy_champion(champ.name)
else:
    log_warning(f"Low confidence: {champ.name} ({champ.confidence})")
    # Fallback: skip or manual review
```

---

### Phase 2: Game State Machine

#### 2.1 Explicit States

```python
from enum import Enum, auto

class GameState(Enum):
    NONE = auto()
    QUEUE = auto()          # Waiting in lobby
    LOADING = auto()        # Game loading
    PLANNING = auto()       # Planning phase (can buy/position)
    COMBAT = auto()         # Combat phase (cannot interact)
    CAROUSEL = auto()       # Carousel round
    END_GAME = auto()       # Game over screen
    RECONNECT = auto()      # Reconnect prompt
```

#### 2.2 State Transitions

```python
class StateMachine:
    def __init__(self):
        self.state = GameState.NONE
        self.transitions = {
            GameState.NONE: [GameState.QUEUE],
            GameState.QUEUE: [GameState.LOADING],
            GameState.LOADING: [GameState.PLANNING],
            GameState.PLANNING: [GameState.COMBAT],
            GameState.COMBAT: [GameState.PLANNING, GameState.CAROUSEL, GameState.END_GAME],
            GameState.CAROUSEL: [GameState.PLANNING],
            GameState.END_GAME: [GameState.QUEUE, GameState.NONE],
        }
    
    def transition(self, new_state: GameState) -> bool:
        if new_state in self.transitions.get(self.state, []):
            log_info(f"State: {self.state.name} → {new_state.name}")
            self.state = new_state
            return True
        log_warning(f"Invalid transition: {self.state.name} → {new_state.name}")
        return False
```

#### 2.3 Phase Detection

```python
def detect_phase(snapshot: UISnapshot) -> GameState:
    # Planning phase: Timer visible, shop visible
    if snapshot.timer_visible and snapshot.shop_visible:
        return GameState.PLANNING
    
    # Combat phase: Timer hidden or "FIGHT!" text
    if not snapshot.timer_visible or detect_fight_text(snapshot):
        return GameState.COMBAT
    
    # Carousel: Circular movement, different background
    if detect_carousel(snapshot):
        return GameState.CAROUSEL
    
    # End game: "Victory/Defeat" text
    if detect_end_screen(snapshot):
        return GameState.END_GAME
    
    return GameState.NONE
```

---

### Phase 3: Strategy Engine Simplification

#### 3.1 Core Loop

```python
class SimpleStrategy:
    def __init__(self, comp: dict):
        self.comp = comp
        self.target_units = set(comp['champions'])
        self.carry = comp.get('carry')
        
    def decide(self, snapshot: UISnapshot) -> ActionPlan:
        actions = []
        
        # 1. Buy champions (priority: target units)
        for shop_unit in snapshot.shop:
            if shop_unit.name in self.target_units:
                if snapshot.gold >= shop_unit.cost:
                    actions.append(BuyAction(shop_unit.name))
        
        # 2. Roll if needed
        if self.should_roll(snapshot):
            actions.append(RollAction())
        
        # 3. Buy XP if ahead
        if self.should_buy_xp(snapshot):
            actions.append(BuyXPAction())
        
        # 4. Position units
        if snapshot.phase == GamePhase.PLANNING:
            actions.append(PositionAction(
                self.get_positioning_plan(snapshot)
            ))
        
        return ActionPlan(actions)
    
    def should_roll(self, snapshot: UISnapshot) -> bool:
        # Simple rule: Roll at 50 gold, interest cap reached
        if snapshot.gold >= 50:
            return True
        
        # Panic roll if low HP
        if snapshot.hp < 30 and snapshot.gold > 20:
            return True
        
        return False
    
    def should_buy_xp(self, snapshot: UISnapshot) -> bool:
        # Buy XP if:
        # - Gold > 50 (interest secured)
        # - Level < target level for stage
        target_level = get_target_level(self.comp, snapshot.stage)
        return snapshot.gold > 50 and snapshot.level < target_level
```

#### 3.2 Economy Rules (Simple)

```python
INTEREST_RULES = {
    10: 1,   # 10g = 1g interest
    20: 2,   # 20g = 2g interest
    30: 3,   # 30g = 3g interest
    40: 4,   # 40g = 4g interest
    50: 5,   # 50g = 5g interest (MAX)
}

def calculate_interest(gold: int) -> int:
    for threshold, interest in sorted(INTEREST_RULES.items(), reverse=True):
        if gold >= threshold:
            return interest
    return 0

def economy_decision(gold: int, hp: int, stage: str) -> str:
    # Early game (2-1 to 3-1): Save gold for interest
    if stage_in_range(stage, "2-1", "3-1"):
        return "HOLD" if gold < 50 else "SPEND"
    
    # Mid game (3-2 to 4-1): Roll for key units
    if stage_in_range(stage, "3-2", "4-1"):
        return "ROLL" if gold > 50 else "HOLD"
    
    # Late game (4-2+): All-in
    if stage_in_range(stage, "4-2", "6-0"):
        return "ALL_IN"
    
    return "HOLD"
```

---

### Phase 4: Error Handling & Debugging

#### 4.1 Structured Logging

```python
import structlog

log = structlog.get_logger()

# Usage
log.info("game_state_change",
    old_state="PLANNING",
    new_state="COMBAT",
    round="2-1",
    gold=50,
    hp=100
)

log.error("champion_detection_failed",
    slot_index=3,
    confidence=0.45,
    threshold=0.85,
    screenshot_path="debug/slot_3.png"
)
```

#### 4.2 Debug Mode

```python
class DebugOverlay:
    def __init__(self):
        self.enabled = False
        self.show_detections = True
        self.show_regions = True
        self.show_text = True
    
    def render(self, screenshot: np.ndarray, detections: list):
        if not self.enabled:
            return screenshot
        
        # Draw bounding boxes
        for det in detections:
            color = (0, 255, 0) if det.is_reliable else (0, 0, 255)
            cv2.rectangle(screenshot, det.bbox, color, 2)
            cv2.putText(screenshot, f"{det.name} ({det.confidence:.2f})",
                       (det.bbox[0], det.bbox[1] - 10),
                       cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 1)
        
        return screenshot
```

#### 4.3 Replay System

```python
@dataclass
class GameReplay:
    game_id: str
    start_time: datetime
    events: list[GameEvent]
    final_placement: int
    
    def save(self, path: str):
        with open(path, 'w') as f:
            json.dump(asdict(self), f, indent=2, default=str)
    
    @classmethod
    def load(cls, path: str) -> 'GameReplay':
        with open(path, 'r') as f:
            data = json.load(f)
            return cls(**data)

# Usage: Replay game để debug decisions
replay = GameReplay.load("logs/game_20260419_143022.json")
for event in replay.events:
    print(f"[{event.timestamp}] {event.type}: {event.data}")
```

---

## 📋 IMPLEMENTATION CHECKLIST

### Phase 1: Vision Core (3-4 ngày)

- [ ] **Day 1:** Setup project structure
  - [ ] Create `vision_v2/` folder
  - [ ] Setup `structlog` for logging
  - [ ] Create base types (`vision_v2/types.py`)
  
- [ ] **Day 2:** OCR Engine
  - [ ] Install PaddleOCR (better for Vietnamese)
  - [ ] Implement `ocr.py`
  - [ ] Test với screenshot thực tế
  
- [ ] **Day 3:** Template & Color Detection
  - [ ] Implement `template.py` (OpenCV matching)
  - [ ] Implement `color.py` (cost border detection)
  - [ ] Capture Set 17 templates (champions, items)
  
- [ ] **Day 4:** Region Detection & Integration
  - [ ] Implement `regions.py` (auto-detect UI)
  - [ ] Integrate all modules
  - [ ] Test end-to-end

### Phase 2: State Machine (2 ngày)

- [ ] **Day 5:** State Machine Core
  - [ ] Define `GameState` enum
  - [ ] Implement `StateMachine` class
  - [ ] Add phase detection logic
  
- [ ] **Day 6:** Edge Cases
  - [ ] Handle reconnect
  - [ ] Handle leaver detection
  - [ ] Handle AFK warnings
  - [ ] Add timeout handling

### Phase 3: Strategy Engine (2 ngày)

- [ ] **Day 7:** Simple Strategy
  - [ ] Implement `SimpleStrategy` class
  - [ ] Buy logic (priority system)
  - [ ] Roll logic (threshold-based)
  
- [ ] **Day 8:** Economy & Positioning
  - [ ] Economy rules (interest, leveling)
  - [ ] Basic positioning (spread, protect carry)
  - [ ] Item recommendations

### Phase 4: Testing & Polish (3-4 ngày)

- [ ] **Day 9-10:** Testing
  - [ ] Run 10+ games
  - [ ] Log all decisions
  - [ ] Identify failure points
  
- [ ] **Day 11-12:** Bug Fixes
  - [ ] Fix vision false positives/negatives
  - [ ] Tune thresholds
  - [ ] Improve error handling
  
- [ ] **Day 13:** Documentation
  - [ ] Update README.md
  - [ ] Write usage guide
  - [ ] Create troubleshooting guide

---

## 🛠️ CÔNG CỤ & THƯ VIỆN

### Core Dependencies

```txt
# Computer Vision
opencv-python==4.10.0
numpy==1.26.4
mss==9.0.1  # Fast screenshot capture

# OCR
paddlepaddle==2.6.0  # Better for Vietnamese
paddleocr==2.9.0

# Logging
structlog==24.1.0

# Types & Data
pydantic==2.5.0  # Data validation
```

### Optional (Advanced)

```txt
# Memory reading (Phase 5)
pymem==1.13.0

# LCU API (Phase 5)
requests==2.31.0
websocket-client==1.7.0

# Analytics
pandas==2.1.0
matplotlib==3.8.0
```

---

## 📚 TÀI LIỆU THAM KHẢO

### Computer Vision

1. **OpenCV Documentation**: https://docs.opencv.org/
2. **Template Matching Tutorial**: https://docs.opencv.org/4.x/d4/dc6/tutorial_py_template_matching.html
3. **PaddleOCR**: https://github.com/PaddlePaddle/PaddleOCR

### Game Automation

1. **Alune (Mobile TFT Bot)**: https://github.com/TeamFightTacticsBots/Alune
2. **LCU API Docs**: https://hextechdocs.dev/
3. **Riot Games API**: https://developer.riotgames.com/

### Software Architecture

1. **State Machine Pattern**: https://refactoring.guru/design-patterns/state
2. **Structured Logging**: https://www.structlog.org/
3. **Clean Architecture**: https://blog.cleancoder.com/uncle-bob/2012/08/13/the-clean-architecture.html

---

## 🎓 BÀI HỌC TỪ ALUNE

### 1. Simple is Better

Alune thành công vì:
- Code đơn giản, dễ hiểu
- Không over-engineer
- Focus vào core features

**Áp dụng:**
- Remove complex economy logic
- Focus: Buy đúng tướng, roll đúng timing
- Add features từ từ, test kĩ

### 2. ADB là Key

Alune dùng ADB → works với mọi emulator, không bị detect.

**Áp dụng cho PC:**
- Không can thiệp vào game memory (chỉ read)
- Dùng SendInput thay vì pyautogui
- Vision-only mode là safe nhất

### 3. Config-Driven

Alune có config file cho mọi thứ.

**Áp dụng:**
- JSON configs cho comps
- YAML configs cho settings
- Easy to tweak without code changes

---

## ⚠️ RỦI RO & MITIGATION

### Risk 1: Vanguard Detection

**Likelihood:** Medium  
**Impact:** High (account ban)

**Mitigation:**
- Chỉ READ memory, không WRITE
- Dùng SendInput (human-like)
- Add random delays
- Không inject DLL/hooks

### Risk 2: Vision Unreliable

**Likelihood:** High  
**Impact:** Medium (bot makes bad decisions)

**Mitigation:**
- Confidence scoring
- Fallback logic
- Manual override hotkeys
- Extensive logging

### Risk 3: Set Updates

**Likelihood:** High (every 3-4 months)  
**Impact:** Medium (need to update templates)

**Mitigation:**
- OCR-first approach (no templates needed)
- Config-driven (easy to update)
- Auto-capture templates tool

---

## 🚀 NEXT STEPS

1. **Backup current code:**
   ```bash
   cd D:\tool-tft
   git checkout -b backup-before-rewrite
   ```

2. **Create new branch:**
   ```bash
   git checkout -b rewrite-v2
   ```

3. **Start Phase 1:**
   ```bash
   mkdir vision_v2
   # Begin implementation
   ```

4. **Test early, test often:**
   - Test mỗi module sau khi viết
   - Log kết quả chi tiết
   - Iterate dựa trên feedback

---

## 📝 GHI CHÚ

- **Ưu tiên:** Vision core → State machine → Strategy → Testing
- **Timeline:** 2 tuần (14 ngày) cho MVP
- **Success criteria:** Bot hoàn thành 1 game không crash
- **Stretch goal:** Win rate > 50% với tier A comps

---

**Last updated:** 2026-04-19  
**Author:** Kai (AI Assistant)  
**Status:** 🚧 Ready for implementation

---

## 🎯 TÓM TẮT 3 VIỆC CẦN LÀM NGAY

1. **Backup code hiện tại** → `git checkout -b backup-before-rewrite`
2. **Capture Set 17 templates** → Chụp shop, gold, level, stage regions
3. **Install dependencies** → `pip install opencv-python paddlepaddle paddleocr structlog`

**Ready to start?** 🌊
