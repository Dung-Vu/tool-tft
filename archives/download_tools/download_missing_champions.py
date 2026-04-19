"""
Download missing Set 17 champion images from tftactics.gg
"""
import os
import sys
import requests
from pathlib import Path

# Fix Windows console encoding
if sys.platform == 'win32':
    sys.stdout.reconfigure(encoding='utf-8')

# Missing champions for Set 17
MISSING_CHAMPIONS = {
    "Talon": "Talon",
    "Meepsie": "Meepsie", 
    "Urgot": "Urgot",
    "AurelionSol": "AurelionSol",
    "Sett": "Sett",
    "Xerath": "Xerath",
    "Bard": "Bard",
}

# TFTactics.gg CDN URL pattern
# Example: https://sunderarmor.com/characters/Skin/17/Talon.png
TFTACTICS_CDN = "https://sunderarmor.com/characters/Skin/17/{champ}.png"

# Output directory
OUTPUT_DIR = Path("assets/champions")

def download_champion(name: str, url: str) -> bool:
    """Download champion image from URL."""
    output_path = OUTPUT_DIR / f"{name}.png"
    
    try:
        response = requests.get(url, timeout=10, headers={
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36'
        })
        if response.status_code == 200:
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, 'wb') as f:
                f.write(response.content)
            print(f"[OK] Downloaded: {name}.png")
            return True
        else:
            print(f"[FAIL {response.status_code}]: {name}")
            return False
    except Exception as e:
        print(f"[ERROR] {name}: {e}")
        return False

def main():
    print("Downloading missing Set 17 champion images from tftactics.gg...\n")
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    
    downloaded = []
    for champ_name, file_name in MISSING_CHAMPIONS.items():
        url = TFTACTICS_CDN.format(champ=file_name)
        if download_champion(champ_name, url):
            downloaded.append(champ_name)
    
    print(f"\nDownload complete!")
    print(f"Downloaded: {len(downloaded)}/{len(MISSING_CHAMPIONS)} champions")
    
    if downloaded:
        print(f"\nSuccessfully downloaded: {', '.join(downloaded)}")

if __name__ == "__main__":
    main()
