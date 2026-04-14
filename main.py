#!/usr/bin/env python3
"""
main.py — CLI entry point for hardware-scanner

Usage:
  python main.py                          # run all scans
  python main.py --no-bt --no-network     # skip bluetooth + network
  python main.py --subnet 10.0.0.0/24    # custom subnet
  python main.py --output my_results.json
  python main.py --serve                  # launch web dashboard
"""

import argparse
import logging
import sys

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
    datefmt="%H:%M:%S",
)

def main():
    parser = argparse.ArgumentParser(
        description="hardware-scanner — USB / Bluetooth / Network / Hardware inventory tool"
    )
    parser.add_argument("--no-usb",      action="store_true", help="Skip USB scan")
    parser.add_argument("--no-bt",       action="store_true", help="Skip Bluetooth scan")
    parser.add_argument("--no-network",  action="store_true", help="Skip network scan")
    parser.add_argument("--no-mdns",     action="store_true", help="Skip mDNS scan")
    parser.add_argument("--no-hardware", action="store_true", help="Skip hardware scan")
    parser.add_argument("--subnet",      type=str, default=None, help="Network subnet CIDR (e.g. 192.168.1.0/24)")
    parser.add_argument("--bt-duration", type=float, default=5.0, help="Bluetooth scan duration in seconds")
    parser.add_argument("--output",      type=str, default="scan_results.json", help="Output JSON file path")
    parser.add_argument("--serve",       action="store_true", help="Launch web dashboard after scanning")
    parser.add_argument("--port",        type=int, default=5000, help="Web dashboard port (default 5000)")
    args = parser.parse_args()

    from scanner import Scanner

    def on_progress(msg, pct):
        bar = "█" * (pct // 5) + "░" * (20 - pct // 5)
        sys.stdout.write(f"\r[{bar}] {pct:3d}%  {msg:<50}")
        sys.stdout.flush()
        if pct == 100:
            print()

    s = Scanner(on_progress=on_progress)

    print("\n=== hardware-scanner ===\n")

    results = s.run_all(
        usb=not args.no_usb,
        bluetooth=not args.no_bt,
        network=not args.no_network,
        mdns=not args.no_mdns,
        hardware=not args.no_hardware,
        bt_duration=args.bt_duration,
        net_subnet=args.subnet,
    )

    path = s.export_json(args.output)
    print(f"\nResults saved → {path}")

    # Summary
    print("\n--- Summary ---")
    if "hardware" in results and "cpu" in results["hardware"]:
        cpu = results["hardware"]["cpu"]
        print(f"  CPU      : {cpu.get('model', 'N/A')}")
    if "usb" in results and isinstance(results["usb"], list):
        print(f"  USB      : {len(results['usb'])} devices")
    if "bluetooth" in results and isinstance(results["bluetooth"], list):
        print(f"  BT       : {len(results['bluetooth'])} devices")
    if "network_hosts" in results and isinstance(results["network_hosts"], list):
        print(f"  Net hosts: {len(results['network_hosts'])}")
    if "mdns_services" in results and isinstance(results["mdns_services"], list):
        print(f"  mDNS     : {len(results['mdns_services'])} services")
    print(f"  Time     : {results['meta'].get('elapsed_seconds', '?')}s\n")

    if args.serve:
        from interface.server import run_server
        run_server(results, port=args.port)


if __name__ == "__main__":
    main()
