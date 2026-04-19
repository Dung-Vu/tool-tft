# TFT Bot - API Approach Analysis

**Câu hỏi:** Tại sao không dùng API để mua tướng, roll, position thay vì computer vision?

---

## 🔍 PHÂN TÍCH KIẾN TRÚC TFT

### Game Architecture

```
┌─────────────────┐         HTTP/WebSocket        ┌─────────────────┐
│   Game Client   │ ◄───────────────────────────► │   Riot Server   │
│   (League.exe)  │                               │  (Authoritative)│
└─────────────────┘                               └─────────────────┘
        │                                                 │
        │                                                 │
        ▼                                                 ▼
┌─────────────────┐                               ┌─────────────────┐
│   Local Memory  │                               │   Game State    │
│   - Gold        │                               │   - Validated   │
│   - Shop        │                               │   - Synced      │
│   - Board       │                               │   - Broadcast   │
└─────────────────┘                               └─────────────────┘
```

---

## ❌ VẤN ĐỀ VỚI API APPROACH

### 1. **TFT KHÔNG có Public API cho In-Game Actions**

Riot Games cung cấp API cho:
- ✅ Match history (sau game kết thúc)
- ✅ Player stats
- ✅ Leaderboards
- ❌ **KHÔNG có API cho actions trong game** (mua tướng, roll, position)

**Lý do:**
- Game state là **server-authoritative**
- Actions được gửi qua **internal protocol** (không phải REST API)
- Protocol này **encrypted** và **obfuscated**

---

### 2. **LCU API Chỉ Dùng Cho Champion Select**

LCU (League Client Update) API có thể:
- ✅ Queue cho game
- ✅ Chọn champion (trong champion select)
- ✅ Xem summoner info
- ❌ **KHÔNG điều khiển được TFT gameplay**

**Ví dụ LCU API:**
```python
# LCU API - Chỉ cho champion select
requests.post(
    'https://127.0.0.1:2999/lol-champ-select/v1/session/actions',
    json={'championId': 157}  # Pick Yasuo
)

# Nhưng KHÔNG có endpoint cho:
# - Mua tướng trong TFT shop
# - Roll shop
# - Position champions
```

---

### 3. **Game Client Communication Là Internal Protocol**

Khi bạn mua tướng trong TFT:

```
Client → Server: Internal packet (binary, encrypted)
{
    "packetType": 0x4A,
    "payload": <encrypted binary data>,
    "sessionId": "...",
    "timestamp": 1234567890
}

Server → Client: Game state update
{
    "gold": 48,
    "shop": [...],
    "board": [...],
    "phase": "planning"
}
```

**Vấn đề:**
- Protocol không public
- Binary format, không phải JSON
- Encrypted với session key
- Có checksum/validation

---

### 4. **Riot Anti-Cheat (Vanguard)**

Vanguard monitors:
- ❌ Memory injection
- ❌ DLL hooks
- ❌ Packet manipulation
- ❌ External processes interfering with game

**Nếu bạn intercept API/packets:**
- High risk bị detect
- Account có thể bị ban
- Hardware ban có thể xảy ra

---

## ✅ GIẢI PHÁP THAY THẾ

### Option 1: **Memory Reading** (Safe hơn Vision)

Đọc trực tiếp từ game memory thay vì API:

```python
import pymem

# Open game process
pm = pymem.Pymem("League of Legends.exe")

# Read gold from memory address
gold_address = find_pattern(pm, "gold_pattern")
gold = pm.read_int(gold_address)

# Read shop champions
shop_address = find_pattern(pm, "shop_pattern")
shop_data = pm.read_bytes(shop_address, 256)
```

**Ưu điểm:**
- ✅ 100% chính xác (không false positives như vision)
- ✅ Real-time (không delay)
- ✅ Không cần calibration
- ✅ Safe nếu chỉ READ (không WRITE)

**Nhược điểm:**
- ⚠️ Cần tìm memory addresses (changes mỗi patch)
- ⚠️ Pattern scanning cần reverse engineering
- ⚠️ Vẫn có risk bị Vanguard detect

**Tools cần:**
- `pymem` hoặc `pymemprocess`
- Cheat Engine để tìm addresses
- Pattern scanner

---

### Option 2: **Hybrid - Vision + Memory**

Kết hợp memory reading + minimal vision:

```python
# Memory cho state (reliable)
gold = read_gold_from_memory()
shop = read_shop_from_memory()

# Vision chỉ cho actions (khi cần)
if should_buy(champion):
    click_shop_slot(slot_index)  # Vision để click
```

**Ưu điểm:**
- ✅ Best of both worlds
- ✅ Reliable state từ memory
- ✅ Simple actions từ vision
- ✅ Lower risk (không inject code)

---

### Option 3: **Pure Vision** (Current approach)

Chỉ dùng computer vision:

```python
# Everything from vision
screenshot = pyautogui.screenshot()
gold = ocr_gold(screenshot)
shop = detect_champions(screenshot)
```

**Ưu điểm:**
- ✅ Safe nhất (không touch memory/packets)
- ✅ Không cần reverse engineering
- ✅ Educational (học computer vision)

**Nhược điểm:**
- ❌ Less reliable (lighting, resolution issues)
- ❌ Slower (screenshot + processing)
- ❌ Cần calibration

---

## 🎯 KHUYẾN NGHỊ

### **Nếu muốn 100% reliable:**

→ **Memory Reading** (Option 1)

**Steps:**
1. Dùng Cheat Engine tìm memory addresses cho:
   - Gold
   - Shop champions (5 slots)
   - Board state
   - Stage/Round

2. Viết pattern scanner để auto-find addresses mỗi patch

3. Read memory thay vì vision

4. Vẫn dùng vision/pyautogui cho actions (click, drag)

**Code example:**
```python
# File: memory_reader.py
import pymem
import re

class TFTMemoryReader:
    def __init__(self):
        self.pm = pymem.Pymem("League of Legends.exe")
        self.gold_address = None
        self.shop_address = None
    
    def find_patterns(self):
        """Find memory addresses using patterns"""
        # Gold pattern (example - needs reverse engineering)
        gold_pattern = b'\x89\x05\x00\x00\x00\x00\x8B\x45'
        
        for match in pymem.pattern.pattern_scan_all(
            self.pm, gold_pattern, return_multiple=True
        ):
            # Extract address from pattern
            self.gold_address = match + 0x10
            break
        
        print(f"Found gold at: 0x{self.gold_address:x}")
    
    def read_gold(self) -> int:
        """Read current gold"""
        if self.gold_address:
            return self.pm.read_int(self.gold_address)
        return 0
    
    def read_shop(self) -> list:
        """Read shop champions"""
        # Similar pattern scanning for shop
        pass

# Usage
reader = TFTMemoryReader()
reader.find_patterns()
gold = reader.read_gold()
print(f"Current gold: {gold}")
```

---

### **Nếu muốn safe + educational:**

→ **Pure Vision** (Option 3 - current approach)

Nhưng **cải thiện**:
1. Dùng OCR thay vì template matching
2. Add confidence scoring
3. Better error handling
4. Dynamic calibration

---

### **Nếu muốn best balance:**

→ **Hybrid** (Option 2)

```python
# Memory cho state
gold = read_gold_memory()
shop = read_shop_memory()

# Vision cho actions
if should_buy(shop[0]):
    pyautogui.click(slot_0_coords)
```

---

## 📊 SO SÁNH CÁC APPROACH

| Approach | Reliability | Safety | Complexity | Risk |
|----------|-------------|--------|------------|------|
| **API** | ❌ Không khả thi | N/A | N/A | N/A |
| **Memory** | ✅ 100% | ⚠️ Medium | 🔴 High | ⚠️ Medium |
| **Hybrid** | ✅ 90% | ✅ High | 🟡 Medium | ✅ Low |
| **Vision** | ⚠️ 70-80% | ✅ Highest | 🟢 Low | ✅ Lowest |

---

## 🔬 REVERSE ENGINEERING TFT (Nếu muốn Memory approach)

### Tools cần:

1. **Cheat Engine** - Tìm memory addresses
2. **IDA Pro / Ghidra** - Disassemble game code
3. **Wireshark / Fiddler** - Capture network traffic
4. **Python + pymem** - Read memory

### Steps:

#### 1. Tìm Gold Address

```
1. Mở Cheat Engine
2. Attach vào League of Legends.exe
3. Scan for value: Current gold (e.g., 50)
4. Spend gold, scan again
5. Repeat until 1-2 addresses remain
6. Find what writes to this address
7. Identify pattern for pointer scanning
```

#### 2. Tìm Shop Data

```
Shop structure (推测):
struct ShopSlot {
    int championId;
    int cost;
    int stars;
    bool available;
};

ShopSlot shop[5];
```

#### 3. Pattern Scanning

```python
# Example pattern for gold
# In assembly: mov [rax+0x1A4], ebx (gold update)
# Machine code: 89 98 A4 01 00 00

pattern = b'\x89\x98\xA4\x01\x00\x00'
address = pattern_scan(pattern)
gold_offset = 0x1A4
```

---

## ⚠️ RỦI RO & CẢNH BÁO

### Memory Reading Risks:

1. **Vanguard Detection**
   - Vanguard scans for memory access
   - `pymem` có thể bị flag
   - Risk: Account suspension

2. **Address Changes**
   - Mỗi patch addresses thay đổi
   - Cần update patterns thường xuyên
   - Maintenance burden cao

3. **False Positives**
   - Pattern có thể match wrong location
   - Need validation logic
   - Crash risk if wrong address

### Mitigation:

```python
# Validate memory reads
def validate_gold(gold: int) -> bool:
    return 0 <= gold <= 999  # Reasonable range

def validate_champion_id(id: int) -> bool:
    return 1 <= id <= 1000  # Valid champion ID range

# Only read, never write
# WRITE = HIGH RISK
# READ = MEDIUM RISK
```

---

## 🚀 KẾT LUẬN & KHUYẾN NGHỊ

### **TL;DR:**

❌ **API approach KHÔNG khả thi** vì:
- Không có public API cho in-game actions
- Internal protocol encrypted
- High risk bị ban

✅ **Nên dùng Hybrid approach:**
- Memory reading cho state (gold, shop)
- Vision cho actions (click, drag)
- Balance giữa reliability + safety

### **Nếu muốn tiếp tục vision-only:**

→ Cải thiện vision core (OCR, confidence scoring)

### **Nếu muốn reliable hơn:**

→ Thêm memory reading layer

### **Nếu muốn 100% reliable & chấp nhận risk:**

→ Full memory reading (reverse engineering)

---

## 📚 TÀI LIỆU THAM KHẢO

### Memory Reading:
- [Cheat Engine Tutorial](https://www.cheatengine.org/tutorial.php)
- [pymem Documentation](https://pymem.readthedocs.io/)
- [Game Hacking Basics](https://www.gamehacking.org/)

### LCU API:
- [LCU API Docs](https://hextechdocs.dev/)
- [League Client API](https://github.com/KebsCS/lcu-docs)

### Reverse Engineering:
- [Reverse Engineering for Beginners](https://beginners.re/)
- [Game Security Lab](https://gamesecuritylab.com/)

---

**Bạn muốn đi theo hướng nào?**

1. **Tiếp tục vision-only** (safe, educational)
2. **Thêm memory reading** (hybrid, reliable)
3. **Full reverse engineering** (hardcore, 100% reliable)

Quyết định tùy bạn! 🌊
