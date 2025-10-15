import csv
import argparse
from pathlib import Path
import ipaddress
from datetime import datetime, timedelta
from collections import Counter
from tabulate import tabulate

# Fixed header mapping (exactly 30 columns, as per your spec)
HEADER = [
    "INDEX","TIMESTAMP","HOST","VERSION","POLICY_UUID","SEVERITY","SIGNATURE",
    "PROTOCOL","SOURCE_IP","SOURCE_PORT","DESTINATION_IP","DESTINATION_PORT",
    "HIT_COUNT","VLAN","PERIOD","MESSAGE_PARAMS","TRACE_VER","BUCKET_ID",
    "SEQ_BEGIN","SEQ_END","QACTION","ACTION_TYPE","ACTION_SET_UUID",
    "RATE_LIMIT_RATE","IN_IFACE","OUT_IFACE","VIRTUAL_SEGMENT",
    "CLIENT_IP","URI_META","SSL"
]

# Display only these columns (drop empty ones dynamically later)
DISPLAY_COLS = [
    "INDEX","TIMESTAMP","HOST","SEVERITY","SIGNATURE","PROTOCOL",
    "SOURCE_IP","SOURCE_PORT","DESTINATION_IP","DESTINATION_PORT",
    "HIT_COUNT","VLAN","ACTION_TYPE","ACTION_SET_UUID","RATE_LIMIT_RATE",
    "IN_IFACE","OUT_IFACE","VIRTUAL_SEGMENT","CLIENT_IP","URI_META","SSL"
]

TARGET_FILES = ["ipsAlert.log", "ipsBlock.log", "reputationAlert.log", "reputationBlock.log"]


def parse_file(filepath, outpath):
    """Parse a single log file into CSV with fixed 30 columns."""
    with open(filepath, "r", encoding="utf-8", errors="ignore") as infile, \
         open(outpath, "w", newline="", encoding="utf-8") as outfile:
        writer = csv.writer(outfile)
        writer.writerow(HEADER)

        truncated_count = 0
        for line in infile:
            parts = line.rstrip("\n").split("\t")

            # enforce exactly 30 columns
            if len(parts) < len(HEADER):
                parts.extend([""] * (len(HEADER) - len(parts)))
            elif len(parts) > len(HEADER):
                parts = parts[:len(HEADER)]
                truncated_count += 1

            writer.writerow(parts)

    print(f"Parsed {filepath.name} -> {outpath.name} ({truncated_count} rows truncated)")


def parse_logs(workdir):
    """Parse all target log files into *_parsed.csv."""
    workdir = Path(workdir)
    for fname in TARGET_FILES:
        fpath = workdir / fname
        if not fpath.exists():
            continue
        outpath = workdir / f"{fpath.stem}_parsed.csv"
        parse_file(fpath, outpath)


def load_csvs(workdir):
    """Load parsed CSVs into memory, attach SOURCE_FILE info."""
    rows = []
    for fname in TARGET_FILES:
        parsed_path = Path(workdir) / f"{Path(fname).stem}_parsed.csv"
        if not parsed_path.exists():
            continue
        with open(parsed_path, newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                row["SOURCE_FILE"] = parsed_path.name
                rows.append(row)
    return rows


def parse_time(ts):
    try:
        return datetime.strptime(ts.split()[0] + " " + ts.split()[1].split(".")[0], "%Y-%m-%d %H:%M:%S")
    except Exception:
        return None


def filter_rows(rows, ip_filter, days):
    """Filter rows by IP/network and time duration (from latest timestamp)."""
    filtered = []

    # Build network or single IP
    try:
        if "/" in ip_filter:
            network = ipaddress.ip_network(ip_filter, strict=False)
        else:
            network = ipaddress.ip_network(ip_filter + "/32")
    except ValueError:
        print(f"Invalid IP/network: {ip_filter}")
        return []

    # Find max timestamp in dataset
    max_ts = None
    for r in rows:
        ts = parse_time(r["TIMESTAMP"])
        if ts and (max_ts is None or ts > max_ts):
            max_ts = ts

    if not max_ts:
        return []

    cutoff = max_ts - timedelta(days=days)

    for r in rows:
        ts = parse_time(r["TIMESTAMP"])
        if not ts or ts < cutoff:
            continue

        # Match source/destination IP if valid
        src_ok = False
        dst_ok = False
        try:
            if r["SOURCE_IP"]:
                src_ok = ipaddress.ip_address(r["SOURCE_IP"]) in network
        except ValueError:
            pass
        try:
            if r["DESTINATION_IP"]:
                dst_ok = ipaddress.ip_address(r["DESTINATION_IP"]) in network
        except ValueError:
            pass

        if src_ok or dst_ok:
            filtered.append(r)

    return filtered


def display_grouped_rows(rows):
    """Display results grouped by source file, dropping empty columns."""
    if not rows:
        print("No matching rows found.")
        return

    # Group by file
    grouped = {}
    for r in rows:
        grouped.setdefault(r["SOURCE_FILE"], []).append(r)

    for fname, group in grouped.items():
        print(f"\n--- Results from {fname} ---")

        # Drop empty columns across group
        nonempty_cols = [c for c in DISPLAY_COLS if any(r.get(c, "").strip() for r in group)]
        table = [[r.get(c, "") for c in nonempty_cols] for r in group]

        print(tabulate(table, headers=nonempty_cols, tablefmt="grid"))


def analyze_rows(rows):
    """Show top 10 filters by SIGNATURE, IP (src->dst), ACTION_TYPE."""
    if not rows:
        print("No data for analysis.")
        return

    counts = Counter()
    for r in rows:
        sig = r.get("SIGNATURE", "")  # use actual SIGNATURE column
        action = r.get("ACTION_TYPE", "")
        src = r.get("SOURCE_IP", "")
        dst = r.get("DESTINATION_IP", "")
        ip_flow = f"{src} -> {dst}" if src or dst else ""
        key = (sig, ip_flow, action)
        counts[key] += 1

    # Group by source file
    grouped = {}
    for r in rows:
        grouped.setdefault(r["SOURCE_FILE"], []).append(r)

    for fname in grouped:
        print(f"\n--- Analysis from affected IP/network from {fname} ---")
        table = [
            (sig, ip_flow, action, cnt)
            for (sig, ip_flow, action), cnt in counts.most_common(10)
        ]
        print(tabulate(table, headers=["SIGNATURE", "IP_FLOW", "ACTION_TYPE", "COUNT"], tablefmt="grid"))

def interactive_loop(rows):
    """Keep asking user until exit."""
    while True:
        ip_filter = input("\nWhich IP or network to filter? (or type 'exit' to quit): ").strip()
        if ip_filter.lower() == "exit":
            break
        days_str = input("Enter duration in days (e.g. 2, 10, 20): ").strip()
        try:
            days = int(days_str)
        except ValueError:
            print("Invalid days, try again.")
            continue

        filtered = filter_rows(rows, ip_filter, days)
        display_grouped_rows(filtered)

        if filtered:
            ans = input("Do you want to see analysis (y/n)? ").strip().lower()
            if ans == "y":
                analyze_rows(filtered)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--dir", default=".", help="Working directory with logs")
    args = parser.parse_args()

    # Step 1: parse logs into CSV
    parse_logs(args.dir)

    # Step 2: load parsed CSVs
    rows = load_csvs(args.dir)

    # Step 3: interactive loop
    interactive_loop(rows)


if __name__ == "__main__":
    main()
