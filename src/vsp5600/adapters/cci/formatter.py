"""CCI Command Output Formatter.

Generates byte-accurate columnar CLI outputs matching MK-90RD7009-76.
"""

from typing import List
from vsp5600.domain.replication.shadowimage import ShadowImagePair


class CciOutputFormatter:
    """Standardized HORCM / raidcom output generator."""

    @staticmethod
    def format_pairdisplay(pairs: List[ShadowImagePair]) -> str:
        """Formats pairdisplay output for ShadowImage pairs (MK-90RD7009-76 p. 176)."""
        lines = [
            "Group       PairVol(L/R) (Port#,TID, LU),Seq#,LDEV#.J/M.P/S,Status,Fence, %,Q-Marker",
        ]
        for p in pairs:
            grp = p.group_name or "SI_GRP"
            dev = p.device_name or f"dev_{p.pvol_ldev_id:04X}"
            pvol_hex = f"{p.pvol_ldev_id:X}"
            svol_hex = f"{p.svol_ldev_id:X}"
            mu = p.mu_number
            status = p.pair_status.value
            pct = p.sync_percentage

            line = f"{grp:<11} {dev:<12}(L) (CL1-A , 0,  0) 900001 {pvol_hex:>4}.{mu}.P-VOL {status:<6} NEVER {pct:>3} -"
            lines.append(line)
        return "\n".join(lines) + "\n"
