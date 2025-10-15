import csv
from datetime import datetime, timedelta
from collections import defaultdict

LOG_FILE = "system.log"
CSV_2MONTHS_OUT = "parsed_system_2months.csv"
CONTEXT_LINES = 5  # change if you want different context size

# ANSI color codes for severities
RESET = "\033[0m"
SEV_COLORS = {
    "EMERG": "\033[91m",   # bright red
    "CRIT":  "\033[31m",   # dark red
    "ERROR": "\033[91m",   # bright red (approx orange-red)
    "WARNING":"\033[93m",  # yellow
}

# -----------------------------
# Utilities
# -----------------------------
def parse_date(dstr):
    """Try parse with milliseconds, then without. Return datetime or None."""
    for fmt in ("%Y-%m-%d %H:%M:%S.%f", "%Y-%m-%d %H:%M:%S"):
        try:
            return datetime.strptime(dstr, fmt)
        except Exception:
            continue
    return None

def colorize_severity_token(sev_token):
    """Return the severity token colored for terminal based on severity suffix."""
    if not sev_token:
        return sev_token
    base = sev_token.rstrip(":").split("-")[-1].upper()
    color = SEV_COLORS.get(base, "")
    return f"{color}{sev_token}{RESET}" if color else sev_token

# -----------------------------
# Parse logs (tab-delimited)
# -----------------------------
def parse_log_file():
    logs = []
    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            for line in f:
                line = line.rstrip("\n")
                if not line:
                    continue
                parts = line.split("\t", 4)  # Index, Date, Host, Service Severity, Message
                if len(parts) < 5:
                    # fallback: whitespace split
                    parts = line.split(None, 4)
                    if len(parts) < 5:
                        continue
                logs.append({
                    "Index": parts[0].strip(),
                    "Date": parts[1].strip(),
                    "Host": parts[2].strip(),
                    "Service Severity": parts[3].strip(),
                    "Message": parts[4].strip(),
                })
    except FileNotFoundError:
        print(f"Log file '{LOG_FILE}' not found.")
    return logs

# -----------------------------
# Filter logs by days relative to latest timestamp in file
# -----------------------------
def filter_logs_by_days(logs, days):
    if not logs:
        return []

    latest_dt = None
    for e in logs:
        dt = parse_date(e["Date"])
        if dt and (latest_dt is None or dt > latest_dt):
            latest_dt = dt

    if latest_dt is None:
        return []

    cutoff = latest_dt - timedelta(days=days)
    filtered = [e for e in logs if (parse_date(e["Date"]) and parse_date(e["Date"]) >= cutoff)]
    return filtered

# -----------------------------
# Compute counts for (Host,Severity,Message)
# -----------------------------
def compute_counts(logs):
    counts = defaultdict(int)
    for e in logs:
        key = (e["Host"], e["Service Severity"], e["Message"])
        counts[key] += 1
    return counts

# -----------------------------
# Save CSV for last 2 months (uses counts for that 2-month set)
# -----------------------------
def save_to_csv(logs, counts, out=CSV_2MONTHS_OUT):
    if not logs:
        print("No logs to write to CSV.")
        return
    with open(out, "w", newline="", encoding="utf-8") as fh:
        fieldnames = ["Index", "Date", "Host", "Service Severity", "Message", "Count"]
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        for e in logs:
            key = (e["Host"], e["Service Severity"], e["Message"])
            cnt = counts.get(key, 1)
            count_col = f"Total same message count is *{cnt}*" if cnt > 1 else ""
            writer.writerow({
                "Index": e["Index"],
                "Date": e["Date"],
                "Host": e["Host"],
                "Service Severity": e["Service Severity"],
                "Message": e["Message"],
                "Count": count_col
            })
    print(f"\nCSV (last 2 months) saved as: {out}")

# -----------------------------
# Context helpers & display builder
# -----------------------------
def gather_context_indices(match_indices, total_len, context=CONTEXT_LINES):
    ctx = set()
    for idx in match_indices:
        start = max(0, idx - context)
        end = min(total_len - 1, idx + context)
        for j in range(start, end + 1):
            ctx.add(j)
    return sorted(ctx)

def build_display_rows_from_indices(indices, logs, counts):
    # Map (Host,Severity,Message) -> list of indices present in `indices`
    key_to_idxs = {}
    for i in indices:
        e = logs[i]
        key = (e["Host"], e["Service Severity"], e["Message"])
        key_to_idxs.setdefault(key, []).append(i)

    display_rows = []
    for key, idx_list in key_to_idxs.items():
        # pick the latest occurrence among idx_list (by date)
        best_idx = max(idx_list, key=lambda x: parse_date(logs[x]["Date"]) or datetime.min)
        e = logs[best_idx]
        cnt = counts.get(key, 1)
        count_col = f"Total same message count is *{cnt}*" if cnt > 1 else ""
        display_rows.append({
            "Index": e["Index"],
            "Date": e["Date"],
            "Host": e["Host"],
            "Service Severity": e["Service Severity"],
            "Message": e["Message"],
            "Count": count_col,
            "dt": parse_date(e["Date"]) or datetime.min
        })

    # latest -> oldest
    display_rows.sort(key=lambda x: x["dt"], reverse=True)
    return display_rows

# -----------------------------
# CLI
# -----------------------------
def main():
    logs = parse_log_file()
    if not logs:
        print("No log entries parsed.")
        return

    # --- generate CSV for last 60 days (2 months) relative to latest log timestamp ---
    last_2months = filter_logs_by_days(logs, 60)
    if last_2months:
        counts_2months = compute_counts(last_2months)
        save_to_csv(last_2months, counts_2months, out=CSV_2MONTHS_OUT)
    else:
        print("No logs available for the last 2 months to write CSV.")

    # --- ask user how many days to display on screen (no change to previous behavior) ---
    try:
        days_input = input("How many days of logs do you want to display? (e.g., 7, 30, 90). Press Enter for 30: ").strip()
        days = int(days_input) if days_input else 30
        if days <= 0:
            print("Non-positive days; defaulting to 30.")
            days = 30
    except Exception:
        print("Invalid input; defaulting to last 30 days.")
        days = 30

    filtered = filter_logs_by_days(logs, days)
    if not filtered:
        print("No logs found in the requested time range for screen display.")
        return

    # compute counts for the filtered set (used for counts shown on screen)
    counts_filtered = compute_counts(filtered)

    print("\nLogs loaded for screen display. Type 'list' for severities, 'exit' to quit.\n")

    severities = sorted({e["Service Severity"] for e in filtered})

    while True:
        cmd_raw = input("Enter command (keyword/list/exit): ").strip()
        if not cmd_raw:
            continue
        cmd = cmd_raw.strip()

        if cmd.lower() == "exit":
            print("Exiting...")
            break

        if cmd.lower() == "list":
            print("\nAvailable Severities:")
            for s in severities:
                print(" -", colorize_severity_token(s))
            print()
            continue

        # normalize user input: allow severity with or without trailing colon
        cmd_norm = cmd.lower().rstrip(":")
        match_indices = []
        for idx, e in enumerate(filtered):
            msg_lower = e["Message"].lower()
            sev_lower = e["Service Severity"].lower().rstrip(":")
            host_lower = e["Host"].lower()
            if cmd_norm in msg_lower or cmd_norm == sev_lower or cmd_norm in host_lower:
                match_indices.append(idx)

        if not match_indices:
            print(f"No matches found for '{cmd}'")
            continue

        # gather merged context indices
        ctx_indices = gather_context_indices(match_indices, len(filtered), context=CONTEXT_LINES)

        # build deduplicated display rows picking latest occurrence per identical message
        display_rows = build_display_rows_from_indices(ctx_indices, filtered, counts_filtered)

        # print results
        print(f"\nResults for '{cmd}' (context ±{CONTEXT_LINES} lines, deduplicated, latest->oldest):\n")
        for r in display_rows:
            sev_colored = colorize_severity_token(r["Service Severity"])
            if r["Count"]:
                print(f"{r['Index']} | {r['Date']} | {r['Host']} | {sev_colored} | {r['Message']} | {r['Count']}")
            else:
                print(f"{r['Index']} | {r['Date']} | {r['Host']} | {sev_colored} | {r['Message']}")
        print()

if __name__ == "__main__":
    main()

