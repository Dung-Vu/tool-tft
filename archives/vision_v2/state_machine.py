"""
Game State Machine V2

Explicit state machine cho TFT game flow.
Handles phase transitions, reconnect, leaver detection.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum, auto
from typing import Optional, Callable, TYPE_CHECKING

try:
    import structlog
    STRUCTLOG_AVAILABLE = True
    log = structlog.get_logger()
except ImportError:
    STRUCTLOG_AVAILABLE = False
    log = None  # type: ignore

if TYPE_CHECKING:
    from vision_v2.models import GameState, UISnapshot
else:
    try:
        from vision_v2.models import GameState, UISnapshot
    except ImportError:
        GameState = None  # type: ignore
        UISnapshot = None  # type: ignore


def _log_info(msg: str, **kwargs) -> None:
    """Log info if structlog available."""
    if log:
        log.info(msg, **kwargs)
    else:
        print(f"[INFO] {msg} {kwargs}")


def _log_warning(msg: str, **kwargs) -> None:
    """Log warning if structlog available."""
    if log:
        log.warning(msg, **kwargs)
    else:
        print(f"[WARNING] {msg} {kwargs}")


def _log_error(msg: str, **kwargs) -> None:
    """Log error if structlog available."""
    if log:
        log.error(msg, **kwargs)
    else:
        print(f"[ERROR] {msg} {kwargs}")


class GamePhase(Enum):
    """Game phase enum."""
    UNKNOWN = auto()
    PLANNING = auto()      # Can buy/position
    COMBAT = auto()        # Cannot interact
    CAROUSEL = auto()      # Carousel round
    END_GAME = auto()      # Victory/Defeat screen


@dataclass
class StateTransition:
    """State transition record."""
    from_state: GameState
    to_state: GameState
    timestamp: datetime = field(default_factory=datetime.now)
    trigger: str = ""


class StateMachine:
    """
    Game state machine với valid transitions.
    
    Usage:
        sm = StateMachine()
        if sm.transition(GameState.PLANNING):
            log.info("Transitioned to planning")
    """
    
    def __init__(self):
        """Initialize state machine."""
        # Valid state transitions (defined here to avoid import issues)
        if GameState:
            self.TRANSITIONS = {
                GameState.NONE: [GameState.QUEUE],
                GameState.QUEUE: [GameState.LOADING],
                GameState.LOADING: [GameState.PLANNING, GameState.CAROUSEL],
                GameState.PLANNING: [GameState.COMBAT, GameState.CAROUSEL, GameState.END_GAME],
                GameState.COMBAT: [GameState.PLANNING, GameState.CAROUSEL, GameState.END_GAME],
                GameState.CAROUSEL: [GameState.PLANNING, GameState.COMBAT],
                GameState.END_GAME: [GameState.QUEUE, GameState.NONE],
                GameState.RECONNECT: [GameState.PLANNING, GameState.COMBAT, GameState.END_GAME],
            }
        else:
            self.TRANSITIONS = {}
        
        self.state = GameState.NONE if GameState else None
        self.history: list[StateTransition] = []
        self._phase = GamePhase.UNKNOWN
        self._last_transition: Optional[datetime] = None
        
        _log_info("state_machine_initialized")
    
    def transition(self, new_state: GameState, trigger: str = "") -> bool:
        """
        Attempt to transition to new state.
        
        Args:
            new_state: Target state
            trigger: What triggered this transition
        
        Returns:
            True if transition was valid and executed
        """
        valid_transitions = self.TRANSITIONS.get(self.state, [])
        
        if new_state in valid_transitions:
            # Record transition
            transition = StateTransition(
                from_state=self.state,
                to_state=new_state,
                trigger=trigger,
            )
            self.history.append(transition)
            
            # Update state
            old_state = self.state
            self.state = new_state
            self._last_transition = datetime.now()
            
            _log_info(
                "state_transition",
                old_state=old_state.name,
                new_state=new_state.name,
                trigger=trigger,
            )
            
            return True
        
        _log_warning(
            "invalid_state_transition",
            from_state=self.state.name,
            to_state=new_state.name,
            trigger=trigger,
        )
        return False
    
    def force_transition(self, new_state: GameState, trigger: str = "") -> None:
        """
        Force transition (bypass validation).
        
        Use for recovery from invalid states.
        
        Args:
            new_state: Target state
            trigger: What triggered this transition
        """
        old_state = self.state
        self.state = new_state
        self._last_transition = datetime.now()
        
        _log_warning(
            "forced_state_transition",
            old_state=old_state.name,
            new_state=new_state.name,
            trigger=trigger,
        )
    
    @property
    def phase(self) -> GamePhase:
        """Get current game phase."""
        return self._phase
    
    @phase.setter
    def phase(self, value: GamePhase) -> None:
        """Set phase and update state accordingly."""
        self._phase = value
        
        # Map phase to state
        phase_to_state = {
            GamePhase.PLANNING: GameState.PLANNING,
            GamePhase.COMBAT: GameState.COMBAT,
            GamePhase.CAROUSEL: GameState.CAROUSEL,
            GamePhase.END_GAME: GameState.END_GAME,
        }
        
        if value in phase_to_state:
            self.transition(phase_to_state[value], trigger="phase_change")
    
    def is_in_state(self, *states: GameState) -> bool:
        """Check if current state is one of the given states."""
        return self.state in states
    
    def is_planning(self) -> bool:
        """Check if in planning phase."""
        return self.state == GameState.PLANNING
    
    def is_combat(self) -> bool:
        """Check if in combat phase."""
        return self.state == GameState.COMBAT
    
    def is_carousel(self) -> bool:
        """Check if in carousel phase."""
        return self.state == GameState.CAROUSEL
    
    def is_interactable(self) -> bool:
        """Check if game is in interactable state (can buy/position)."""
        return self.state in (GameState.PLANNING, GameState.CAROUSEL)
    
    def get_transition_count(self, state: GameState) -> int:
        """Get number of times we've transitioned to a state."""
        return sum(1 for t in self.history if t.to_state == state)
    
    def get_round_number(self) -> int:
        """
        Get current round number from state history.
        
        Returns:
            Round number (1-7 for PVE, 2-6 for PVP)
        """
        planning_count = self.get_transition_count(GameState.PLANNING)
        combat_count = self.get_transition_count(GameState.COMBAT)
        
        # Each round has 1 planning + 1 combat
        return (planning_count + combat_count) // 2 + 1
    
    def reset(self) -> None:
        """Reset state machine to initial state."""
        self.state = GameState.NONE if GameState else None
        self.history.clear()
        self._phase = GamePhase.UNKNOWN
        self._last_transition = None
        
        _log_info("state_machine_reset")


@dataclass
class PhaseDetectionResult:
    """Result of phase detection."""
    phase: GamePhase
    confidence: float
    snapshot: Optional[UISnapshot] = None
    details: dict = field(default_factory=dict)


class PhaseDetector:
    """
    Detect game phase from UI snapshot.
    
    Usage:
        detector = PhaseDetector()
        result = detector.detect(snapshot)
    """
    
    def __init__(self):
        """Initialize phase detector."""
        self.state_machine = StateMachine()
    
    def detect(self, snapshot: UISnapshot) -> PhaseDetectionResult:
        """
        Detect phase from snapshot.
        
        Args:
            snapshot: UI snapshot
        
        Returns:
            PhaseDetectionResult with detected phase
        """
        # Try multiple detection strategies
        
        # 1. Check timer visibility (planning vs combat)
        if snapshot.timer_visible:
            return PhaseDetectionResult(
                phase=GamePhase.PLANNING,
                confidence=0.9,
                snapshot=snapshot,
                details={"method": "timer_visible"},
            )
        
        # 2. Check shop visibility
        if snapshot.shop_visible:
            return PhaseDetectionResult(
                phase=GamePhase.PLANNING,
                confidence=0.85,
                snapshot=snapshot,
                details={"method": "shop_visible"},
            )
        
        # 3. Check for carousel
        if self._is_carousel(snapshot):
            return PhaseDetectionResult(
                phase=GamePhase.CAROUSEL,
                confidence=0.95,
                snapshot=snapshot,
                details={"method": "carousel_detection"},
            )
        
        # 4. Check for end game
        if self._is_end_game(snapshot):
            return PhaseDetectionResult(
                phase=GamePhase.END_GAME,
                confidence=0.95,
                snapshot=snapshot,
                details={"method": "end_game_detection"},
            )
        
        # 5. Default to combat if nothing else matches
        return PhaseDetectionResult(
            phase=GamePhase.COMBAT,
            confidence=0.7,
            snapshot=snapshot,
            details={"method": "default_combat"},
        )
    
    def _is_carousel(self, snapshot: UISnapshot) -> bool:
        """Check if in carousel phase."""
        # Carousel detection logic:
        # - No shop visible
        # - No timer visible
        # - Different background
        # - Circular movement (need motion detection)
        
        # Simple heuristic for now
        return snapshot.phase == "carousel"
    
    def _is_end_game(self, snapshot: UISnapshot) -> bool:
        """Check if in end game phase."""
        # End game detection:
        # - Victory/Defeat text visible
        # - Placement number visible
        
        return snapshot.phase == "end_game"
    
    def update_state(self, snapshot: UISnapshot) -> GameState:
        """
        Update state machine from snapshot.
        
        Args:
            snapshot: UI snapshot
        
        Returns:
            New game state
        """
        result = self.detect(snapshot)
        
        # Map phase to state
        phase_to_state = {
            GamePhase.PLANNING: GameState.PLANNING,
            GamePhase.COMBAT: GameState.COMBAT,
            GamePhase.CAROUSEL: GameState.CAROUSEL,
            GamePhase.END_GAME: GameState.END_GAME,
        }
        
        new_state = phase_to_state.get(result.phase, GameState.NONE)
        
        # Transition if valid
        if self.state_machine.transition(new_state, trigger="phase_detection"):
            return new_state
        
        # If transition failed, try force transition
        self.state_machine.force_transition(new_state, trigger="phase_detection_force")
        return new_state


# Edge Case Handlers

class EdgeCaseHandler:
    """
    Handle edge cases: reconnect, leaver, AFK warning.
    """
    
    def __init__(self, state_machine: StateMachine):
        """
        Initialize edge case handler.
        
        Args:
            state_machine: State machine to update
        """
        self.state_machine = state_machine
        self._reconnect_attempts = 0
        self._max_reconnect_attempts = 3
    
    def handle_reconnect(self) -> bool:
        """
        Handle reconnect prompt.
        
        Returns:
            True if handled successfully
        """
        if self._reconnect_attempts >= self._max_reconnect_attempts:
            _log_error("max_reconnect_attempts_reached")
            return False
        
        self._reconnect_attempts += 1
        
        # Transition to reconnect state
        self.state_machine.transition(GameState.RECONNECT, trigger="reconnect_detected")
        
        _log_info(
            "reconnect_handled",
            attempt=self._reconnect_attempts,
            max_attempts=self._max_reconnect_attempts,
        )
        
        return True
    
    def handle_leaver(self) -> None:
        """Handle leaver detection (player left game)."""
        _log_warning("leaver_detected")
        
        # Force transition to end game
        self.state_machine.force_transition(GameState.END_GAME, trigger="leaver_detected")
    
    def handle_afk_warning(self) -> None:
        """Handle AFK warning."""
        _log_warning("afk_warning_detected")
        
        # Stay in current state but log warning
        # Bot should take action to avoid being kicked
    
    def reset(self) -> None:
        """Reset handler for new game."""
        self._reconnect_attempts = 0


# Convenience functions

_default_state_machine: Optional[StateMachine] = None
_default_phase_detector: Optional[PhaseDetector] = None


def get_state_machine() -> StateMachine:
    """Get or create default StateMachine instance."""
    global _default_state_machine
    if _default_state_machine is None:
        _default_state_machine = StateMachine()
    return _default_state_machine


def get_phase_detector() -> PhaseDetector:
    """Get or create default PhaseDetector instance."""
    global _default_phase_detector
    if _default_phase_detector is None:
        _default_phase_detector = PhaseDetector()
    return _default_phase_detector


def detect_phase(snapshot: UISnapshot) -> GamePhase:
    """Detect phase from snapshot."""
    return get_phase_detector().detect(snapshot).phase


def update_game_state(snapshot: UISnapshot) -> GameState:
    """Update game state from snapshot."""
    detector = get_phase_detector()
    return detector.update_state(snapshot)


if __name__ == "__main__":
    # Test state machine
    print("State machine module loaded successfully!")
    print("For full test, import from package: from vision_v2 import StateMachine")
