from __future__ import annotations

from dataclasses import dataclass
from enum import Enum

from cybersentinel.core.logger import get_logger

logger = get_logger(__name__)


class Role(str, Enum):
    ADMIN = "admin"
    DATA_ENGINEER = "data_engineer"
    ML_ENGINEER = "ml_engineer"
    ANALYST = "analyst"
    READONLY = "readonly"


class Layer(str, Enum):
    RAW = "raw"
    PROCESSED = "processed"
    GOLD = "gold"
    QUARANTINE = "quarantine"
    MODELS = "models"


@dataclass
class AccessRule:
    role: Role
    layer: Layer
    can_read: bool = True
    can_write: bool = False
    can_delete: bool = False


# Matrice d'accès par défaut
_DEFAULT_POLICIES: list[AccessRule] = [
    AccessRule(Role.ADMIN, Layer.RAW, can_write=True, can_delete=True),
    AccessRule(Role.ADMIN, Layer.PROCESSED, can_write=True, can_delete=True),
    AccessRule(Role.ADMIN, Layer.GOLD, can_write=True, can_delete=True),
    AccessRule(Role.ADMIN, Layer.QUARANTINE, can_write=True, can_delete=True),
    AccessRule(Role.ADMIN, Layer.MODELS, can_write=True, can_delete=True),

    AccessRule(Role.DATA_ENGINEER, Layer.RAW, can_write=True),
    AccessRule(Role.DATA_ENGINEER, Layer.PROCESSED, can_write=True),
    AccessRule(Role.DATA_ENGINEER, Layer.GOLD, can_write=True),
    AccessRule(Role.DATA_ENGINEER, Layer.QUARANTINE, can_read=True),

    AccessRule(Role.ML_ENGINEER, Layer.GOLD, can_read=True),
    AccessRule(Role.ML_ENGINEER, Layer.MODELS, can_write=True),

    AccessRule(Role.ANALYST, Layer.GOLD, can_read=True),

    AccessRule(Role.READONLY, Layer.GOLD, can_read=True),
]


class AccessPolicy:
    """Simule une politique d'accès RBAC sur les couches de données."""

    def __init__(self, policies: list[AccessRule] | None = None) -> None:
        self._policies = policies or _DEFAULT_POLICIES

    def _get_rule(self, role: Role, layer: Layer) -> AccessRule | None:
        for rule in self._policies:
            if rule.role == role and rule.layer == layer:
                return rule
        return None

    def can_read(self, role: Role, layer: Layer) -> bool:
        rule = self._get_rule(role, layer)
        return rule.can_read if rule else False

    def can_write(self, role: Role, layer: Layer) -> bool:
        rule = self._get_rule(role, layer)
        return rule.can_write if rule else False

    def can_delete(self, role: Role, layer: Layer) -> bool:
        rule = self._get_rule(role, layer)
        return rule.can_delete if rule else False

    def check_access(self, role: Role, layer: Layer, action: str) -> bool:
        allowed = getattr(self, f"can_{action}")(role, layer)
        status = "AUTORISÉ" if allowed else "REFUSÉ"
        logger.info("Accès %s — %s → %s:%s", status, role.value, layer.value, action)
        return allowed

    def policy_matrix(self) -> list[dict]:
        return [
            {
                "role": r.role.value, "layer": r.layer.value,
                "read": r.can_read, "write": r.can_write, "delete": r.can_delete,
            }
            for r in self._policies
        ]
