"""
The PBAC engine — the single place where authorization decisions are made.

Usage from a service:

    authorize(user, "task:delete", task, db)   # raises PermissionDeniedError if not allowed
    can(user, "task:delete", task, db)         # returns True / False (used for UI hints)

How a decision is made:
  1. Look up the action in policies.yaml  -> get its rule tree
  2. Walk the tree: condition names call functions in conditions.py,
     all_of = AND, any_of = OR, not = NOT
  3. Any action not listed in the file is DENIED (deny by default).
"""
import logging
from pathlib import Path

import yaml
from sqlalchemy.orm import Session

from app.authorization.conditions import CONDITIONS, AuthContext
from app.core.config import settings
from app.core.exceptions import PermissionDeniedError
from app.models import User

logger = logging.getLogger("app.authz")


class PolicyConfigError(Exception):
    """Raised at startup when policies.yaml is invalid."""


class PolicyEngine:
    def __init__(self, policies: dict, policy_settings: dict | None = None):
        self.policies = policies
        self.settings = policy_settings or {}
        # Fail fast: a typo in the YAML should stop the app, not silently deny/allow
        for action, policy in policies.items():
            self._validate(policy.get("rule"), action)

    @classmethod
    def from_yaml(cls, path: str | Path) -> "PolicyEngine":
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f) or {}
        return cls(data.get("policies", {}), data.get("settings", {}))

    # ---- validation ---------------------------------------------------------

    def _validate(self, rule, action: str) -> None:
        if isinstance(rule, str):
            if rule not in CONDITIONS:
                raise PolicyConfigError(f"Policy '{action}' uses unknown condition '{rule}'")
        elif isinstance(rule, dict) and len(rule) == 1:
            (op, value), = rule.items()
            if op in ("all_of", "any_of") and isinstance(value, list) and value:
                for sub in value:
                    self._validate(sub, action)
            elif op == "not":
                self._validate(value, action)
            else:
                raise PolicyConfigError(f"Policy '{action}' has invalid operator '{op}'")
        else:
            raise PolicyConfigError(f"Policy '{action}' has an invalid rule: {rule!r}")

    # ---- evaluation ---------------------------------------------------------

    def _evaluate(self, rule, user: User, resource, ctx: AuthContext) -> bool:
        if isinstance(rule, str):
            return CONDITIONS[rule](user, resource, ctx)
        (op, value), = rule.items()
        if op == "all_of":
            return all(self._evaluate(r, user, resource, ctx) for r in value)  # stops at first False
        if op == "any_of":
            return any(self._evaluate(r, user, resource, ctx) for r in value)  # stops at first True
        if op == "not":
            return not self._evaluate(value, user, resource, ctx)
        return False

    def is_allowed(self, user: User, action: str, resource, db: Session) -> bool:
        policy = self.policies.get(action)
        if policy is None:
            logger.warning("No policy defined for action '%s' — denying", action)
            return False
        ctx = AuthContext(db=db, settings=self.settings)
        return self._evaluate(policy["rule"], user, resource, ctx)

    def describe(self, action: str) -> str:
        return self.policies.get(action, {}).get("description", "Action not permitted")


# One engine for the whole app, loaded once at import time
_backend_root = Path(__file__).resolve().parents[2]
policy_engine = PolicyEngine.from_yaml(_backend_root / settings.POLICY_FILE)


def can(user: User, action: str, resource, db: Session) -> bool:
    return policy_engine.is_allowed(user, action, resource, db)


def authorize(user: User, action: str, resource, db: Session) -> None:
    """The central authorization check. Raises 403 if the policy denies the action."""
    if not policy_engine.is_allowed(user, action, resource, db):
        logger.info("DENY user=%s action=%s resource=%s#%s",
                    user.id, action, type(resource).__name__, getattr(resource, "id", None))
        raise PermissionDeniedError(policy_engine.describe(action), details={"action": action})
