# TFT Bot - Core Logic Implementation

**3 Tính năng cốt lõi:**
1. ✅ Tự động mua tướng
2. ✅ Tự động roll
3. ✅ Tự động sắp xếp đội hình

---

## 📋 MỤC TIÊU

Implement **3 core features** hoạt động được ngay, không cần các tính năng phức tạp khác.

**Scope:**
- ✅ Focus vào combat logic (mua gì, roll khi nào, position ra sao)
- ❌ KHÔNG implement: auto queue, surrender, end-game handling
- ❌ KHÔNG implement: complex economy, analytics, LCU integration

---

## 🎯 FEATURE 1: TỰ ĐỘNG MUA TƯỚNG

### 1.1 Architecture

```
shop_detector.py → champion_matcher.py → buy_controller.py
     ↓                    ↓                    ↓
Nhận diện 5 slot    Match với comp list    Click mua tướng
shop
```

### 1.2 Code Implementation

#### **File: `shop_detector.py`**

```python
"""
Shop Detection Module - Nhận diện 5 tướng trong shop
"""
import cv2
import numpy as np
from dataclasses import dataclass
from typing import List, Optional
import pyautogui

@dataclass
class ShopSlot:
    """Thông tin 1 slot trong shop"""
    index: int  # 0-4
    x: int      # Tọa độ X
    y: int      # Tọa độ Y
    width: int  # Chiều ngang
    height: int # Chiều cao
    champion_name: Optional[str] = None  # Tên tướng (sau khi OCR)
    cost: Optional[int] = None  # Cost (1-5, sau khi detect color)
    stars: int = 1  # Số sao (1-3)

class ShopDetector:
    """Nhận diện shop và 5 slot tướng"""
    
    # Tọa độ 5 shop slots (1920x1080)
    SHOP_SLOT_COORDS = [
        (290, 890),   # Slot 0
        (445, 890),   # Slot 1
        (600, 890),   # Slot 2
        (755, 890),   # Slot 3
        (910, 890),   # Slot 4
    ]
    
    SLOT_SIZE = (140, 160)  # (width, height)
    
    def __init__(self):
        self.slots = self._create_slot_regions()
    
    def _create_slot_regions(self) -> List[ShopSlot]:
        """Tạo regions cho 5 shop slots"""
        slots = []
        for i, (x, y) in enumerate(self.SHOP_SLOT_COORDS):
            slots.append(ShopSlot(
                index=i,
                x=x,
                y=y,
                width=self.SLOT_SIZE[0],
                height=self.SLOT_SIZE[1]
            ))
        return slots
    
    def capture_shop(self) -> List[np.ndarray]:
        """
        Capture 5 shop slots từ screenshot.
        Returns: List of 5 images (one per slot)
        """
        screenshot = pyautogui.screenshot()
        screenshot = np.array(screenshot)
        screenshot = cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)
        
        slot_images = []
        for slot in self.slots:
            x, y = slot.x, slot.y
            w, h = slot.width, slot.height
            
            # Extract slot region
            slot_img = screenshot[y:y+h, x:x+w]
            slot_images.append(slot_img)
        
        return slot_images
    
    def get_slot_screen_coords(self, slot_index: int) -> tuple[int, int]:
        """
        Get screen coordinates to click for a slot.
        Returns: (center_x, center_y)
        """
        if slot_index < 0 or slot_index > 4:
            raise ValueError(f"Invalid slot index: {slot_index}")
        
        slot = self.slots[slot_index]
        center_x = slot.x + slot.width // 2
        center_y = slot.y + slot.height // 2
        
        return (center_x, center_y)
```

---

#### **File: `champion_matcher.py`**

```python
"""
Champion Matcher - Nhận diện tướng trong shop slot
Sử dụng: OCR + Template Matching + Cost Color Detection
"""
import cv2
import numpy as np
from typing import Optional, Dict, List
import os

class ChampionMatcher:
    """Match champions trong shop với comp list"""
    
    def __init__(self, comp_champions: List[str], template_dir: str = "assets/champions"):
        """
        Args:
            comp_champions: List tên tướng cần mua (e.g., ["Teemo", "Caitlyn", "Kaisa"])
            template_dir: Folder chứa template images
        """
        self.comp_champions = set(comp_champions)
        self.template_dir = template_dir
        self.templates = self._load_templates()
    
    def _load_templates(self) -> Dict[str, np.ndarray]:
        """Load champion templates từ folder"""
        templates = {}
        
        if not os.path.exists(self.template_dir):
            print(f"Warning: Template dir not found: {self.template_dir}")
            return templates
        
        for filename in os.listdir(self.template_dir):
            if filename.endswith('.png') or filename.endswith('.jpg'):
                # Extract champion name from filename (e.g., "Teemo.png" -> "Teemo")
                name = os.path.splitext(filename)[0]
                
                # Only load if in comp list
                if name in self.comp_champions:
                    template_path = os.path.join(self.template_dir, filename)
                    template = cv2.imread(template_path)
                    if template is not None:
                        templates[name] = template
                        print(f"Loaded template: {name}")
        
        print(f"Loaded {len(templates)} champion templates")
        return templates
    
    def detect_champion(self, slot_image: np.ndarray) -> Optional[str]:
        """
        Detect champion in a shop slot.
        
        Args:
            slot_image: Image of shop slot
        
        Returns:
            Champion name if detected and in comp list, None otherwise
        """
        if not self.templates:
            # Fallback: OCR if no templates
            return self._ocr_champion_name(slot_image)
        
        best_match = None
        best_confidence = 0.0
        
        # Try matching with each template
        for name, template in self.templates.items():
            confidence = self._match_template(slot_image, template)
            
            if confidence > best_confidence and confidence > 0.75:
                best_confidence = confidence
                best_match = name
        
        if best_match:
            print(f"Detected: {best_match} (confidence: {best_confidence:.2f})")
            return best_match
        
        return None
    
    def _match_template(self, slot_image: np.ndarray, template: np.ndarray) -> float:
        """
        Match template against slot image.
        Returns: Confidence score (0.0 - 1.0)
        """
        # Resize slot to match template size
        slot_resized = cv2.resize(slot_image, (template.shape[1], template.shape[0]))
        
        # Template matching
        result = cv2.matchTemplate(slot_resized, template, cv2.TM_CCOEFF_NORMED)
        _, confidence, _, _ = cv2.minMaxLoc(result)
        
        return confidence
    
    def _ocr_champion_name(self, slot_image: np.ndarray) -> Optional[str]:
        """
        Fallback: OCR champion name from slot.
        (Implement sau nếu cần)
        """
        # TODO: Implement PaddleOCR
        return None
    
    def detect_cost(self, slot_image: np.ndarray) -> Optional[int]:
        """
        Detect champion cost from border color.
        
        Set 17 cost colors (approximate BGR):
        - 1-cost: Gray (128, 128, 128)
        - 2-cost: Green (0, 180, 0)
        - 3-cost: Blue (200, 100, 0)
        - 4-cost: Purple (180, 0, 180)
        - 5-cost: Gold (0, 200, 255)
        
        Returns: Cost (1-5) or None
        """
        # Extract border region (bottom of slot)
        h, w = slot_image.shape[:2]
        border_region = slot_image[h-20:h, :]  # Bottom 20 pixels
        
        # Calculate average color
        avg_color = np.mean(border_region, axis=(0, 1))
        
        # Compare with known cost colors
        cost_colors = {
            1: np.array([128, 128, 128]),
            2: np.array([0, 180, 0]),
            3: np.array([200, 100, 0]),
            4: np.array([180, 0, 180]),
            5: np.array([0, 200, 255]),
        }
        
        best_cost = None
        best_distance = float('inf')
        
        for cost, color in cost_colors.items():
            distance = np.linalg.norm(avg_color - color)
            if distance < best_distance:
                best_distance = distance
                best_cost = cost
        
        # Only return if close enough
        if best_distance < 50:  # Threshold
            return best_cost
        
        return None
```

---

#### **File: `buy_controller.py`**

```python
"""
Buy Controller - Control việc mua tướng
"""
import pyautogui
import time
from typing import List, Optional
from shop_detector import ShopDetector
from champion_matcher import ChampionMatcher

class BuyController:
    """Control việc mua tướng từ shop"""
    
    def __init__(self, shop_detector: ShopDetector, champion_matcher: ChampionMatcher):
        self.shop_detector = shop_detector
        self.champion_matcher = champion_matcher
    
    def buy_champions(self, gold: int, skip_costs: List[int] = None) -> List[str]:
        """
        Buy champions from shop.
        
        Args:
            gold: Current gold
            skip_costs: List of costs to skip (e.g., [4, 5] to skip expensive units)
        
        Returns:
            List of champion names bought
        """
        if skip_costs is None:
            skip_costs = []
        
        bought = []
        
        # Capture shop slots
        slot_images = self.shop_detector.capture_shop()
        
        for i, slot_img in enumerate(slot_images):
            # Detect champion
            champ_name = self.champion_matcher.detect_champion(slot_img)
            
            if champ_name is None:
                continue  # Skip if can't detect
            
            # Detect cost
            cost = self.champion_matcher.detect_cost(slot_img)
            
            if cost is None:
                cost = 1  # Default to 1 if can't detect
            
            # Check if should buy
            should_buy = (
                champ_name in self.champion_matcher.comp_champions and
                cost not in skip_costs and
                gold >= cost
            )
            
            if should_buy:
                print(f"Buying {champ_name} (cost: {cost}, gold: {gold})")
                
                # Click to buy
                self._click_buy(i)
                
                bought.append(champ_name)
                gold -= cost
                
                time.sleep(0.3)  # Small delay between buys
        
        return bought
    
    def _click_buy(self, slot_index: int):
        """Click to buy champion from slot"""
        x, y = self.shop_detector.get_slot_screen_coords(slot_index)
        
        # Move and click
        pyautogui.click(x, y)
        
        print(f"Clicked slot {slot_index} at ({x}, {y})")
```

---

## 🎲 FEATURE 2: TỰ ĐỘNG ROLL

### 2.1 Architecture

```
roll_detector.py → roll_controller.py
     ↓                    ↓
Nhận diện reroll    Click reroll button
button & gold       (khi đủ gold)
```

### 2.2 Code Implementation

#### **File: `roll_detector.py`**

```python
"""
Roll Detector - Nhận diện reroll button và gold
"""
import cv2
import numpy as np
import pyautogui
from dataclasses import dataclass

@dataclass
class RollButton:
    """Reroll button info"""
    x: int
    y: int
    width: int
    height: int
    is_available: bool = True  # True if button is clickable (not on cooldown)

class RollDetector:
    """Detect reroll button and gold"""
    
    # Reroll button coordinates (1920x1080)
    REROLL_BUTTON = {
        'x': 250,
        'y': 950,
        'width': 80,
        'height': 80
    }
    
    # Gold display coordinates
    GOLD_REGION = {
        'x': 870,
        'y': 976,
        'width': 60,
        'height': 30
    }
    
    def get_reroll_button_coords(self) -> tuple[int, int]:
        """Get center coordinates of reroll button"""
        btn = self.REROLL_BUTTON
        center_x = btn['x'] + btn['width'] // 2
        center_y = btn['y'] + btn['height'] // 2
        return (center_x, center_y)
    
    def detect_reroll_available(self) -> bool:
        """
        Detect if reroll button is available (not on cooldown).
        Cooldown: Button is grayed out.
        
        Returns:
            True if reroll is available
        """
        screenshot = pyautogui.screenshot()
        screenshot = np.array(screenshot)
        screenshot = cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)
        
        # Extract button region
        btn = self.REROLL_BUTTON
        x, y = btn['x'], btn['y']
        w, h = btn['width'], btn['height']
        
        button_img = screenshot[y:y+h, x:x+w]
        
        # Check if button is colored (available) or gray (cooldown)
        # Available: Has color (yellow/gold)
        # Cooldown: Mostly gray
        
        avg_color = np.mean(button_img, axis=(0, 1))
        saturation = self._calculate_saturation(button_img)
        
        # If saturation > threshold, button is colored (available)
        return saturation > 20
    
    def _calculate_saturation(self, image: np.ndarray) -> float:
        """Calculate average saturation of image"""
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)
        _, saturation, _ = cv2.split(hsv)
        return np.mean(saturation)
    
    def detect_gold(self) -> int:
        """
        Detect current gold from UI.
        
        Returns:
            Gold amount (0 if can't detect)
        """
        screenshot = pyautogui.screenshot()
        screenshot = np.array(screenshot)
        
        # Extract gold region
        gold = self.GOLD_REGION
        x, y = gold['x'], gold['y']
        w, h = gold['width'], gold['height']
        
        gold_img = screenshot[y:y+h, x:x+w]
        
        # TODO: Implement OCR to read gold number
        # For now, return placeholder
        # In production: Use PaddleOCR
        
        return 0  # Placeholder
```

---

#### **File: `roll_controller.py`**

```python
"""
Roll Controller - Control việc roll shop
"""
import pyautogui
import time
from roll_detector import RollDetector
from typing import Callable

class RollController:
    """Control việc reroll shop"""
    
    def __init__(self, roll_detector: RollDetector):
        self.roll_detector = roll_detector
    
    def roll_shop(self, min_gold: int = 0, max_rolls: int = 10):
        """
        Roll shop multiple times.
        
        Args:
            min_gold: Minimum gold to keep (don't roll below this)
            max_rolls: Maximum number of rolls
        """
        rolls_made = 0
        
        while rolls_made < max_rolls:
            # Check gold
            current_gold = self.roll_detector.detect_gold()
            
            if current_gold < min_gold + 2:  # Need 2 gold per roll
                print(f"Not enough gold to roll. Current: {current_gold}, Min: {min_gold}")
                break
            
            # Check if reroll available
            if not self.roll_detector.detect_reroll_available():
                print("Reroll on cooldown, waiting...")
                time.sleep(1.0)
                continue
            
            # Click reroll
            self._click_reroll()
            
            rolls_made += 1
            print(f"Roll {rolls_made}/{max_rolls} made")
            
            time.sleep(0.5)  # Wait for shop to update
        
        print(f"Rolling complete. Made {rolls_made} rolls.")
    
    def _click_reroll(self):
        """Click reroll button"""
        x, y = self.roll_detector.get_reroll_button_coords()
        pyautogui.click(x, y)
        print(f"Clicked reroll button at ({x}, {y})")
```

---

## 📐 FEATURE 3: TỰ ĐỘNG SẮP XẾP ĐỘI HÌNH

### 3.1 Architecture

```
board_detector.py → positioning_planner.py → position_controller.py
     ↓                      ↓                       ↓
Nhận diện board      Lên kế hoạch position    Drag & drop champions
hex grid             (carry, frontline)       lên board
```

### 3.2 Code Implementation

#### **File: `board_detector.py`**

```python
"""
Board Detector - Nhận diện board hex grid
"""
import cv2
import numpy as np
import pyautogui
from dataclasses import dataclass
from typing import List, Optional, Tuple

@dataclass
class HexPosition:
    """Một hex trên board"""
    row: int  # 0-6 (top to bottom)
    col: int  # 0-7 (left to right)
    x: int    # Screen X
    y: int    # Screen Y

class BoardDetector:
    """Detect board hex grid"""
    
    # Board coordinates (1920x1080)
    BOARD_TOP_LEFT = (420, 450)
    HEX_WIDTH = 105
    HEX_HEIGHT = 95
    
    # Hex grid: 7 rows x 8 columns (but not all positions valid)
    # Valid positions form a diamond shape
    VALID_HEX_POSITIONS = [
        # Row 0 (top)
        (0, 3), (0, 4),
        # Row 1
        (1, 2), (1, 3), (1, 4), (1, 5),
        # Row 2
        (2, 1), (2, 2), (2, 3), (2, 4), (2, 5), (2, 6),
        # Row 3 (middle)
        (3, 0), (3, 1), (3, 2), (3, 3), (3, 4), (3, 5), (3, 6), (3, 7),
        # Row 4
        (4, 1), (4, 2), (4, 3), (4, 4), (4, 5), (4, 6),
        # Row 5
        (5, 2), (5, 3), (5, 4), (5, 5),
        # Row 6 (bottom)
        (6, 3), (6, 4),
    ]
    
    def __init__(self):
        self.hex_positions = self._calculate_hex_coords()
    
    def _calculate_hex_coords(self) -> List[HexPosition]:
        """Calculate screen coordinates for each hex"""
        positions = []
        
        for row, col in self.VALID_HEX_POSITIONS:
            # Offset every other row
            x_offset = (col * self.HEX_WIDTH) + (row % 2) * (self.HEX_WIDTH // 2)
            y_offset = row * self.HEX_HEIGHT
            
            x = self.BOARD_TOP_LEFT[0] + x_offset
            y = self.BOARD_TOP_LEFT[1] + y_offset
            
            positions.append(HexPosition(row=row, col=col, x=x, y=y))
        
        return positions
    
    def get_hex_at(self, row: int, col: int) -> Optional[HexPosition]:
        """Get hex position by row/col"""
        for hex_pos in self.hex_positions:
            if hex_pos.row == row and hex_pos.col == col:
                return hex_pos
        return None
    
    def get_bench_positions(self) -> List[Tuple[int, int]]:
        """
        Get bench slot coordinates.
        Returns: List of (x, y) tuples for 9 bench slots
        """
        bench_y = 820
        bench_slots = []
        
        for i in range(9):
            x = 540 + (i * 105)
            bench_slots.append((x, bench_y))
        
        return bench_slots
    
    def detect_occupied_hexes(self) -> List[HexPosition]:
        """
        Detect which hex positions are occupied by champions.
        
        Returns:
            List of occupied hex positions
        """
        screenshot = pyautogui.screenshot()
        screenshot = np.array(screenshot)
        screenshot = cv2.cvtColor(screenshot, cv2.COLOR_RGB2BGR)
        
        occupied = []
        
        for hex_pos in self.hex_positions:
            # Extract hex region
            x, y = hex_pos.x, hex_pos.y
            w, h = self.HEX_WIDTH, self.HEX_HEIGHT
            
            hex_region = screenshot[y:y+h, x:x+w]
            
            # Check if occupied (detect champion presence)
            if self._is_hex_occupied(hex_region):
                occupied.append(hex_pos)
        
        return occupied
    
    def _is_hex_occupied(self, hex_region: np.ndarray) -> bool:
        """Check if a hex has a champion on it"""
        # Simple heuristic: Check variance/brightness
        # Occupied hex has more detail (champion model)
        
        gray = cv2.cvtColor(hex_region, cv2.COLOR_BGR2GRAY)
        variance = np.var(gray)
        
        # Empty hex: Low variance (just grass/ground)
        # Occupied hex: High variance (champion model)
        return variance > 620.0  # Threshold from your board.py
```

---

#### **File: `positioning_planner.py`**

```python
"""
Positioning Planner - Lên kế hoạch position
"""
from dataclasses import dataclass
from typing import List, Dict, Optional
from board_detector import BoardDetector, HexPosition

@dataclass
class ChampionPosition:
    """Position plan for a champion"""
    champion_name: str
    target_row: int
    target_col: int
    is_carry: bool = False
    is_tank: bool = False

class PositioningPlanner:
    """Plan champion positioning"""
    
    def __init__(self, board_detector: BoardDetector):
        self.board_detector = board_detector
        self.carry_name: Optional[str] = None
        self.tank_names: List[str] = []
    
    def set_comp(self, comp: Dict):
        """
        Set composition config.
        
        Args:
            comp: Composition dict with 'carry' and 'champions'
        """
        self.carry_name = comp.get('carry')
        self.tank_names = comp.get('tanks', [])
    
    def plan_positions(self, owned_champions: List[str]) -> List[ChampionPosition]:
        """
        Plan positions for owned champions.
        
        Args:
            owned_champions: List of champions owned
        
        Returns:
            List of ChampionPosition plans
        """
        plans = []
        occupied = set()  # Track occupied positions
        
        # 1. Position carry first (backline, protected)
        if self.carry_name and self.carry_name in owned_champions:
            carry_pos = self._find_carry_position(occupied)
            if carry_pos:
                plans.append(ChampionPosition(
                    champion_name=self.carry_name,
                    target_row=carry_pos.row,
                    target_col=carry_pos.col,
                    is_carry=True
                ))
                occupied.add((carry_pos.row, carry_pos.col))
        
        # 2. Position tanks (frontline)
        for tank_name in self.tank_names:
            if tank_name in owned_champions:
                tank_pos = self._find_tank_position(occupied)
                if tank_pos:
                    plans.append(ChampionPosition(
                        champion_name=tank_name,
                        target_row=tank_pos.row,
                        target_col=tank_pos.col,
                        is_tank=True
                    ))
                    occupied.add((tank_pos.row, tank_pos.col))
        
        # 3. Position remaining champions (fill board)
        for champ_name in owned_champions:
            if champ_name == self.carry_name or champ_name in self.tank_names:
                continue  # Already positioned
            
            pos = self._find_fill_position(occupied)
            if pos:
                plans.append(ChampionPosition(
                    champion_name=champ_name,
                    target_row=pos.row,
                    target_col=pos.col
                ))
                occupied.add((pos.row, pos.col))
        
        return plans
    
    def _find_carry_position(self, occupied: set) -> Optional[HexPosition]:
        """Find protected backline position for carry"""
        # Prefer bottom-center (rows 5-6, cols 3-4)
        priority_positions = [
            (6, 3), (6, 4),  # Bottom row
            (5, 3), (5, 4),  # Row above
        ]
        
        for row, col in priority_positions:
            if (row, col) not in occupied:
                return self.board_detector.get_hex_at(row, col)
        
        # Fallback: Any backline position
        return self._find_backline_position(occupied)
    
    def _find_backline_position(self, occupied: set) -> Optional[HexPosition]:
        """Find any backline position (rows 4-6)"""
        for hex_pos in self.board_detector.hex_positions:
            if hex_pos.row >= 4 and (hex_pos.row, hex_pos.col) not in occupied:
                return hex_pos
        return None
    
    def _find_tank_position(self, occupied: set) -> Optional[HexPosition]:
        """Find frontline position for tank"""
        # Prefer top-center (rows 0-2, cols 2-5)
        priority_positions = [
            (0, 3), (0, 4),  # Top row
            (1, 2), (1, 3), (1, 4), (1, 5),  # Row 1
            (2, 2), (2, 3), (2, 4), (2, 5),  # Row 2
        ]
        
        for row, col in priority_positions:
            if (row, col) not in occupied:
                return self.board_detector.get_hex_at(row, col)
        
        # Fallback: Any frontline position
        return self._find_frontline_position(occupied)
    
    def _find_frontline_position(self, occupied: set) -> Optional[HexPosition]:
        """Find any frontline position (rows 0-2)"""
        for hex_pos in self.board_detector.hex_positions:
            if hex_pos.row <= 2 and (hex_pos.row, hex_pos.col) not in occupied:
                return hex_pos
        return None
    
    def _find_fill_position(self, occupied: set) -> Optional[HexPosition]:
        """Find any available position"""
        for hex_pos in self.board_detector.hex_positions:
            if (hex_pos.row, hex_pos.col) not in occupied:
                return hex_pos
        return None
```

---

#### **File: `position_controller.py`**

```python
"""
Position Controller - Thực thi positioning
"""
import pyautogui
import time
from typing import List, Optional
from board_detector import BoardDetector
from positioning_planner import PositioningPlanner, ChampionPosition

class PositionController:
    """Execute champion positioning"""
    
    def __init__(self, board_detector: BoardDetector, planner: PositioningPlanner):
        self.board_detector = board_detector
        self.planner = planner
    
    def execute_positioning(self, plans: List[ChampionPosition]):
        """
        Execute positioning plan.
        
        Args:
            plans: List of ChampionPosition plans
        """
        bench_slots = self.board_detector.get_bench_positions()
        
        for plan in plans:
            # Find champion on bench
            bench_index = self._find_champion_on_bench(plan.champion_name, bench_slots)
            
            if bench_index is None:
                print(f"Champion {plan.champion_name} not found on bench")
                continue
            
            # Get target hex
            target_hex = self.board_detector.get_hex_at(plan.target_row, plan.target_col)
            
            if target_hex is None:
                print(f"Invalid target position: ({plan.target_row}, {plan.target_col})")
                continue
            
            # Drag from bench to board
            self._drag_champion(bench_slots[bench_index], (target_hex.x, target_hex.y))
            
            print(f"Positioned {plan.champion_name} at ({plan.target_row}, {plan.target_col})")
            time.sleep(0.5)
    
    def _find_champion_on_bench(self, champion_name: str, bench_slots: List[tuple]) -> Optional[int]:
        """
        Find champion on bench.
        
        Returns:
            Bench slot index (0-8) or None
        """
        # TODO: Implement champion detection on bench
        # For now, return first available slot
        # In production: Use template matching or OCR
        
        return 0  # Placeholder
    
    def _drag_champion(self, from_pos: tuple[int, int], to_pos: tuple[int, int]):
        """Drag champion from bench to board"""
        x1, y1 = from_pos
        x2, y2 = to_pos
        
        # Move to source
        pyautogui.moveTo(x1, y1, duration=0.3)
        pyautogui.mouseDown()
        
        time.sleep(0.2)
        
        # Drag to target
        pyautogui.moveTo(x2, y2, duration=0.5)
        pyautogui.mouseUp()
        
        print(f"Dragged from ({x1}, {y1}) to ({x2}, {y2})")
```

---

## 🚀 INTEGRATION: MAIN LOOP

### **File: `core_bot.py`**

```python
"""
Core Bot - Main loop integrating all 3 features
"""
import time
from shop_detector import ShopDetector
from champion_matcher import ChampionMatcher
from buy_controller import BuyController
from roll_detector import RollDetector
from roll_controller import RollController
from board_detector import BoardDetector
from positioning_planner import PositioningPlanner
from position_controller import PositionController

class CoreTFTBot:
    """Core TFT Bot with 3 features"""
    
    def __init__(self, comp: dict):
        """
        Initialize bot with composition.
        
        Args:
            comp: Composition dict
                {
                    "name": "My Comp",
                    "champions": ["Teemo", "Caitlyn", ...],
                    "carry": "Caitlyn",
                    "tanks": ["Malphite", "Amumu"],
                    "economy": {...}
                }
        """
        self.comp = comp
        
        # Initialize modules
        self.shop_detector = ShopDetector()
        self.champion_matcher = ChampionMatcher(comp['champions'])
        self.buy_controller = BuyController(self.shop_detector, self.champion_matcher)
        
        self.roll_detector = RollDetector()
        self.roll_controller = RollController(self.roll_detector)
        
        self.board_detector = BoardDetector()
        self.planner = PositioningPlanner(self.board_detector)
        self.planner.set_comp(comp)
        self.position_controller = PositionController(self.board_detector, self.planner)
    
    def run_combat_phase(self, gold: int):
        """
        Run one combat phase (planning phase).
        
        Args:
            gold: Current gold amount
        """
        print(f"\n=== Combat Phase (Gold: {gold}) ===")
        
        # 1. Buy champions
        print("\n[1] Buying champions...")
        bought = self.buy_controller.buy_champions(gold)
        print(f"Bought: {bought}")
        
        # 2. Roll if needed
        if self._should_roll(gold):
            print("\n[2] Rolling shop...")
            self.roll_controller.roll_shop(min_gold=30, max_rolls=5)
        
        # 3. Position champions
        print("\n[3] Positioning champions...")
        owned = self._get_owned_champions()  # TODO: Implement
        plans = self.planner.plan_positions(owned)
        self.position_controller.execute_positioning(plans)
        
        print("\n=== Combat Phase Complete ===\n")
    
    def _should_roll(self, gold: int) -> bool:
        """Decide if should roll"""
        # Simple rule: Roll if gold > 50
        return gold > 50
    
    def _get_owned_champions(self) -> list:
        """Get list of owned champions"""
        # TODO: Implement bench/board detection
        return self.comp['champions'][:5]  # Placeholder

# Usage
if __name__ == "__main__":
    comp = {
        "name": "Test Comp",
        "champions": ["Teemo", "Caitlyn", "Malphite", "Kaisa", "Amumu"],
        "carry": "Kaisa",
        "tanks": ["Malphite", "Amumu"],
    }
    
    bot = CoreTFTBot(comp)
    
    # Run combat phase
    bot.run_combat_phase(gold=55)
```

---

## 📝 NEXT STEPS

### Phase 1: Setup (1 ngày)
- [ ] Create files: `shop_detector.py`, `champion_matcher.py`, `buy_controller.py`
- [ ] Create files: `roll_detector.py`, `roll_controller.py`
- [ ] Create files: `board_detector.py`, `positioning_planner.py`, `position_controller.py`
- [ ] Capture Set 17 templates (champions)

### Phase 2: Test (2 ngày)
- [ ] Test shop detection (manual)
- [ ] Test buy logic (manual)
- [ ] Test roll logic (manual)
- [ ] Test positioning (manual)

### Phase 3: Integrate (1 ngày)
- [ ] Create `core_bot.py`
- [ ] Run full combat phase
- [ ] Debug & fix issues

---

**Total: 4 ngày cho MVP 3 tính năng core!** 🚀
