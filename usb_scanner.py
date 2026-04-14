"""
usb_scanner.py — USB device enumeration via pyusb / libusb
"""

import logging
from dataclasses import dataclass, asdict
from typing import List, Optional

logger = logging.getLogger(__name__)


@dataclass
class USBDevice:
    bus: int
    address: int
    vendor_id: str
    product_id: str
    vendor_name: Optional[str]
    product_name: Optional[str]
    serial: Optional[str]
    device_class: str
    speed: str
    manufacturer: Optional[str]


USB_CLASS_MAP = {
    0x00: "Device",
    0x01: "Audio",
    0x02: "CDC/Modem",
    0x03: "HID",
    0x05: "Physical",
    0x06: "Image",
    0x07: "Printer",
    0x08: "Mass Storage",
    0x09: "USB Hub",
    0x0A: "CDC-Data",
    0x0B: "Smart Card",
    0x0D: "Content Security",
    0x0E: "Video",
    0x0F: "Personal Healthcare",
    0xDC: "Diagnostic",
    0xE0: "Wireless / Bluetooth",
    0xEF: "Miscellaneous",
    0xFE: "Application Specific",
    0xFF: "Vendor Specific",
}

USB_SPEED_MAP = {
    0: "Unknown",
    1: "Low (1.5 Mbit/s)",
    2: "Full (12 Mbit/s)",
    3: "High (480 Mbit/s)",
    4: "Super (5 Gbit/s)",
    5: "Super+ (10 Gbit/s)",
}


def scan_usb() -> List[dict]:
    """Enumerate all connected USB devices. Returns list of dicts."""
    try:
        import usb.core
        import usb.util
    except ImportError:
        logger.warning("pyusb not installed — run: pip install pyusb")
        return []

    devices = []
    try:
        found = usb.core.find(find_all=True)
        for dev in found:
            try:
                vendor_name = None
                product_name = None
                serial = None
                manufacturer = None

                try:
                    if dev.manufacturer:
                        manufacturer = dev.manufacturer
                    if dev.product:
                        product_name = dev.product
                    if dev.serial_number:
                        serial = dev.serial_number
                except Exception:
                    pass

                device_class = USB_CLASS_MAP.get(dev.bDeviceClass, f"0x{dev.bDeviceClass:02X}")
                speed = USB_SPEED_MAP.get(dev.speed, "Unknown")

                d = USBDevice(
                    bus=dev.bus,
                    address=dev.address,
                    vendor_id=f"{dev.idVendor:04X}",
                    product_id=f"{dev.idProduct:04X}",
                    vendor_name=vendor_name,
                    product_name=product_name,
                    serial=serial,
                    device_class=device_class,
                    speed=speed,
                    manufacturer=manufacturer,
                )
                devices.append(asdict(d))
            except Exception as e:
                logger.debug(f"Skipping device: {e}")
    except Exception as e:
        logger.error(f"USB scan failed: {e}")

    return devices
