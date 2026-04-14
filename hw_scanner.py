"""
hw_scanner.py — Local hardware enumeration via lshw / dmidecode / /sys
Supports Linux (full), macOS (partial), Windows (partial via wmic/powershell)
"""

import json
import logging
import platform
import re
import shutil
import subprocess
from typing import List, Optional, Dict

logger = logging.getLogger(__name__)
OS = platform.system()


def _run(cmd: list, timeout: int = 10) -> str:
    try:
        result = subprocess.run(cmd, capture_output=True, timeout=timeout)
        return result.stdout.decode(errors="replace")
    except Exception as e:
        logger.debug(f"Command {cmd} failed: {e}")
        return ""


def scan_hardware() -> dict:
    """Return full local hardware inventory as a dict."""
    return {
        "system": get_system_info(),
        "cpu": get_cpu_info(),
        "memory": get_memory_info(),
        "storage": get_storage_info(),
        "pci_devices": get_pci_devices(),
        "motherboard": get_motherboard_info(),
        "gpu": get_gpu_info(),
    }


def get_system_info() -> dict:
    import platform
    return {
        "os": platform.system(),
        "os_version": platform.version(),
        "hostname": platform.node(),
        "architecture": platform.machine(),
        "python": platform.python_version(),
    }


def get_cpu_info() -> dict:
    if OS == "Linux":
        raw = _run(["cat", "/proc/cpuinfo"])
        info = {}
        for line in raw.splitlines():
            if ":" in line:
                k, _, v = line.partition(":")
                k = k.strip()
                v = v.strip()
                if k == "model name" and "model" not in info:
                    info["model"] = v
                elif k == "cpu MHz" and "freq_mhz" not in info:
                    info["freq_mhz"] = v
                elif k == "cache size" and "cache" not in info:
                    info["cache"] = v
                elif k == "cpu cores" and "cores" not in info:
                    info["cores"] = v
                elif k == "siblings" and "threads" not in info:
                    info["threads"] = v
                elif k == "vendor_id" and "vendor" not in info:
                    info["vendor"] = v
        return info
    elif OS == "Darwin":
        return {
            "model": _run(["sysctl", "-n", "machdep.cpu.brand_string"]).strip(),
            "cores": _run(["sysctl", "-n", "hw.physicalcpu"]).strip(),
            "threads": _run(["sysctl", "-n", "hw.logicalcpu"]).strip(),
        }
    elif OS == "Windows":
        raw = _run(["wmic", "cpu", "get", "Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed", "/format:csv"])
        lines = [l for l in raw.splitlines() if l.strip() and "Node" not in l]
        if lines:
            parts = lines[0].split(",")
            return {"raw": lines[0]}
        return {}
    return {}


def get_memory_info() -> dict:
    if OS == "Linux":
        raw = _run(["cat", "/proc/meminfo"])
        info = {}
        for line in raw.splitlines():
            if "MemTotal" in line:
                kb = int(re.search(r"\d+", line).group())
                info["total_gb"] = round(kb / 1024 / 1024, 2)
            elif "MemAvailable" in line:
                kb = int(re.search(r"\d+", line).group())
                info["available_gb"] = round(kb / 1024 / 1024, 2)
        if shutil.which("dmidecode"):
            raw2 = _run(["sudo", "dmidecode", "-t", "memory"])
            slots = re.findall(r"Size:\s+(\d+ \w+)", raw2)
            info["dimm_slots"] = slots
        return info
    elif OS == "Darwin":
        total = _run(["sysctl", "-n", "hw.memsize"]).strip()
        return {"total_gb": round(int(total) / 1e9, 2) if total.isdigit() else "unknown"}
    return {}


def get_storage_info() -> List[dict]:
    if OS == "Linux":
        raw = _run(["lsblk", "-J", "-o", "NAME,SIZE,TYPE,MODEL,VENDOR,TRAN,MOUNTPOINT"])
        try:
            data = json.loads(raw)
            return data.get("blockdevices", [])
        except Exception:
            pass
    elif OS == "Darwin":
        raw = _run(["diskutil", "list"])
        return [{"raw": raw}]
    elif OS == "Windows":
        raw = _run(["wmic", "diskdrive", "get", "Model,Size,InterfaceType", "/format:csv"])
        return [{"raw": raw}]
    return []


def get_pci_devices() -> List[dict]:
    if not shutil.which("lspci"):
        return []
    raw = _run(["lspci", "-vmm"])
    devices = []
    current = {}
    for line in raw.splitlines():
        if line.strip() == "":
            if current:
                devices.append(current)
                current = {}
        elif ":" in line:
            k, _, v = line.partition(":")
            current[k.strip()] = v.strip()
    if current:
        devices.append(current)
    return devices


def get_motherboard_info() -> dict:
    if OS == "Linux" and shutil.which("dmidecode"):
        raw = _run(["sudo", "dmidecode", "-t", "baseboard"])
        info = {}
        for line in raw.splitlines():
            if "Manufacturer:" in line:
                info["manufacturer"] = line.split(":", 1)[1].strip()
            elif "Product Name:" in line:
                info["product"] = line.split(":", 1)[1].strip()
            elif "Version:" in line:
                info["version"] = line.split(":", 1)[1].strip()
            elif "Serial Number:" in line:
                info["serial"] = line.split(":", 1)[1].strip()
        bios = _run(["sudo", "dmidecode", "-t", "bios"])
        for line in bios.splitlines():
            if "Version:" in line:
                info["bios_version"] = line.split(":", 1)[1].strip()
                break
        return info
    elif OS == "Darwin":
        return {"model": _run(["system_profiler", "SPHardwareDataType"]).strip()[:200]}
    return {}


def get_gpu_info() -> List[dict]:
    gpus = []
    if OS == "Linux":
        raw = _run(["lspci", "-v"])
        in_gpu = False
        current = {}
        for line in raw.splitlines():
            if "VGA" in line or "3D controller" in line or "Display controller" in line:
                if current:
                    gpus.append(current)
                current = {"description": line.strip()}
                in_gpu = True
            elif in_gpu and line.startswith("\t"):
                if ":" in line:
                    k, _, v = line.strip().partition(":")
                    current[k.strip()] = v.strip()
            else:
                if in_gpu and not line.startswith("\t"):
                    in_gpu = False
        if current:
            gpus.append(current)
    elif OS == "Darwin":
        raw = _run(["system_profiler", "SPDisplaysDataType"])
        gpus = [{"raw": raw[:500]}]
    return gpus
