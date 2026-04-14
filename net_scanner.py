"""
net_scanner.py — LAN host discovery, port scanning, mDNS/service discovery
"""

import ipaddress
import logging
import socket
import struct
import subprocess
from dataclasses import dataclass, asdict
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class NetworkHost:
    ip: str
    hostname: Optional[str]
    mac: Optional[str]
    vendor: Optional[str]
    open_ports: List[int]
    services: List[str]
    os_guess: Optional[str]
    ping_ms: Optional[float]


@dataclass
class MDNSService:
    name: str
    service_type: str
    address: Optional[str]
    port: Optional[int]
    properties: dict


COMMON_PORTS = [21, 22, 23, 25, 53, 80, 110, 143, 443, 445, 3306, 3389, 5900, 8080, 8443]

PORT_SERVICES = {
    21: "FTP", 22: "SSH", 23: "Telnet", 25: "SMTP", 53: "DNS",
    80: "HTTP", 110: "POP3", 143: "IMAP", 443: "HTTPS", 445: "SMB",
    3306: "MySQL", 3389: "RDP", 5900: "VNC", 8080: "HTTP-alt", 8443: "HTTPS-alt"
}


def get_local_subnet() -> str:
    """Detect local subnet (e.g. 192.168.1.0/24)."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("8.8.8.8", 80))
        local_ip = s.getsockname()[0]
        s.close()
        return f"{'.'.join(local_ip.split('.')[:3])}.0/24"
    except Exception:
        return "192.168.1.0/24"


def ping_host(ip: str, timeout: float = 0.5) -> Optional[float]:
    """Returns ping RTT in ms or None if unreachable."""
    try:
        import time
        result = subprocess.run(
            ["ping", "-c", "1", "-W", "1", ip],
            capture_output=True, timeout=2
        )
        if result.returncode == 0:
            output = result.stdout.decode()
            for part in output.split():
                if "time=" in part:
                    return float(part.replace("time=", ""))
            return 0.0
    except Exception:
        pass
    return None


def get_hostname(ip: str) -> Optional[str]:
    try:
        return socket.gethostbyaddr(ip)[0]
    except Exception:
        return None


def scan_ports(ip: str, ports: List[int], timeout: float = 0.3) -> List[int]:
    open_ports = []
    for port in ports:
        try:
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.settimeout(timeout)
            if s.connect_ex((ip, port)) == 0:
                open_ports.append(port)
            s.close()
        except Exception:
            pass
    return open_ports


def get_arp_mac(ip: str) -> Optional[str]:
    """Look up MAC from ARP cache."""
    try:
        result = subprocess.run(["arp", "-n", ip], capture_output=True, timeout=2)
        output = result.stdout.decode()
        for line in output.splitlines():
            parts = line.split()
            if len(parts) >= 3 and parts[0] == ip:
                mac = parts[2]
                if ":" in mac or "-" in mac:
                    return mac.upper()
    except Exception:
        pass
    return None


def scan_network(
    subnet: Optional[str] = None,
    ports: Optional[List[int]] = None,
    timeout: float = 0.5,
    max_hosts: int = 254
) -> List[dict]:
    """
    Scan a subnet for live hosts. Returns list of NetworkHost dicts.
    subnet: CIDR string e.g. '192.168.1.0/24' (auto-detected if None)
    ports: list of ports to check (defaults to COMMON_PORTS)
    """
    if subnet is None:
        subnet = get_local_subnet()
    if ports is None:
        ports = COMMON_PORTS

    network = ipaddress.ip_network(subnet, strict=False)
    hosts = []

    logger.info(f"Scanning {subnet} ...")

    from concurrent.futures import ThreadPoolExecutor, as_completed

    def probe_host(ip_str):
        ping = ping_host(ip_str, timeout)
        if ping is None:
            return None
        hostname = get_hostname(ip_str)
        mac = get_arp_mac(ip_str)
        open_ports = scan_ports(ip_str, ports, timeout)
        services = [PORT_SERVICES[p] for p in open_ports if p in PORT_SERVICES]
        return asdict(NetworkHost(
            ip=ip_str,
            hostname=hostname,
            mac=mac,
            vendor=None,
            open_ports=open_ports,
            services=services,
            os_guess=None,
            ping_ms=ping,
        ))

    ip_list = [str(ip) for ip in list(network.hosts())[:max_hosts]]

    with ThreadPoolExecutor(max_workers=64) as executor:
        futures = {executor.submit(probe_host, ip): ip for ip in ip_list}
        for future in as_completed(futures):
            result = future.result()
            if result:
                hosts.append(result)

    hosts.sort(key=lambda h: [int(x) for x in h["ip"].split(".")])
    return hosts


def scan_mdns(timeout: float = 3.0) -> List[dict]:
    """Discover mDNS/Bonjour services on local network."""
    try:
        from zeroconf import ServiceBrowser, Zeroconf
        import time
    except ImportError:
        logger.warning("zeroconf not installed — run: pip install zeroconf")
        return []

    found = []

    SERVICE_TYPES = [
        "_http._tcp.local.",
        "_https._tcp.local.",
        "_ssh._tcp.local.",
        "_ftp._tcp.local.",
        "_smb._tcp.local.",
        "_printer._tcp.local.",
        "_ipp._tcp.local.",
        "_airplay._tcp.local.",
        "_googlecast._tcp.local.",
        "_homekit._tcp.local.",
    ]

    class Listener:
        def add_service(self, zc, type_, name):
            info = zc.get_service_info(type_, name)
            if info:
                addr = None
                if info.addresses:
                    addr = socket.inet_ntoa(info.addresses[0])
                props = {}
                if info.properties:
                    for k, v in info.properties.items():
                        try:
                            props[k.decode()] = v.decode() if v else ""
                        except Exception:
                            pass
                found.append(asdict(MDNSService(
                    name=name,
                    service_type=type_,
                    address=addr,
                    port=info.port,
                    properties=props,
                )))

        def remove_service(self, *_): pass
        def update_service(self, *_): pass

    zc = Zeroconf()
    listener = Listener()
    browsers = [ServiceBrowser(zc, t, listener) for t in SERVICE_TYPES]
    import time
    time.sleep(timeout)
    zc.close()
    return found
