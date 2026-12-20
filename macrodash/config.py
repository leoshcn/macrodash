"""Load and validate config.yaml."""
from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml

STATES = ("green", "yellow", "red")


class ConfigError(ValueError):
    pass


def load_config(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    validate(cfg)
    return cfg


def validate(cfg: dict[str, Any]) -> None:
    for key in ("fred", "allocation", "composite", "dimensions", "indicators", "actions"):
        if key not in cfg:
            raise ConfigError(f"missing top-level key: {key}")
    dim_ids = {d["id"] for d in cfg["dimensions"]}
    for ind_id, ind in cfg["indicators"].items():
        for key in ("name", "series", "dimension", "stale_days"):
            if key not in ind:
                raise ConfigError(f"indicator {ind_id}: missing {key}")
        if ind["dimension"] not in dim_ids:
            raise ConfigError(f"indicator {ind_id}: unknown dimension {ind['dimension']}")
        if ind.get("kind") == "curve":
            for key in ("inversion_lookback_months", "steepen_window_months", "steepen_red_bp"):
                if key not in ind.get("curve", {}):
                    raise ConfigError(f"indicator {ind_id}: curve.{key} missing")
        else:
            rules = ind.get("rules") or []
            if not rules:
                raise ConfigError(f"indicator {ind_id}: needs rules")
            for r in rules:
                if "metric" not in r or (r.get("yellow") is None and r.get("red") is None):
                    raise ConfigError(f"indicator {ind_id}: rule needs metric and yellow/red")
    for key in cfg["composite"].get("red_key_dims", []):
        if key not in dim_ids:
            raise ConfigError(f"composite.red_key_dims: unknown dimension {key}")
    for s in STATES:
        if s not in cfg["actions"]:
            raise ConfigError(f"actions.{s} missing")
