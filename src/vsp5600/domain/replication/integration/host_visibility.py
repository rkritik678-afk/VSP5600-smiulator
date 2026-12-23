"""Replication integration with host I/O accessibility and visibility.

Authoritative source: Provisioning Guide (MK-98RD9015-13) & User Guides for SI/TI/TC/UR/GAD.
"""

from typing import Any, Dict
from vsp5600.domain.replication.gad.models import GadIoMode, GadPair, GadPairStatus
from vsp5600.domain.replication.shadowimage import ShadowImagePair, SiHostAccess, SiPairStatus
from vsp5600.domain.replication.thinimage.models import ThinImagePair, TiPairStatus
from vsp5600.domain.replication.truecopy.models import TcPairStatus, TrueCopyPair
from vsp5600.domain.replication.universal_replicator.models import UniversalReplicatorPair, UrPairStatus


def evaluate_ldev_host_access(
    ldev_id: int,
    replication_store: Any
) -> str:
    """Evaluates whether an LDEV is currently Read/Write, Read-Only, or Blocked based on replication state.
    
    Returns:
        "READ_WRITE", "READ_ONLY", or "BLOCKED"
    """
    # 1. Check GAD pairs
    for pair in replication_store.gad_pairs.values():
        if pair.local_ldev_id == ldev_id:
            if pair.io_mode == GadIoMode.MIRROR or pair.io_mode == GadIoMode.LOCAL:
                return "READ_WRITE"
            elif pair.io_mode == GadIoMode.BLOCK:
                return "BLOCKED"

    # 2. Check ShadowImage pairs
    for pair in replication_store.shadowimage_pairs.values():
        if pair.pvol_ldev_id == ldev_id:
            if pair.pair_status == SiPairStatus.COPY_RS_R:
                return "BLOCKED"
            return "READ_WRITE"
        elif pair.svol_ldev_id == ldev_id:
            if pair.pair_status in (SiPairStatus.PSUS, SiPairStatus.PSUE):
                return "READ_WRITE"
            return "BLOCKED"

    # 3. Check Thin Image pairs
    for pair in replication_store.thinimage_pairs.values():
        if pair.pvol_ldev_id == ldev_id:
            return "READ_WRITE"
        elif pair.svol_ldev_id == ldev_id:
            if pair.pair_status in (TiPairStatus.PSUS, TiPairStatus.PSUE):
                return "READ_WRITE"
            return "READ_ONLY"

    # 4. Check TrueCopy pairs
    for pair in replication_store.truecopy_pairs.values():
        if pair.local_ldev_id == ldev_id:
            if pair.is_primary:
                return "READ_WRITE"
            else:
                if pair.pair_status == TcPairStatus.SSUS:
                    return "READ_WRITE"
                return "READ_ONLY"

    # 5. Check Universal Replicator pairs
    for pair in replication_store.ur_pairs.values():
        if pair.local_ldev_id == ldev_id:
            if pair.is_primary:
                return "READ_WRITE"
            else:
                if pair.pair_status == UrPairStatus.SSWS:
                    return "READ_WRITE"
                return "READ_ONLY"

    return "READ_WRITE"
