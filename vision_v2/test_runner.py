"""
Vision V2 - Test Runner

Quick tests for all vision_v2 modules.
"""

from __future__ import annotations

import sys


def run_all_tests() -> int:
    """Run all tests."""
    print("=" * 60)
    print("Vision V2 - Test Runner")
    print("=" * 60)
    print()
    
    # Test 1: Imports
    print("Test 1: Imports...")
    try:
        from vision_v2 import (
            capture_screen,
            ScreenshotCapture,
            TemplateMatcher,
            ColorDetector,
            StateMachine,
            SimpleStrategy,
            DebugOverlay,
            GameState,
        )
        print("  [OK] All imports successful")
    except ImportError as e:
        print(f"  [FAIL] Import failed: {e}")
        return 1
    
    # Test 2: State Machine
    print("Test 2: State Machine...")
    try:
        sm = StateMachine()
        sm.transition(GameState.PLANNING, "test")
        print(f"  [OK] State machine working (state={sm.state.name})")
    except Exception as e:
        print(f"  [FAIL] State machine failed: {e}")
    
    # Test 3: Strategy
    print("Test 3: Strategy...")
    try:
        from vision_v2 import UISnapshot, ShopSlot, ChampionDetection
        
        snapshot = UISnapshot(
            timestamp=0.0,
            gold=55,
            level=5,
            stage="3-2",
            hp=45,
            shop_slots=[],
        )
        
        comp = {"name": "Test", "champions": ["KaiSa"], "carry": "KaiSa"}
        strategy = SimpleStrategy(comp)
        plan = strategy.decide(snapshot)
        print(f"  [OK] Strategy working ({len(plan.actions)} actions)")
    except Exception as e:
        print(f"  [FAIL] Strategy failed: {e}")
    
    # Test 4: Debug Overlay
    print("Test 4: Debug Overlay...")
    try:
        import numpy as np
        overlay = DebugOverlay()
        img = np.zeros((100, 100, 3), dtype=np.uint8)
        result = overlay.render(img)
        print(f"  [OK] Debug overlay working ({result.shape})")
    except Exception as e:
        print(f"  [FAIL] Debug overlay failed: {e}")
    
    # Test 5: Template Matcher
    print("Test 5: Template Matcher...")
    try:
        from pathlib import Path
        template_dir = Path("assets/champions")
        if template_dir.exists():
            matcher = TemplateMatcher(str(template_dir))
            print(f"  [OK] Loaded {len(matcher.templates)} templates")
        else:
            print("  [SKIP] Template directory not found")
    except Exception as e:
        print(f"  [FAIL] Template matcher failed: {e}")
    
    print()
    print("=" * 60)
    print("All basic tests completed!")
    print("=" * 60)
    return 0


if __name__ == "__main__":
    exit_code = run_all_tests()
    sys.exit(exit_code)
