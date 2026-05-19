import pandas as pd
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SHORT_NAME_FILE = ROOT / "data" / "processed" / "analysis3" / "kairat_dynamic_metrics.csv"

_CACHE = None

# StatsBomb full name → display label when dynamic-metrics row uses a different key.
DISPLAY_ALIASES = {
    "Dan Leon Glazer": "Glazer",
    "Dan Glazer": "Glazer",
}

# kairat_dynamic_metrics.player → league_player_metrics.player
DYNAMIC_TO_LEAGUE = {
    "Dan Glazer": "Dan Leon Glazer",
    "Dastan Satpayev": "Dastan Satpaev",
    "Aleksandr Shirobokov": "Alexander Shirobokov",
}


def league_player_name(dynamic_player: str) -> str:
    return DYNAMIC_TO_LEAGUE.get(str(dynamic_player), str(dynamic_player))


def _load_cache():
    global _CACHE
    if _CACHE is not None:
        return _CACHE
    try:
        df = pd.read_csv(SHORT_NAME_FILE, usecols=["player", "short_name"])
        mapping: dict[str, str] = {}
        for dyn_name, short in zip(df["player"].astype(str), df["short_name"].astype(str)):
            mapping[dyn_name] = short
            league_name = DYNAMIC_TO_LEAGUE.get(dyn_name)
            if league_name:
                mapping[league_name] = short
        _CACHE = mapping
    except Exception:
        _CACHE = {}
    return _CACHE


def get_display_name(player_name: str) -> str:
    mapping = _load_cache()
    name = str(player_name)
    if name in DISPLAY_ALIASES:
        return DISPLAY_ALIASES[name]
    return mapping.get(name, name)
