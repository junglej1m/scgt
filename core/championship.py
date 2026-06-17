import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from core.base_engine import RaceResult
from core import save_manager


def _data_path(filename: str) -> str:
    here = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(here, "data", filename)


def load_championship_defs() -> dict:
    with open(_data_path("championship.json"), "r", encoding="utf-8") as f:
        return json.load(f)


@dataclass
class DriverStanding:
    driver_name: str
    car_model: str
    team: str
    points: int = 0
    wins: int = 0
    podiums: int = 0
    races: int = 0


@dataclass
class RoundRecord:
    round_index: int
    track_id: str
    player_position: int
    player_points: int
    winner_name: str


@dataclass
class ChampionshipState:
    championship_id: str
    season_year: int
    player_car_id: str
    player_name: str
    current_round: int = 0
    completed_rounds: List[RoundRecord] = field(default_factory=list)
    standings: List[DriverStanding] = field(default_factory=list)
    finished: bool = False

    def to_dict(self) -> dict:
        return {
            "championship_id": self.championship_id,
            "season_year": self.season_year,
            "player_car_id": self.player_car_id,
            "player_name": self.player_name,
            "current_round": self.current_round,
            "completed_rounds": [
                {
                    "round_index": r.round_index,
                    "track_id": r.track_id,
                    "player_position": r.player_position,
                    "player_points": r.player_points,
                    "winner_name": r.winner_name,
                }
                for r in self.completed_rounds
            ],
            "standings": [
                {
                    "driver_name": s.driver_name,
                    "car_model": s.car_model,
                    "team": s.team,
                    "points": s.points,
                    "wins": s.wins,
                    "podiums": s.podiums,
                    "races": s.races,
                }
                for s in self.standings
            ],
            "finished": self.finished,
        }

    @classmethod
    def from_dict(cls, d: dict) -> "ChampionshipState":
        state = cls(
            championship_id=d["championship_id"],
            season_year=d["season_year"],
            player_car_id=d["player_car_id"],
            player_name=d["player_name"],
            current_round=d.get("current_round", 0),
            finished=d.get("finished", False),
        )
        state.completed_rounds = [
            RoundRecord(**r) for r in d.get("completed_rounds", [])
        ]
        state.standings = [
            DriverStanding(**s) for s in d.get("standings", [])
        ]
        return state


class ChampionshipManager:
    POINTS_TABLE = [25, 18, 15, 12, 10, 8, 6, 4, 2, 1]

    def __init__(self):
        defs = load_championship_defs()
        self._defs: Dict[str, dict] = {c["id"]: c for c in defs["championships"]}
        self._state: Optional[ChampionshipState] = None

    def available_championships(self) -> List[dict]:
        return list(self._defs.values())

    def championship_def(self, cid: str) -> Optional[dict]:
        return self._defs.get(cid)

    def start_new(self, championship_id: str, player_car_id: str,
                  player_name: str, season_year: int = 1997, slot: int = 0) -> None:
        self._state = ChampionshipState(
            championship_id=championship_id,
            season_year=season_year,
            player_car_id=player_car_id,
            player_name=player_name,
        )
        self.save(slot)

    def load(self, championship_id: str, slot: int = 0) -> bool:
        data = save_manager.read_save(championship_id, slot)
        if data is None:
            return False
        self._state = ChampionshipState.from_dict(data)
        return True

    def save(self, slot: int = 0) -> None:
        if self._state:
            save_manager.write_save(
                self._state.championship_id, slot, self._state.to_dict()
            )

    @property
    def state(self) -> Optional[ChampionshipState]:
        return self._state

    def current_round_def(self) -> Optional[dict]:
        if not self._state:
            return None
        cdef = self._defs.get(self._state.championship_id)
        if not cdef:
            return None
        rounds = cdef["seasons"][0]["rounds"]
        idx = self._state.current_round
        if idx >= len(rounds):
            return None
        return rounds[idx]

    def total_rounds(self) -> int:
        if not self._state:
            return 0
        cdef = self._defs.get(self._state.championship_id)
        if not cdef:
            return 0
        return len(cdef["seasons"][0]["rounds"])

    def record_result(self, result: RaceResult, slot: int = 0) -> None:
        if not self._state:
            return

        points_table = self.POINTS_TABLE
        player_pos = result.player_result.position if result.player_result else 0
        player_pts = points_table[player_pos - 1] if 0 < player_pos <= len(points_table) else 0
        winner_name = result.winner.driver_name if result.winner else ""

        self._state.completed_rounds.append(RoundRecord(
            round_index=self._state.current_round,
            track_id=result.track_id,
            player_position=player_pos,
            player_points=player_pts,
            winner_name=winner_name,
        ))

        existing = {s.driver_name: s for s in self._state.standings}
        for dr in result.results:
            if dr.driver_name not in existing:
                existing[dr.driver_name] = DriverStanding(
                    driver_name=dr.driver_name,
                    car_model=dr.car_model,
                    team="",
                )
            standing = existing[dr.driver_name]
            pos_pts = points_table[dr.position - 1] if 0 < dr.position <= len(points_table) else 0
            standing.points += pos_pts
            standing.races += 1
            if dr.position == 1:
                standing.wins += 1
            if dr.position <= 3:
                standing.podiums += 1

        self._state.standings = sorted(existing.values(), key=lambda s: -s.points)

        self._state.current_round += 1
        if self._state.current_round >= self.total_rounds():
            self._state.finished = True

        self.save(slot)
