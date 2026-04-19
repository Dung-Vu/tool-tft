"""
TFT Bot - LCU API Connector

Kết nối vào League Client Update API để lấy data trực tiếp từ Riot client.
Chỉ hoạt động khi League client đang chạy (trong lobby/champ select).

Usage:
    connector = LCUConnector.get_instance()
    if connector.connect():
        gold = connector.get_tft_stats()
        shop = connector.get_tft_shop_data()

Note: LCU API disconnect khi vào game thật → dùng hybrid approach:
      - Lobby/Champ Select: ưu tiên LCU
      - In Game: fallback vision
"""

import os
import json
import time
import threading
import logging
import base64
from typing import Optional, Callable, Dict, Any

import requests
from requests.auth import HTTPBasicAuth

try:
    import websocket
    HAS_WEBSOCKET = True
except ImportError:
    HAS_WEBSOCKET = False
    logging.warning("websocket-client not installed. Run: pip install websocket-client")

logger = logging.getLogger(__name__)


class LCUConnector:
    """Connector to League Client Update API.

    Singleton pattern - chỉ tạo 1 instance duy nhất để reuse connection.
    """

    _instance: Optional['LCUConnector'] = None
    _lock = threading.Lock()

    # Retry configuration
    DEFAULT_RETRY_COUNT = 3
    DEFAULT_RETRY_DELAY = 0.5
    DEFAULT_TIMEOUT = 5

    @classmethod
    def get_instance(cls) -> 'LCUConnector':
        """Get singleton instance."""
        if cls._instance is None:
            with cls._lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self):
        """Initialize connector (only once per session)."""
        if hasattr(self, '_initialized') and self._initialized:
            return

        self.creds: Optional[Dict] = None
        self.base_url: str = ""
        self.auth: Optional[HTTPBasicAuth] = None
        self.ws = None
        self.connected = False
        self._last_data_time: float = 0  # Track last successful data fetch
        self._retry_count: int = self.DEFAULT_RETRY_COUNT
        self._retry_delay: float = self.DEFAULT_RETRY_DELAY

        # Cached data
        self.summoner: Optional[Dict] = None
        self.gameflow_phase: str = ""
        self.champ_select_session: Optional[Dict] = None
        self.tft_stats: Optional[Dict] = None

        # Callbacks
        self.on_gameflow_change: Optional[Callable] = None
        self.on_champ_select_update: Optional[Callable] = None

        self._initialized = True

    def get_lockfile(self) -> Optional[Dict]:
        """Read League client lockfile to get connection info.

        Returns:
            Dict with process_id, port, token, protocol or None if not found.
        """
        paths = [
            # Standard paths
            os.path.join(os.environ.get('LOCALAPPDATA', ''), 'Riot Games', 'League of Legends', 'lockfile'),
            os.path.join(os.environ.get('PROGRAMDATA', ''), 'Riot Games', 'League of Legends', 'lockfile'),
            # Additional paths (Vietnam/Garena setup may differ)
            r"C:\Riot Games\League of Legends\lockfile",
            r"D:\Riot Games\League of Legends\lockfile",
            r"C:\Program Files\Riot Games\League of Legends\lockfile",
        ]

        for path in paths:
            if os.path.exists(path):
                try:
                    with open(path, 'r') as f:
                        data = f.read().strip().split(':')
                        # Format can be:
                        # Old: process_id:port:token:protocol
                        # New: process_name:process_id:port:token:protocol
                        if len(data) >= 5:
                            # New format with process name
                            process_id = int(data[1])
                            port = int(data[2])
                            token = data[3]
                            protocol = data[4]
                            return {
                                'process_id': process_id,
                                'port': port,
                                'token': token,
                                'protocol': protocol,
                            }
                        elif len(data) >= 4:
                            # Old format
                            return {
                                'process_id': int(data[0]),
                                'port': int(data[1]),
                                'token': data[2],
                                'protocol': data[3] if len(data) > 3 else 'https',
                            }
                except Exception as e:
                    logger.debug(f"Error reading lockfile at {path}: {e}")
        return None

    def connect(self) -> bool:
        """Connect to LCU API.

        Returns:
            True if successful, False otherwise.
        """
        self.creds = self.get_lockfile()
        if not self.creds:
            logger.warning("League client not running or lockfile not found")
            return False

        self.base_url = f"{self.creds['protocol']}://127.0.0.1:{self.creds['port']}"
        self.auth = HTTPBasicAuth('riot', self.creds['token'])

        # Test connection
        try:
            response = requests.get(
                f"{self.base_url}/lol-summoner/v1/current-summoner",
                auth=self.auth,
                verify=False,
                timeout=5
            )
            if response.status_code == 200:
                self.summoner = response.json()
                self.connected = True
                self._last_data_time = time.time()
                logger.info(f"LCU connected: {self.summoner.get('displayName', 'Unknown')} (port {self.creds['port']})")
                return True
            else:
                logger.warning(f"LCU connection failed: {response.status_code}")
                return False
        except Exception as e:
            logger.error(f"LCU connection error: {e}")
            return False

    def request(
        self,
        method: str,
        endpoint: str,
        data: Optional[Dict] = None,
        retry_count: Optional[int] = None,
    ) -> Optional[Dict]:
        """Make HTTP request to LCU API with retry logic.

        Args:
            method: HTTP method (GET, POST)
            endpoint: API endpoint
            data: Optional JSON data for POST requests
            retry_count: Number of retries (defaults to self._retry_count)

        Returns:
            JSON response or None on error.
        """
        if not self.connected:
            return None

        url = f"{self.base_url}{endpoint}"
        retries = retry_count if retry_count is not None else self._retry_count
        last_error: Exception | None = None

        for attempt in range(retries):
            try:
                timeout = self.DEFAULT_TIMEOUT
                if method == "GET":
                    response = requests.get(url, auth=self.auth, verify=False, timeout=timeout)
                elif method == "POST":
                    response = requests.post(url, json=data, auth=self.auth, verify=False, timeout=timeout)
                else:
                    raise ValueError(f"Unknown method: {method}")

                if response.status_code in (200, 201):
                    self._last_data_time = time.time()
                    return response.json()
                elif response.status_code == 404:
                    # Endpoint not found - don't retry
                    logger.debug(f"LCU {method} {endpoint}: 404 Not Found")
                    return None
                elif response.status_code >= 500:
                    # Server error - retry
                    logger.debug(f"LCU {method} {endpoint}: {response.status_code}, retrying...")
                    last_error = Exception(f"HTTP {response.status_code}")
                else:
                    logger.debug(f"LCU {method} {endpoint}: {response.status_code}")
                    return None

            except requests.exceptions.Timeout:
                logger.debug(f"LCU {method} {endpoint}: Timeout, retrying...")
                last_error = Exception("Request timeout")
            except requests.exceptions.ConnectionError as e:
                logger.debug(f"LCU {method} {endpoint}: Connection error, retrying...")
                last_error = e
            except Exception as e:
                logger.debug(f"LCU request error: {e}")
                last_error = e

            # Wait before retry (except on last attempt)
            if attempt < retries - 1:
                time.sleep(self._retry_delay * (attempt + 1))

        logger.warning(f"LCU {method} {endpoint}: All {retries} attempts failed")
        return None

    def set_retry_params(self, count: int, delay: float) -> None:
        """Configure retry behavior.

        Args:
            count: Number of retry attempts
            delay: Delay between retries in seconds
        """
        self._retry_count = max(1, count)
        self._retry_delay = max(0.1, delay)

    # === Public API Methods ===

    def get_current_gameflow(self) -> Optional[Dict]:
        """Get current gameflow phase.

        Returns:
            Dict with gameFlowPhase: Lobby|ChampSelect|GameStart|InProgress|TerminatedInGame
            Note: API returns the phase string directly, wrapped in dict for consistency.
        """
        result = self.request("GET", "/lol-gameflow/v1/gameflow-phase")
        # API returns string directly, wrap in dict
        if isinstance(result, str):
            return {'gameFlowPhase': result}
        return result

    def get_champ_select_session(self) -> Optional[Dict]:
        """Get current champ select session (TFT shop).

        Returns:
            Dict with isActive, myTeam (champion slots)
        """
        return self.request("GET", "/lol-champ-select/v1/session")

    def get_tft_stats(self) -> Optional[Dict]:
        """Get TFT game stats (gold, HP, level).

        Returns:
            Dict with gold, health, level or None if not available.
            Note: This endpoint may not work - LCU doesn't always expose TFT stats.
        """
        result = self.request("GET", "/tft/v1/game")
        if result:
            self.tft_stats = result
        return result

    def get_tft_shop_data(self) -> Optional[Dict]:
        """Get TFT shop champions from champ select session.

        Returns:
            Dict with shop champions and costs, or None if not in champ select.
        """
        session = self.get_champ_select_session()
        if not session or not session.get('isActive'):
            return None

        # Extract shop info from champ select session
        # Note: TFT shop data structure differs from LoL champ select
        return {
            'active': True,
            'session': session,
            'myTeam': session.get('myTeam', []),
        }

    def get_summoner(self) -> Optional[Dict]:
        """Get current summoner info."""
        return self.summoner

    def in_game(self) -> bool:
        """Check if player is currently in a game (LCU disconnected).

        Returns:
            True if in game (LCU data stale), False if in lobby.
        """
        if not self.connected:
            return True

        # Check if LCU data is stale (no update for > 10 seconds)
        # LCU disconnects when game really starts
        if time.time() - self._last_data_time > 10:
            return True

        # Check gameflow phase
        gameflow = self.get_current_gameflow()
        if gameflow:
            phase = gameflow.get('gameFlowPhase', '')
            if phase in ['InProgress', 'GameStart']:
                return True

        return False

    # === WebSocket Event Subscription ===

    def subscribe_websocket(self, uri: str, callback: Callable) -> bool:
        """Subscribe to LCU WebSocket events."""
        if not HAS_WEBSOCKET:
            return False

        if not self.connected:
            return False

        def ws_thread():
            ws_uri = f"wss://127.0.0.1:{self.creds['port']}"

            def on_message(ws, message):
                try:
                    data = json.loads(message)
                    callback(data)
                except Exception as e:
                    print(f"WebSocket callback error: {e}")

            def on_error(ws, error):
                print(f"WebSocket error: {error}")

            def on_close(ws, close_status_code, close_msg):
                print(f"WebSocket closed: {close_status_code}")
                self.connected = False

            def on_open(ws):
                print(f"WebSocket connected")
                # Subscribe to events
                ws.send(json.dumps({
                    "type": "subscribe",
                    "uri": uri
                }))

            auth_header = base64.b64encode(f"riot:{self.creds['token']}".encode("utf-8")).decode("ascii")
            self.ws = websocket.WebSocketApp(
                ws_uri,
                header=[f"Authorization: Basic {auth_header}"],
                on_message=on_message,
                on_error=on_error,
                on_close=on_close,
                on_open=on_open
            )

            self.ws.run_forever(sslopt={"cert_reqs": False})

        thread = threading.Thread(target=ws_thread, daemon=True)
        thread.start()
        return True

    def subscribe_gameflow(self, callback: Callable) -> bool:
        """Subscribe to gameflow phase changes."""
        self.on_gameflow_change = callback
        return self.subscribe_websocket("/lol-gameflow/v1/gameflow-phase", callback)

    def subscribe_champ_select(self, callback: Callable) -> bool:
        """Subscribe to champ select updates."""
        self.on_champ_select_update = callback
        return self.subscribe_websocket("/lol-champ-select/v1/session", callback)


# === Demo Usage ===

def demo():
    """Demo LCU connector - test connection and endpoints."""
    print("=" * 60)
    print("LCU API Connector Demo")
    print("=" * 60)
    print()

    connector = LCUConnector.get_instance()

    if not connector.connect():
        print("\nCould not connect to LCU API")
        print("Make sure League of Legends client is running!")
        return

    print("\n--- Testing LCU Endpoints ---\n")

    # Test gameflow
    gameflow = connector.get_current_gameflow()
    if gameflow:
        print(f"Gameflow Phase: {gameflow.get('gameFlowPhase', 'Unknown')}")

    # Test champ select
    champ_select = connector.get_champ_select_session()
    if champ_select:
        print(f"Champ Select Active: {champ_select.get('isActive', False)}")

    # Test TFT stats
    tft_stats = connector.get_tft_stats()
    if tft_stats:
        print(f"TFT Stats: {json.dumps(tft_stats, indent=2)}")

    # Test in_game check
    print(f"\nIn Game: {connector.in_game()}")

    print("\n--- WebSocket Subscription (optional) ---\n")

    if HAS_WEBSOCKET and connector.connected:
        def on_gameflow_event(data):
            print(f"\nGameflow Event: {data.get('eventType')}")
            print(f"  Data: {data.get('data')}")

        connector.subscribe_gameflow(on_gameflow_event)
        print("Subscribed to gameflow events. Press Ctrl+C to exit...")

        try:
            while True:
                time.sleep(1)
        except KeyboardInterrupt:
            pass
    else:
        print("WebSocket not available (install with: pip install websocket-client)")


if __name__ == "__main__":
    demo()


# Module public API
__all__ = [
    "LCUConnector",
    "demo",
]
