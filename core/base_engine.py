from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import List, Optional, Tuple


@dataclass
class CarEntry:
    model: str
    skin: str = "default"
    driver_name: str = "Driver"
    ai_level: int = 95
    team: str = ""
    ballast: int = 0
    restrictor: int = 0
    is_player: bool = False
    car_id: str = ""        # SCGT car id (data/cars.json), for results/scoring
    car_class: str = ""     # P1/GT1/GT2/GTS/GTU, for multi-class scoring


@dataclass
class SessionDef:
    name: str
    session_type: int           # 1=Practice, 2=Qualify, 3=Race
    duration_minutes: Optional[int] = None
    laps: Optional[int] = None
    spawn_set: str = "PIT"


@dataclass
class RaceConfig:
    track_id: str
    track_ac_id: str
    track_ac_config: str
    player_car: CarEntry
    ai_cars: List[CarEntry]
    sessions: List[SessionDef]
    ai_level: int = 90
    weather: int = 0
    time_of_day: int = 13
    groove_laps: int = 0

    @property
    def all_cars(self) -> List[CarEntry]:
        return [self.player_car] + self.ai_cars

    @property
    def total_cars(self) -> int:
        return len(self.all_cars)


@dataclass
class LapResult:
    lap_number: int
    lap_time_ms: int
    sector_times_ms: List[int] = field(default_factory=list)
    cuts: int = 0


@dataclass
class DriverResult:
    position: int
    driver_name: str
    car_model: str
    team: str
    best_lap_ms: int
    total_time_ms: int
    laps_completed: int
    laps: List[LapResult] = field(default_factory=list)
    has_penalty: bool = False
    penalty_ms: int = 0
    disqualified: bool = False
    is_player: bool = False


@dataclass
class RaceResult:
    track_id: str
    session_type: str
    results: List[DriverResult] = field(default_factory=list)

    @property
    def player_result(self) -> Optional[DriverResult]:
        for r in self.results:
            if r.is_player:
                return r
        return self.results[0] if self.results else None

    @property
    def winner(self) -> Optional[DriverResult]:
        return self.results[0] if self.results else None


class MissingContentError(Exception):
    def __init__(self, missing_items: List[Tuple[str, str]]):
        self.missing_items = missing_items
        items_str = ", ".join("{} ({})".format(t, i) for t, i in missing_items)
        super().__init__("Missing AC content: {}".format(items_str))


class EngineNotFoundError(Exception):
    pass


class BaseEngine(ABC):

    @abstractmethod
    def detect(self) -> bool:
        """Return True if the engine is installed and launchable."""

    @abstractmethod
    def get_install_path(self) -> str:
        """Return the engine's root installation directory."""

    @abstractmethod
    def validate_content(self, config: RaceConfig) -> None:
        """Raise MissingContentError if required mod content is absent."""

    @abstractmethod
    def configure_race(self, config: RaceConfig) -> None:
        """Write all necessary configuration files for the race."""

    @abstractmethod
    def launch(self) -> int:
        """Start the engine process. Returns the process PID."""

    @abstractmethod
    def is_running(self, pid: int) -> bool:
        """Return True if the engine process with this PID is still running."""

    @abstractmethod
    def read_results(self) -> Optional[RaceResult]:
        """Parse and return results from the last completed race session."""

    @abstractmethod
    def install_plugin(self) -> None:
        """Install the SCGT bridge plugin into the engine's plugin directory."""
