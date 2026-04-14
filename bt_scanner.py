"""
bt_scanner.py — Bluetooth LE + Classic device discovery via bleak
"""

import asyncio
import logging
from dataclasses import dataclass, asdict
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class BTDevice:
    address: str
    name: Optional[str]
    rssi: Optional[int]
    type: str
    uuids: List[str]
    manufacturer_data: dict
    connectable: bool


def scan_bluetooth(duration: float = 5.0) -> List[dict]:
    """
    Scan for nearby Bluetooth LE devices.
    duration: seconds to scan (default 5)
    """
    try:
        import bleak
    except ImportError:
        logger.warning("bleak not installed — run: pip install bleak")
        return []

    try:
        return asyncio.run(_async_scan(duration))
    except RuntimeError:
        # Already in event loop (e.g. Jupyter)
        loop = asyncio.get_event_loop()
        return loop.run_until_complete(_async_scan(duration))


async def _async_scan(duration: float) -> List[dict]:
    from bleak import BleakScanner

    devices = []
    try:
        discovered = await BleakScanner.discover(timeout=duration, return_adv=True)
        for addr, (device, adv_data) in discovered.items():
            uuids = [str(u) for u in (adv_data.service_uuids or [])]
            mfr = {}
            if adv_data.manufacturer_data:
                mfr = {str(k): list(v) for k, v in adv_data.manufacturer_data.items()}

            d = BTDevice(
                address=addr,
                name=device.name or adv_data.local_name or "Unknown",
                rssi=adv_data.rssi,
                type="BLE",
                uuids=uuids,
                manufacturer_data=mfr,
                connectable=adv_data.connectable,
            )
            devices.append(asdict(d))
    except Exception as e:
        logger.error(f"Bluetooth scan failed: {e}")

    return devices
