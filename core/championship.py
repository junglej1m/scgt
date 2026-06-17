import json
import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional

from core.base_engine import RaceResult
from core import save_manager, roster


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
    car_class: str = ""
    points: int = 0
    wins: int = 0
    podiums: int = 0
    races: int = 0


@dataclass
class RoundRecord:
    round_index: int
    track_id: str
    player_position: int      # the player's position *within their class*
    player_points: int
    winner_name: str          # winner of the player's class
    player_class: str = ""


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
                    "player_class": r.player_class,
                }
                for r in self.completed_rounds
            ],
            "standings": [
                {
                    "driver_name": s.driver_name,
                    "car_model": s.car_model,
                    "team": s.team,
                    "car_class": s.car_class,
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

    def default_season_year(self, cid: str) -> int:
        cdef = self._defs.get(cid)
        if cdef and cdef.get("seasons"):
            return cdef["seasons"][0].get("year", 1997)
        return 1997

    def start_new(self, championship_id: str, player_car_id: str,
                  player_name: str, season_year: Optional[int] = None,
                  slot: int = 0) -> None:
        if season_year is None:
            season_year = self.default_season_year(championship_id)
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

    def _points_table(self) -> List[int]:
        if self._state:
            cdef = self._defs.get(self._state.championship_id)
            if cdef and cdef.get("points_table"):
                return cdef["points_table"]
        return self.POINTS_TABLE

    def rounds(self) -> List[dict]:
        if not self._state:
            return []
        cdef = self._defs.get(self._state.championship_id)
        if not cdef:
            return []
        return cdef["seasons"][0]["rounds"]

    def current_round_def(self) -> Optional[dict]:
        rounds = self.rounds()
        if not self._state:
            return None
        idx = self._state.current_round
        if idx >= len(rounds):
            return None
        return rounds[idx]

    def total_rounds(self) -> int:
        return len(self.rounds())

    def standings_by_class(self) -> Dict[str, List[DriverStanding]]:
        """Standings grouped by class, each sorted by points descending."""
        out: Dict[str, List[DriverStanding]] = {}
        if not self._state:
            return out
        for s in self._state.standings:
            out.setdefault(s.car_class, []).append(s)
        for cls in out:
            out[cls].sort(key=lambda s: (-s.points, -s.wins))
        return out

    def player_class(self) -> str:
        if not self._state:
            return ""
        return roster.class_for_model(
            _ac_model_for_car_id(self._state.player_car_id))

    def record_result(self, result: RaceResult, slot: int = 0) -> None:
        if not self._state:
            return

        points_table = self._points_table()
        class_map = roster.class_by_ac_model()

        # Group finishers by class, preserving overall finishing order so each
        # car's index within its group is its class position.
        by_class: Dict[str, List] = {}
        for dr in result.results:
            cls = class_map.get(dr.car_model, "") or "?"
            by_class.setdefault(cls, []).append(dr)

        existing = {s.driver_name: s for s in self._state.standings}
        for cls, drs in by_class.items():
            for class_pos, dr in enumerate(drs, start=1):
                if dr.driver_name not in existing:
                    existing[dr.driver_name] = DriverStanding(
                        driver_name=dr.driver_name,
                        car_model=dr.car_model,
                        team=dr.team,
                        car_class=cls,
                    )
                standing = existing[dr.driver_name]
                if not standing.car_class:
                    standing.car_class = cls
                pts = points_table[class_pos - 1] if 0 < class_pos <= len(points_table) else 0
                standing.points += pts
                standing.races += 1
                if class_pos == 1:
                    standing.wins += 1
                if class_pos <= 3:
                    standing.podiums += 1

        # Player's result is recorded by class position (what matters in a
        # multi-class race), not overall position.
        player = result.player_result
        player_pos, player_pts, winner_name, player_cls = 0, 0, "", ""
        if player:
            player_cls = class_map.get(player.car_model, "") or "?"
            group = by_class.get(player_cls, [])
            for i, dr in enumerate(group):
                if dr.is_player or dr.driver_name == player.driver_name:
                    player_pos = i + 1
                    break
            player_pts = points_table[player_pos - 1] if 0 < player_pos <= len(points_table) else 0
            if group:
                winner_name = group[0].driver_name

        self._state.completed_rounds.append(RoundRecord(
            round_index=self._state.current_round,
            track_id=result.track_id,
            player_position=player_pos,
            player_points=player_pts,
            winner_name=winner_name,
            player_class=player_cls,
        ))

        # Flat standings stored sorted by class then points (UI regroups).
        self._state.standings = sorted(
            existing.values(), key=lambda s: (s.car_class, -s.points))

        self._state.current_round += 1
        if self._state.current_round >= self.total_rounds():
            self._state.finished = True

        self.save(slot)


def _ac_model_for_car_id(car_id: str) -> str:
    for c in roster.load_cars():
        if c["id"] == car_id:
            return c["ac_model"]
    return car_id
