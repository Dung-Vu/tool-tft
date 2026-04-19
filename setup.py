#!/usr/bin/env python
"""
TFT Bot V5 - Setup Wizard

Interactive setup script for first-time users.
Automatically checks dependencies, downloads templates, and guides calibration.

Usage:
    python setup.py
    python setup.py --auto  # Non-interactive mode
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# Ensure UTF-8 output on Windows
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")


# Unicode symbols for output (with ASCII fallbacks)
CHECK = "OK"
CROSS = "FAIL"
WARN = "WARN"
INFO = "INFO"


def print_header(text: str) -> None:
    """Print a formatted header."""
    print()
    print("=" * 60)
    print(f"  {text}")
    print("=" * 60)
    print()


def print_step(step_num: int, text: str) -> None:
    """Print a step header."""
    print(f"\n[Step {step_num}] {text}")
    print("-" * 40)


def check_python_version() -> bool:
    """Check if Python version is compatible."""
    version = sys.version_info
    print(f"Python version: {version.major}.{version.minor}.{version.micro}")
    
    if version.major < 3 or (version.major == 3 and version.minor < 11):
        print(f"{CROSS} Python 3.11+ is required. Please upgrade Python.")
        return False
    
    if version.major > 3 or (version.major == 3 and version.minor > 13):
        print(f"{WARN} Python 3.11-3.13 is recommended. You may encounter compatibility issues.")
        return True
    
    print(f"{CHECK} Python version is compatible")
    return True


def check_virtual_environment(auto_mode: bool = False) -> bool:
    """Check if running in a virtual environment."""
    in_venv = hasattr(sys, "real_prefix") or (
        hasattr(sys, "base_prefix") and sys.base_prefix != sys.prefix
    )
    
    if not in_venv:
        print(f"[WARN] Not running in a virtual environment.")
        print("   Recommended: python -m venv .venv")
        print("   Then: .venv\\Scripts\\Activate.ps1")
        if auto_mode:
            print("   Continuing in auto mode...")
            return True
        response = input("   Continue anyway? (y/n): ").strip().lower()
        return response == "y"
    
    print(f"[OK] Running in virtual environment")
    return True


def check_dependencies() -> tuple[bool, list[str]]:
    """Check if required dependencies are installed."""
    required_packages = [
        "cv2",  # opencv-python
        "numpy",
        "mss",
        "keyboard",
        "PIL",  # Pillow
        "requests",
        "websocket",  # websocket-client
    ]
    
    missing = []
    for package in required_packages:
        try:
            __import__(package)
            print(f"[OK] {package}")
        except ImportError:
            print(f"[FAIL] {package} - MISSING")
            missing.append(package)
    
    if missing:
        print(f"\n[FAIL] Missing packages: {', '.join(missing)}")
        print("   Run: pip install -r requirements.txt")
        return False, missing
    
    print("\n[OK] All dependencies installed")
    return True, []


def check_assets_directory() -> tuple[bool, dict[str, int]]:
    """Check asset directories and template counts."""
    asset_dirs = {
        "assets/champions": "*.png",
        "assets/items/components": "*.png",
        "assets/digits": "*.png",
        "assets/ui": "*.png",
    }
    
    counts = {}
    warnings = []
    
    for dir_path, pattern in asset_dirs.items():
        if not os.path.exists(dir_path):
            print(f"[FAIL] {dir_path} - MISSING")
            warnings.append(dir_path)
            counts[dir_path] = 0
            continue
        
        files = list(Path(dir_path).glob(pattern))
        count = len([f for f in files if not f.name.startswith(".")])
        counts[dir_path] = count
        
        if count == 0:
            print(f"[WARN] {dir_path} - EMPTY")
            warnings.append(dir_path)
        else:
            print(f"[OK] {dir_path} - {count} files")
    
    if warnings:
        print("\n[WARN] Some asset directories need templates")
        return False, counts
    
    print("\n[OK] All asset directories populated")
    return True, counts


def download_champions() -> bool:
    """Download champion templates."""
    print("Downloading champion templates...")
    try:
        result = subprocess.run(
            [sys.executable, "download_champions.py"],
            check=True,
            capture_output=True,
            text=True,
            timeout=120
        )
        print(result.stdout)
        print("[OK] Champion templates downloaded")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[FAIL] Failed to download champions: {e}")
        print(f"   Error: {e.stderr}")
        return False
    except subprocess.TimeoutExpired:
        print("[FAIL] Download timed out")
        return False
    except FileNotFoundError:
        print("[WARN] download_champions.py not found, skipping...")
        return True


def download_items() -> bool:
    """Download item templates."""
    print("Downloading item templates...")
    try:
        result = subprocess.run(
            [sys.executable, "download_items.py"],
            check=True,
            capture_output=True,
            text=True,
            timeout=60
        )
        print(result.stdout)
        print("[OK] Item templates downloaded")
        return True
    except subprocess.CalledProcessError as e:
        print(f"[FAIL] Failed to download items: {e}")
        print(f"   Error: {e.stderr}")
        return False
    except subprocess.TimeoutExpired:
        print("[FAIL] Download timed out")
        return False
    except FileNotFoundError:
        print("[WARN] download_items.py not found, skipping...")
        return True


def check_calibration() -> bool:
    """Check if calibration file exists."""
    if os.path.exists("calibration.json"):
        print("[OK] calibration.json exists")
        
        # Try to load and validate
        try:
            import json
            with open("calibration.json", "r", encoding="utf-8") as f:
                data = json.load(f)
            
            required_keys = [
                "shop_slots", "bench_slots", "item_bench_slots",
                "board_top_left", "board_bottom_right",
                "gold_region", "level_region", "stage_region",
                "round_timer_region", "carousel_center_region"
            ]
            
            missing = [k for k in required_keys if k not in data]
            if missing:
                print(f"[WARN] Calibration missing keys: {', '.join(missing)}")
                print("   Consider running: python calibrate.py")
                return False
            
            print("[OK] Calibration file is complete")
            return True
        except (json.JSONDecodeError, IOError) as e:
            print(f"[WARN] Could not read calibration: {e}")
            return False
    else:
        print("[FAIL] calibration.json not found")
        print("   Recommended: python calibrate.py")
        return False


def check_comps() -> tuple[bool, int]:
    """Check composition files."""
    comps_dir = "comps"
    if not os.path.exists(comps_dir):
        print("[FAIL] comps/ directory not found")
        return False, 0
    
    comp_files = list(Path(comps_dir).glob("*.json"))
    # Exclude template files
    comp_files = [f for f in comp_files if "template" not in f.name.lower()]
    
    if len(comp_files) == 0:
        print("[WARN] No composition files found")
        return False, 0
    
    print(f"[OK] Found {len(comp_files)} composition(s)")
    for f in comp_files:
        print(f"   - {f.name}")
    
    return True, len(comp_files)


def run_diagnostic() -> bool:
    """Run a quick diagnostic test."""
    print("Running diagnostic test...")
    try:
        result = subprocess.run(
            [sys.executable, "main.py", "--diagnose"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30
        )
        print(result.stdout)
        
        # Check for critical errors
        if "ERROR" in result.stdout or "Traceback" in result.stdout:
            print("\n[WARN] Diagnostic found issues (see output above)")
            return False
        
        print("\n[OK] Diagnostic completed successfully")
        return True
    except subprocess.TimeoutExpired:
        print("[FAIL] Diagnostic timed out")
        return False
    except Exception as e:
        print(f"[FAIL] Diagnostic failed: {e}")
        return False


def main() -> int:
    """Main setup wizard."""
    import argparse
    
    parser = argparse.ArgumentParser(description="TFT Bot V5 Setup Wizard")
    parser.add_argument("--auto", action="store_true", help="Automatic mode (no prompts)")
    parser.add_argument("--skip-calibration", action="store_true", help="Skip calibration step")
    parser.add_argument("--skip-downloads", action="store_true", help="Skip template downloads")
    args = parser.parse_args()
    
    print_header("TFT Bot V5 - Setup Wizard")
    
    print("This wizard will help you set up the TFT bot.")
    print("It will check dependencies, download templates, and verify configuration.")
    print()
    
    if not args.auto:
        input("Press ENTER to start...")
    
    issues = []
    
    # Step 1: Python version
    print_step(1, "Check Python Version")
    if not check_python_version():
        return 1
    
    # Step 2: Virtual environment
    print_step(2, "Check Virtual Environment")
    if not check_virtual_environment(auto_mode=args.auto):
        if not args.auto:
            return 1
    
    # Step 3: Dependencies
    print_step(3, "Check Dependencies")
    deps_ok, missing_deps = check_dependencies()
    if not deps_ok:
        print("\nPlease install dependencies first:")
        print("  pip install -r requirements.txt")
        if args.auto:
            print("Attempting to install dependencies...")
            try:
                subprocess.run([sys.executable, "-m", "pip", "install", "-r", "requirements.txt"], check=True)
                deps_ok, missing_deps = check_dependencies()
            except subprocess.CalledProcessError:
                print("Failed to auto-install dependencies")
                return 1
        else:
            response = input("\nAfter installing, continue setup? (y/n): ").strip().lower()
            if response != "y":
                return 1
            # Recheck
            deps_ok, missing_deps = check_dependencies()
            if not deps_ok:
                return 1
    
    # Step 4: Asset directories
    print_step(4, "Check Asset Templates")
    assets_ok, asset_counts = check_assets_directory()
    
    if not args.skip_downloads:
        if not assets_ok or asset_counts.get("assets/champions", 0) == 0:
            if args.auto:
                print("Auto-downloading champion templates...")
                download_champions()
            else:
                response = input("\nDownload champion templates? (y/n): ").strip().lower()
                if response == "y":
                    if not download_champions():
                        issues.append("Failed to download champions")
        
        if asset_counts.get("assets/items/components", 0) < 10:
            if args.auto:
                print("Auto-downloading item templates...")
                download_items()
            else:
                response = input("\nDownload item templates? (y/n): ").strip().lower()
                if response == "y":
                    if not download_items():
                        issues.append("Failed to download items")
    
    # Step 5: Calibration
    print_step(5, "Check Calibration")
    calib_ok = check_calibration()
    if not calib_ok and not args.skip_calibration:
        print("\nCalibration is recommended for best accuracy.")
        if args.auto:
            print("Skipping calibration in auto mode (run manually with: python calibrate.py)")
        else:
            response = input("Run calibration now? (y/n): ").strip().lower()
            if response == "y":
                try:
                    subprocess.run([sys.executable, "calibrate.py"], check=True)
                except subprocess.CalledProcessError:
                    issues.append("Calibration failed")
                except KeyboardInterrupt:
                    print("Calibration cancelled")
                    issues.append("Calibration skipped")
    
    # Step 6: Compositions
    print_step(6, "Check Compositions")
    comps_ok, comp_count = check_comps()
    if not comps_ok:
        issues.append("No valid compositions found")
    
    # Step 7: Diagnostic
    print_step(7, "Run Diagnostic Test")
    print("This will capture a snapshot and check detection.")
    
    run_diag = False
    if args.auto:
        print("Running diagnostic in auto mode...")
        run_diag = True
    else:
        response = input("Run diagnostic? (y/n): ").strip().lower()
        if response == "y":
            run_diag = True
    
    if run_diag:
        if not run_diagnostic():
            issues.append("Diagnostic found issues")
    
    # Summary
    print_header("Setup Summary")
    
    if not issues:
        print("[OK] Setup completed successfully!")
        print()
        print("You can now run the bot:")
        print("  python main.py")
        print()
        print("Or with a specific composition:")
        print("  python main.py --comp comps\\kaisa_fast8.json")
        print()
        print("For debugging:")
        print("  python main.py --debug")
        print()
        return 0
    else:
        print("[WARN] Setup completed with issues:")
        for issue in issues:
            print(f"   - {issue}")
        print()
        print("You can still run the bot, but some features may not work correctly.")
        print("Fix the issues above and re-run setup if needed.")
        print()
        return 1


if __name__ == "__main__":
    sys.exit(main())
