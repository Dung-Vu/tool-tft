# LCU Hybrid Bot - Architecture Summary

## Overview

TFT Bot V5 giờ đây sử dụng **hybrid approach** kết hợp LCU API + Computer Vision để đạt độ chính xác cao nhất.

## Data Flow

```
┌─────────────────────────────────────────────────────────┐
│                    Main Loop (main.py)                   │
│  - F4 hotkey toggles LCU usage                           │
│  - Initializes LCUConnector + DataFusionEngine           │
└─────────────────────────────────────────────────────────┘
                          │
         ┌────────────────┴────────────────┐
         │                                 │
         ▼                                 ▼
┌─────────────────┐              ┌─────────────────┐
│  LCU Connector  │              │  Vision Engine  │
│  (lobby only)   │              │  (always)       │
│  - Exact gold   │              │  - Board state  │
│  - Exact HP     │              │  - Items        │
│  - Exact level  │              │  - Shop champs  │
│  - Shop data    │              │  - OCR fallback │
└─────────────────┘              └─────────────────┘
         │                                 │
         └────────────────┬────────────────┘
                          │
                          ▼
              ┌───────────────────────┐
              │  DataFusionEngine     │
              │  - Priority matrix    │
              │  - Auto-fallback      │
              │  - Cache management   │
              └───────────────────────┘
                          │
                          ▼
              ┌───────────────────────┐
              │  GameStateMachine     │
              │  (uses fused data)    │
              └───────────────────────┘
```

## Priority Matrix

| Data Type | LCU Available | In Game | Priority | Reason |
|-----------|---------------|---------|----------|--------|
| Gold | ✅ | ❌ N/A | **LCU** | Exact value, no OCR errors |
| HP | ✅ | ❌ N/A | **LCU** | Exact value |
| Level | ✅ | ❌ N/A | **LCU** | Exact value |
| Shop Champions | ⚠️ Limited | ✅ Full | **Vision** | Better template matching in-game |
| Shop Costs | ✅ Exact | ❌ N/A | **LCU** | Exact costs from API |
| Board State | ❌ N/A | ✅ Yes | **Vision** | LCU doesn't provide |
| Items | ❌ N/A | ✅ Yes | **Vision** | LCU doesn't provide |

## Key Files

### `lcu_connector.py`
- Singleton connector to Riot LCU API
- HTTP + WebSocket support
- Methods:
  - `connect()` - Connect to LCU
  - `get_tft_stats()` - Gold, HP, level
  - `get_tft_shop_data()` - Shop champions
  - `in_game()` - Check if disconnected (in-game)
- Uses `lockfile` for authentication

### `data_fusion.py`
- `DataFusionEngine` class
- Priority matrix implementation
- Auto-fallback when LCU disconnects
- Cache management for stale data
- Toggle flag (F4 hotkey)

### `main.py`
- Initialize LCU at startup
- F4 hotkey to toggle LCU
- Pass fusion engine to GameStateMachine

### `game_state.py`
- Uses fused gold/HP/level
- Logs data source for debugging

## Hotkeys

| Key | Function |
|-----|----------|
| F1 | Toggle AUTO MODE |
| F2 | Toggle DEBUG OVERLAY |
| F3 | Dump diagnostics |
| **F4** | **Toggle LCU API usage** |
| SPACE | Manual planning cycle |
| R | Reroll shop |
| F | Buy XP |
| ESC | Quit |

## Usage

### With League Client Running

1. Open League client (TFT mode)
2. Run bot:
   ```bash
   python main.py --comp comps/custom_comp.json
   ```
3. Bot auto-detects LCU connection
4. F4 to toggle LCU on/off

### Without League Client

- Bot falls back to vision-only mode
- Works exactly like before (V5 vision-only)

## Logging

```
2026-04-16 10:30:00 [INFO] LCU connected: PlayerName (port 62471)
2026-04-16 10:30:00 [INFO] Data Fusion: Hybrid mode (LCU + Vision)
2026-04-16 10:30:05 [DEBUG] Gold (LCU): 50
2026-04-16 10:30:05 [DEBUG] HP (LCU): 100
2026-04-16 10:30:05 [DEBUG] Level (LCU): 7
```

## Benefits

1. **Accuracy**: No more OCR errors for gold/HP/level
2. **Reliability**: Auto-fallback to vision when LCU disconnects
3. **Transparency**: Logs show data source for debugging
4. **Flexibility**: F4 toggle for testing

## Limitations

- LCU only works in lobby/champ select
- LCU disconnects when game starts (Riot security)
- Vision still needed for board state + items

## Troubleshooting

### LCU Not Connecting

1. Check League client is running
2. Run as administrator (for lockfile access)
3. Check `logs/tft_bot.log` for errors

### Data Inaccurate

- Check F4 status (LCU might be disabled)
- Look for "Data source: Vision" in logs
- Vision fallback is working as designed

## Rollback

To disable LCU entirely:

1. F4 to toggle off
2. Or remove LCU imports from `main.py`
3. Bot reverts to vision-only mode

## Future Enhancements

- [ ] LCU shop cost extraction (needs API research)
- [ ] WebSocket event subscription for real-time updates
- [ ] Champ select automation via LCU (risky - detection)
- [ ] Auto-comp selection from LCU lobby data
