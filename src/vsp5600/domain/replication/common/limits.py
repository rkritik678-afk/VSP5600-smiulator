"""Replication limits and CTG namespace validations.

Authoritative source:
- ShadowImage User Guide (MK-98RD9021-16 p. 30-45)
- Thin Image User Guide (MK-98RD9020-16 p. 28-36)
- TrueCopy User Guide (MK-98RD9022-08 p. 22-29)
- Universal Replicator User Guide (MK-98RD9023-17 p. 24-35)
- Global-Active Device User Guide (MK-98RD9024-19 p. 30-48)
"""

from typing import Optional
from vsp5600.core.errors import PreconditionError
from vsp5600.domain.replication.common.models import ReplicationType


def validate_ctg_id(ctg_id: Optional[int], rep_type: ReplicationType) -> None:
    """Validates CTG ID according to product-specific namespace boundaries."""
    if ctg_id is None:
        return

    if rep_type == ReplicationType.SHADOWIMAGE:
        if not (0 <= ctg_id <= 127):
            raise PreconditionError(
                f"ShadowImage CTG ID {ctg_id} out of bounds (allowed: 0..127)"
            )
    elif rep_type == ReplicationType.THIN_IMAGE:
        if not (0 <= ctg_id <= 2047):
            raise PreconditionError(
                f"Thin Image CTG ID {ctg_id} out of bounds (allowed: 0..2047)"
            )
    elif rep_type in (ReplicationType.TRUECOPY, ReplicationType.UNIVERSAL_REPLICATOR):
        if not (0 <= ctg_id <= 255):
            raise PreconditionError(
                f"{rep_type.value} CTG ID {ctg_id} out of bounds (allowed: 0..255)"
            )
    elif rep_type == ReplicationType.GLOBAL_ACTIVE_DEVICE:
        if not (0 <= ctg_id <= 1023):
            raise PreconditionError(
                f"GAD CTG ID {ctg_id} out of bounds (allowed: 0..1023)"
            )


def validate_remote_path_group_limits(path_group_id: int, rep_type: ReplicationType) -> None:
    """Validates remote path group ID according to product type."""
    if rep_type in (ReplicationType.TRUECOPY, ReplicationType.UNIVERSAL_REPLICATOR):
        if not (0 <= path_group_id <= 63):
            raise PreconditionError(
                f"{rep_type.value} Path Group ID {path_group_id} out of bounds (allowed: 0..63)"
            )
    elif rep_type == ReplicationType.GLOBAL_ACTIVE_DEVICE:
        if not (0 <= path_group_id <= 255):
            raise PreconditionError(
                f"GAD Path Group ID {path_group_id} out of bounds (allowed: 0..255)"
            )
