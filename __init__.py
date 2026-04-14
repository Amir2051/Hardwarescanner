"""
scanner/__init__.py — Unified scanner orchestrator
"""

import json
import logging
import threading
import time
from typing import Callable, Optional

from .hw_scanner import scan_hardware
from .usb_scanner import scan_usb
from .bt_scanner import scan_bluetooth
from .net_scanner import scan_network, scan_mdns

logger = logging.getLogger(__name__)


class Scanner:
    """
    Unified hardware + network scanner.

    Usage:
        s = Scanner()
        results = s.run_all()
        s.export_json("results.json")
    """

    def __init__(self, on_progress: Optional[Callable[[str, int], None]] = None):
        self.on_progress = on_progress or (lambda msg, pct: None)
        self.results = {}

    def _progress(self, msg: str, pct: int):
        logger.info(f"[{pct:3d}%] {msg}")
        self.on_progress(msg, pct)

    def run_all(
        self,
        usb: bool = True,
        bluetooth: bool = True,
        network: bool = True,
        mdns: bool = True,
        hardware: bool = True,
        bt_duration: float = 5.0,
        net_subnet: Optional[str] = None,
    ) -> dict:
        """Run all enabled scans and return combined results dict."""
        start = time.time()
        self.results = {"meta": {"start_time": time.strftime("%Y-%m-%dT%H:%M:%S")}}

        if hardware:
            self._progress("Scanning local hardware (CPU/RAM/GPU/PCI)...", 5)
            try:
                self.results["hardware"] = scan_hardware()
                self._progress("Hardware scan complete.", 20)
            except Exception as e:
                logger.error(f"Hardware scan error: {e}")
                self.results["hardware"] = {"error": str(e)}

        if usb:
            self._progress("Enumerating USB devices...", 25)
            try:
                self.results["usb"] = scan_usb()
                self._progress(f"USB: found {len(self.results['usb'])} devices.", 40)
            except Exception as e:
                logger.error(f"USB scan error: {e}")
                self.results["usb"] = {"error": str(e)}

        if bluetooth:
            self._progress(f"Scanning Bluetooth LE ({bt_duration}s)...", 45)
            try:
                self.results["bluetooth"] = scan_bluetooth(duration=bt_duration)
                self._progress(f"BT: found {len(self.results['bluetooth'])} devices.", 60)
            except Exception as e:
                logger.error(f"BT scan error: {e}")
                self.results["bluetooth"] = {"error": str(e)}

        if network:
            self._progress("Scanning network (LAN hosts + ports)...", 65)
            try:
                self.results["network_hosts"] = scan_network(subnet=net_subnet)
                self._progress(f"Net: found {len(self.results['network_hosts'])} hosts.", 82)
            except Exception as e:
                logger.error(f"Network scan error: {e}")
                self.results["network_hosts"] = {"error": str(e)}

        if mdns:
            self._progress("Discovering mDNS/Bonjour services...", 85)
            try:
                self.results["mdns_services"] = scan_mdns()
                self._progress(f"mDNS: found {len(self.results['mdns_services'])} services.", 95)
            except Exception as e:
                logger.error(f"mDNS scan error: {e}")
                self.results["mdns_services"] = {"error": str(e)}

        elapsed = round(time.time() - start, 2)
        self.results["meta"]["elapsed_seconds"] = elapsed
        self.results["meta"]["end_time"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        self._progress(f"All scans complete in {elapsed}s.", 100)

        return self.results

    def export_json(self, path: str = "scan_results.json", indent: int = 2):
        with open(path, "w") as f:
            json.dump(self.results, f, indent=indent, default=str)
        logger.info(f"Results exported to {path}")
        return path
