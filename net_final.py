#!/usr/bin/env python3
import re
from tabulate import tabulate   # pip install tabulate

SEP_RE = re.compile(r'^\s*=+\s*$')


def is_sep(line: str) -> bool:
    return bool(SEP_RE.match(line))


def parse_sections(filename: str):
    with open(filename, 'r', encoding='utf-8', errors='ignore') as f:
        lines = f.readlines()

    sections = []
    n = len(lines)
    i = 0
    while i < n:
        if is_sep(lines[i]):
            j = i + 1
            while j < n and lines[j].strip() == '':
                j += 1
            if j >= n:
                break
            title = lines[j].rstrip('\n')

            pos_after_title = j + 1
            while pos_after_title < n and lines[pos_after_title].strip() == '':
                pos_after_title += 1

            if pos_after_title < n and is_sep(lines[pos_after_title]):
                content_start = pos_after_title + 1
            else:
                content_start = j + 1

            k = content_start
            while k < n and not is_sep(lines[k]):
                k += 1
            content_end = k

            sections.append({
                'title': title.strip(),
                'content_start': content_start,
                'content_end': content_end,
            })
            i = k
        else:
            i += 1

    return lines, sections


def parse_show_interface(section_lines):
    mgmt_iface = None
    iface_details = []
    transceiver_details = []

    current_iface = None
    current_iface_data = {}
    current_transceiver = {}
    in_transceiver = False

    for line in section_lines:
        if not line.strip():
            continue

        if line.strip().startswith("Interface"):
            if current_iface:
                if current_iface == "mgmt":
                    mgmt_iface = current_iface_data
                else:
                    iface_details.append(current_iface_data)
                if current_transceiver:
                    transceiver_details.append(current_transceiver)

                current_iface_data = {}
                current_transceiver = {}

            parts = line.strip().split()
            current_iface = parts[1] if len(parts) > 1 else "Unknown"
            current_iface_data["interface"] = current_iface
            current_transceiver["interface"] = current_iface
            in_transceiver = False

        elif line.strip().startswith("Port Transceiver"):
            in_transceiver = True

        else:
            if in_transceiver:
                if "  " in line:
                    key, val = line.strip().split(None, 1)
                    k = key.lower()
                    if k.startswith("transmitter"):
                        current_transceiver["transmitter technology"] = val.strip()
                    elif k.startswith("connector"):
                        current_transceiver["connector type"] = val.strip()
                    elif k.startswith("laser"):
                        current_transceiver["laser wavelength"] = val.strip()
                    elif k.startswith("vendor"):
                        if "product" in key.lower():
                            current_transceiver["vendor product"] = val.strip()
                        else:
                            current_transceiver["vendor name"] = val.strip()
            else:
                if "  " in line:
                    key, val = line.strip().split(None, 1)
                    key_l = key.lower()
                    v = val.strip()
                    if key_l == "ip":
                        current_iface_data["ip address"] = v
                    elif key_l == "ipv6":
                        current_iface_data["ipv6 address"] = v
                    elif key_l == "mac":
                        current_iface_data["mac address"] = v
                    elif key_l == "admin":
                        current_iface_data["enabled"] = v
                    elif key_l == "link":
                        current_iface_data["link"] = v
                    elif key_l == "speed":
                        current_iface_data["speed"] = v
                    elif key_l == "duplex":
                        current_iface_data["duplex"] = v
                    elif key_l == "mtu":
                        current_iface_data["mtu"] = v
                    elif key_l == "auto":
                        current_iface_data["auto negotiate"] = v
                    elif key_l == "line":
                        current_iface_data["line type"] = v

    if current_iface:
        if current_iface == "mgmt":
            mgmt_iface = current_iface_data
        else:
            iface_details.append(current_iface_data)
        if current_transceiver:
            transceiver_details.append(current_transceiver)

    return mgmt_iface, iface_details, transceiver_details


def print_show_interface_tables(section_lines):
    mgmt_iface, iface_details, transceiver_details = parse_show_interface(section_lines)

    headers = ["interface", "ip address", "ipv6 address", "mac address",
               "enabled", "link", "speed", "duplex", "mtu", "auto negotiate", "line type"]

    if mgmt_iface:
        print("\nMgmt Interface Details:\n")
        for h in headers:
            if h in mgmt_iface:
                print(f"  {h}: {mgmt_iface[h]}")

    if iface_details:
        print("\nOther Interface Details:\n")
        rows = [[d.get(h, "") for h in headers] for d in iface_details]
        print(tabulate(rows, headers=headers, tablefmt="tsv"))

    if transceiver_details:
        print("\nPort Transceiver Details:\n")
        headers2 = ["interface", "transmitter technology", "connector type",
                    "laser wavelength", "vendor name", "vendor product"]
        rows2 = [[d.get(h, "") for h in headers2] for d in transceiver_details]
        print(tabulate(rows2, headers=headers2, tablefmt="tsv"))


def format_raw(lines, sec):
    return "".join(lines[sec['content_start']:sec['content_end']])


def main():
    filename = "network.txt"
    lines, sections = parse_sections(filename)

    default_section = "show interface"
    sec = next((s for s in sections if s['title'].lower() == default_section), None)

    if sec:
        section_lines = lines[sec['content_start']:sec['content_end']]
        print("\nDefault section: show interface\n")
        print_show_interface_tables(section_lines)
    else:
        print("Section 'show interface' not found.")

    print("\nType a section name, 'list' to show titles, index number, or 'exit' to quit.\n")
    while True:
        try:
            user = input(f"Enter section name (default: '{default_section}'): ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nExiting...")
            break

        if user.lower() == "exit":
            print("Exiting...")
            break

        if user.lower() == "list":
            print("\nAvailable sections:")
            for idx, sec in enumerate(sections, 1):
                print(f"{idx}. {sec['title']}")
            print()
            continue

        if user.isdigit():
            idx = int(user)
            if 1 <= idx <= len(sections):
                sec = sections[idx - 1]
                if sec['title'].lower() == default_section:
                    section_lines = lines[sec['content_start']:sec['content_end']]
                    print_show_interface_tables(section_lines)
                else:
                    print("\n" + format_raw(lines, sec) + "\n")
            else:
                print(f"Index out of range (1..{len(sections)}).")
            continue

        if user == "":
            user = default_section

        sec = next((s for s in sections if s['title'].lower() == user.lower()), None)
        if sec is None:
            print(f"\nSection '{user}' not found. Use 'list' to view available sections.\n")
        else:
            section_lines = lines[sec['content_start']:sec['content_end']]
            if sec['title'].lower() == default_section:
                print_show_interface_tables(section_lines)
            else:
                print("\n" + format_raw(lines, sec) + "\n")


if __name__ == "__main__":
    main()

