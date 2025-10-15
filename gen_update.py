#!/usr/bin/env python3
import re
from tabulate import tabulate

# -------------------------
# Helpers: section/subsection parsing
# -------------------------
def parse_sections_from_file(filename="general.txt"):
    """Parse top-level sections delimited by a line of '=' (same logic as before)."""
    with open(filename, "r", encoding="utf-8") as f:
        lines = f.read().splitlines()

    sections = {}
    i = 0
    while i < len(lines):
        if lines[i].strip() == "========================":
            # next line is section name (if present)
            if i + 1 < len(lines):
                section_name = lines[i + 1].strip()
            else:
                break

            # Advance past the header lines
            i += 2
            if i < len(lines) and lines[i].strip() == "========================":
                i += 1

            # Collect data until next separator or EOF
            data_lines = []
            while i < len(lines) and lines[i].strip() != "========================":
                data_lines.append(lines[i])
                i += 1

            sections[section_name] = "\n".join(data_lines).rstrip("\n")
        else:
            i += 1
    return sections


def _is_hash_line(s):
    return bool(s) and set(s.strip()) == {"#"} and len(s.strip()) >= 3


def parse_boxed_subsections_from_display(display_text):
    """
    Parse subsections that are boxed headers:
    ##########
    # NAME   #
    ##########
    For robustness:
      - A subsection starts at a boxed header (three lines: hashes, '# NAME #', hashes)
      - It ends at the next boxed header (so nested filter 'exit' lines won't prematurely end)
      - If no next boxed header exists, fall back to ending at a top-level 'exit' (no leading spaces) or EOF.
    Returns: dict name -> content (string)
    """
    subsections = {}
    lines = display_text.splitlines()
    i = 0
    while i < len(lines):
        # detect top border line of hashes (at least length 3)
        if _is_hash_line(lines[i]):
            # ensure next two lines exist and form the boxed header
            if i + 2 < len(lines) and _is_hash_line(lines[i + 2]):
                header_line = lines[i + 1]
                if header_line.strip().startswith("#") and header_line.strip().endswith("#"):
                    subsection_name = header_line.strip("#").strip()
                    # capture until next boxed header (don't consume the next header)
                    captured = []
                    j = i + 3
                    found_next_box = False
                    while j < len(lines):
                        if _is_hash_line(lines[j]):
                            # potential start of next boxed header; ensure it's indeed a boxed header with the next 2 lines
                            if j + 2 < len(lines) and _is_hash_line(lines[j + 2]):
                                found_next_box = True
                                break
                        captured.append(lines[j])
                        j += 1

                    # If we didn't find next boxed header, fall back to stopping at top-level 'exit' (no leading spaces)
                    if not found_next_box:
                        # find an 'exit' line with no leading spaces after current j-start
                        # Only consider exits that start at column 0 (no leading spaces)
                        k = i + 3
                        captured2 = []
                        while k < len(lines):
                            line = lines[k]
                            if line.strip().lower() == "exit" and not line.startswith(" "):
                                # stop here; include this exit line in captured2 then break
                                captured2.append(line)
                                k += 1
                                break
                            captured2.append(line)
                            k += 1
                        if captured2:
                            captured = captured2

                    subsections[subsection_name] = "\n".join(captured).rstrip("\n")
                    # Continue scanning from either the next boxed header (if found) or j/k:
                    # Move i to the start of the next boxed header if found, else move past the captured area
                    if found_next_box:
                        i = j
                        continue
                    else:
                        # move i beyond the captured area we consumed
                        # compute how many lines we consumed: we started at i and consumed header + captured2
                        i = max(i + 3 + len(captured), i + 3)
                        continue
        i += 1
    return subsections


# -------------------------
# Utility: split profiles inside a subsection
# -------------------------
def split_profiles(subsection_text):
    """
    Return (leading_text, [profile_blocks], trailing_text)
    Profiles detected by lines starting with 'profile "name"'
    Each profile block runs up to the next 'profile' or end of subsection.
    """
    pattern = re.compile(r'^\s*profile\s+"[^"]+"', flags=re.MULTILINE | re.IGNORECASE)
    matches = list(pattern.finditer(subsection_text))
    if not matches:
        return subsection_text, [], ""

    profiles = []
    leading = subsection_text[: matches[0].start()]
    for idx, m in enumerate(matches):
        start = m.start()
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(subsection_text)
        profiles.append(subsection_text[start:end])
    trailing = subsection_text[end:] if end < len(subsection_text) else ""
    return leading, profiles, trailing


# -------------------------
# Utility: remove filter blocks from a single profile (keep header and other lines)
# -------------------------
def remove_filter_blocks_and_insert_placeholder(profile_text):
    """
    Keep every line except 'filter ...' blocks (from 'filter <id>' up to the next 'exit' line).
    Keep the '#FILTER OVERRIDES' header if present, and insert a single placeholder under it:
      [Filter details skipped – summarized below]
    """
    lines = profile_text.splitlines()
    out_lines = []
    i = 0
    placeholder_inserted = False

    while i < len(lines):
        line = lines[i]
        stripped = line.strip()

        # If header line exists like '# FILTER OVERRIDES' (various spacing), keep it and insert placeholder
        if re.match(r'^\s*#\s*FILTER\s+OVERRIDES\b', stripped, flags=re.IGNORECASE):
            out_lines.append(line)
            if not placeholder_inserted:
                indent = re.match(r'^(\s*)', line).group(1) or ""
                out_lines.append(indent + "    [Filter details skipped – summarized below]")
                placeholder_inserted = True
            i += 1
            continue

        # If a filter block starts here, skip all lines until the next 'exit' (the filter's exit)
        if re.match(r'^\s*filter\s+\S+', line, flags=re.IGNORECASE):
            # If placeholder wasn't already inserted (no explicit header), add it now with same indent
            if not placeholder_inserted:
                indent = re.match(r'^(\s*)', line).group(1) or ""
                out_lines.append(indent + "    [Filter details skipped – summarized below]")
                placeholder_inserted = True
            # skip until the filter's exit (a line whose stripped content is 'exit')
            i += 1
            while i < len(lines) and lines[i].strip().lower() != "exit":
                i += 1
            # skip the exit of the filter block as well
            if i < len(lines) and lines[i].strip().lower() == "exit":
                i += 1
            continue

        # otherwise keep the line
        out_lines.append(line)
        i += 1

    return "\n".join(out_lines).rstrip("\n")


# -------------------------
# Counting filter overrides inside a raw profile block
# -------------------------
def count_filter_overrides(profile_text):
    """
    For each 'filter <id> ... exit' block inside profile_text, count the number of
    standalone 'enable' and 'disable' lines. Ignore lines that start with 'afc' for enable/disable counts,
    but capture AFC separately.
    Returns:
      enabled_count (int),
      disabled_count (int),
      enabled_by_actionset (dict mapping actionset_str -> count)
    """
    enabled = 0
    disabled = 0
    actionset_counts = {}

    # find filter blocks robustly: locate "filter <id>" and capture until its 'exit'
    fl_pattern = re.compile(r'^\s*filter\s+(\S+)', flags=re.MULTILINE | re.IGNORECASE)
    for m in fl_pattern.finditer(profile_text):
        start_idx = m.start()
        # find the exit corresponding to this filter
        # search from m.end() forward for a line that is exactly 'exit' (case-insensitive)
        rest = profile_text[m.end():]
        exit_match = re.search(r'^\s*exit\s*$', rest, flags=re.MULTILINE | re.IGNORECASE)
        block = rest[: exit_match.end()] if exit_match else rest

        # extract actionset for this block if present
        a_m = re.search(r'actionset\s*"([^"]+)"', block, flags=re.IGNORECASE)
        actionset = a_m.group(1).strip() if a_m else None

        # look for enable/disable lines in the block (top-level ones, ignore afc)
        for line in block.splitlines():
            s = line.strip().lower()
            if not s:
                continue
            if s.startswith("afc"):
                continue
            if s == "enable":
                enabled += 1
                if actionset:
                    k = actionset.replace(" ", "")
                    actionset_counts[k] = actionset_counts.get(k, 0) + 1
                else:
                    # put under Unknown if no actionset
                    actionset_counts["Unknown"] = actionset_counts.get("Unknown", 0) + 1
            elif s == "disable":
                disabled += 1
    return enabled, disabled, actionset_counts


# -------------------------
# Build detailed filter table for a profile
# -------------------------
def build_filter_detail_table(profile_text):
    """
    Parse filter blocks within a profile and return a list of rows for the detailed table:
    Columns: Filter | Type | Actionset | Status | AFC | Scan/Sweep | EXCEPTIONS
    """
    rows = []
    # find each filter block starting point
    fl_pattern = re.compile(r'^\s*filter\s+(\S+)', flags=re.MULTILINE | re.IGNORECASE)
    for m in fl_pattern.finditer(profile_text):
        filter_id = m.group(1).strip()
        # capture from m.end() until its matching exit
        rest = profile_text[m.end():]
        exit_match = re.search(r'^\s*exit\s*$', rest, flags=re.MULTILINE | re.IGNORECASE)
        block = rest[: exit_match.end()] if exit_match else rest

        # default values
        typ = "OVERRIDES"  # as per user examples
        actionset = "NA"
        status = ""
        afc = "NA"
        scan_sweep = "NA"
        exceptions = "NA"

        for line in block.splitlines():
            s = line.strip()
            if not s:
                continue
            # actionset
            am = re.match(r'actionset\s*"([^"]+)"', s, flags=re.IGNORECASE)
            if am:
                actionset = am.group(1).strip()
                continue
            # status enable/disable (top-level)
            if s.lower() == "enable":
                status = "enable"
                continue
            if s.lower() == "disable":
                status = "disable"
                continue
            # AFC
            if s.lower().startswith("afc"):
                # examples: "afc enable" or "afc disable"
                parts = s.split()
                if len(parts) >= 2:
                    afc = parts[1].lower()
                else:
                    afc = "NA"
                continue
            # scan/sweep or exceptions markers may be headers; we keep NA unless explicit lines appear
            # If any lines under these sections appear later with enable/disable, they'd be captured above.
        # Normalize actionset formatting
        actionset_display = actionset if actionset != "NA" else "NA"
        status_display = status if status else "NA"
        rows.append([filter_id, typ, actionset_display, status_display, afc, scan_sweep, exceptions])
    return rows


# -------------------------
# IPS PREFERENCES handler
# -------------------------
def handle_ips_preferences(subsection_text):
    leading, profiles, trailing = split_profiles(subsection_text)

    output_lines = []
    summary_rows = []

    # print leading part (e.g., 'ips', '#PROFILES', etc.) if present
    if leading and leading.strip():
        output_lines.append(leading.rstrip("\n"))

    # process each profile block
    for prof in profiles:
        # extract profile name
        nm = re.search(r'profile\s+"([^"]+)"', prof, flags=re.IGNORECASE)
        profile_name = nm.group(1) if nm else "UNKNOWN"

        # display profile with filter blocks removed
        display_profile = remove_filter_blocks_and_insert_placeholder(prof)
        output_lines.append(display_profile.rstrip("\n"))

        # compute counts on raw profile content
        en, dis, actionset_counts = count_filter_overrides(prof)
        summary_rows.append((profile_name, en, dis, actionset_counts, prof))

    # append trailing if any
    if trailing and trailing.strip():
        output_lines.append(trailing.rstrip("\n"))

    # Build summary table (if any profiles present)
    if summary_rows:
        headers = ["Profile", "Override Enabled Filters", "Override Disabled Filters"]
        table_rows = []
        # for each profile, create the formatted enabled cell with breakdown
        for pr in summary_rows:
            pname, en, dis, actionset_counts, _ = pr
            # Format breakdown text like: (Block+Notify=1, P+N=1)
            if actionset_counts:
                parts = []
                for k, v in actionset_counts.items():
                    # restore spacing in actionset key for readability if user had spaces removed
                    display_key = re.sub(r'(?<=\w)(?=[A-Z])', ' ', k) if k != "Unknown" else "Unknown"
                    # But better to just show original key without extra manipulation:
                    display_key = k
                    parts.append(f"{display_key}={v}")
                breakdown = ", ".join(parts)
                enabled_cell = f"{en} ({breakdown})"
            else:
                enabled_cell = str(en)
            table_rows.append([pname, enabled_cell, dis])
        summary_table = tabulate(table_rows, headers=headers, tablefmt="grid", stralign="right", numalign="right")
        output_lines.append("\n" + summary_table)

    return "\n".join(output_lines), {r[0]: r[4] for r in summary_rows}  # return also map profile_name -> raw profile_text


# -------------------------
# TRAFFIC MANAGEMENT handler (unchanged logic)
# -------------------------
def handle_traffic_management(subsection_text):
    lines = subsection_text.splitlines()
    profile_name = None
    tables = {}
    current_filter = {}
    rows = []

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("profile "):
            if profile_name and rows:
                tables[profile_name] = rows
                rows = []
            # profile "NAME"
            profile_name = re.sub(r'^\s*profile\s+', '', line, flags=re.IGNORECASE).strip().strip('"')
        elif re.match(r'^\s*traffic-filter\s+"', raw, flags=re.IGNORECASE):
            # if there is a previous partially-captured filter, append it
            if current_filter:
                rows.append([
                    current_filter.get("name",""),
                    current_filter.get("src_ip","any"),
                    current_filter.get("src_port","any"),
                    current_filter.get("dst_ip","any"),
                    current_filter.get("dst_port","any"),
                    current_filter.get("action",""),
                    current_filter.get("position",""),
                    current_filter.get("status","")
                ])
                current_filter = {}
            # start new filter block
            m = re.search(r'traffic-filter\s+"([^"]+)"', raw, flags=re.IGNORECASE)
            if m:
                current_filter["name"] = m.group(1)
        elif "move to position" in line.lower():
            current_filter["position"] = line.split()[-1]
        elif line.lower() in ("enable", "disable"):
            current_filter["status"] = line.lower()
        elif line.lower().startswith("action "):
            current_filter["action"] = line.split(" ",1)[1]
        elif line.lower().startswith("ip "):
            # ip ipv4 src-address 10.0.0.1  OR ip ipv4 dst-address ...
            if "src-address" in line:
                current_filter["src_ip"] = line.split()[-1]
            if "dst-address" in line:
                current_filter["dst_ip"] = line.split()[-1]
        elif line.lower().startswith("protocol "):
            # protocol tcp src-port 8022  OR protocol tcp dst-port 8022
            if "src-port" in line:
                current_filter["src_port"] = line.split()[-1]
            if "dst-port" in line:
                current_filter["dst_port"] = line.split()[-1]
        elif line.lower() == "exit":
            if current_filter:
                rows.append([
                    current_filter.get("name",""),
                    current_filter.get("src_ip","any"),
                    current_filter.get("src_port","any"),
                    current_filter.get("dst_ip","any"),
                    current_filter.get("dst_port","any"),
                    current_filter.get("action",""),
                    current_filter.get("position",""),
                    current_filter.get("status","")
                ])
                current_filter = {}

    if profile_name and rows:
        tables[profile_name] = rows

    # Format output
    output = []
    for profile, rows in tables.items():
        if not rows:
            continue
        output.append(f'\nProfile: "{profile}"')
        headers = ["Filter Name","Src IP","Src Port","Dst IP","Dst Port","Action","Position","Status"]
        output.append(tabulate(rows, headers=headers, tablefmt="grid"))
    return "\n".join(output)


# -------------------------
# VIRTUAL SEGMENTS handler (unchanged)
# -------------------------
def handle_virtual_segments(subsection_text):
    lines = subsection_text.splitlines()
    rows = []
    current = {}

    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        if line.lower().startswith("virtual-segment "):
            # flush previous if exists
            if current:
                rows.append([
                    current.get("name",""),
                    current.get("description",""),
                    current.get("position",""),
                    current.get("ips",""),
                    current.get("reputation",""),
                    current.get("in_port",""),
                    current.get("out_port","")
                ])
            current = {"name": re.sub(r'^\s*virtual-segment\s+', '', line, flags=re.IGNORECASE).strip().strip('"')}
        elif line.lower().startswith("# description"):
            # "# description "System virtual segment (1-1A to 1-1B)"" 
            m = re.search(r'#\s*description\s*"([^"]+)"', line, flags=re.IGNORECASE)
            if m:
                current["description"] = m.group(1)
        elif "move to position" in line.lower():
            current["position"] = line.split()[-1]
        elif line.lower().startswith("ips-profile"):
            m = re.search(r'ips-profile\s*"([^"]+)"', line, flags=re.IGNORECASE)
            if m:
                current["ips"] = m.group(1)
        elif line.lower().startswith("reputation-profile"):
            m = re.search(r'reputation-profile\s*"([^"]+)"', line, flags=re.IGNORECASE)
            if m:
                current["reputation"] = m.group(1)
        elif line.lower().startswith("#bind") or line.lower().startswith("bind"):
            # handle commented or uncommented forms
            m = re.search(r'in-port\s+(\S+)\s+out-port\s+(\S+)', line, flags=re.IGNORECASE)
            if m:
                current["in_port"] = m.group(1)
                current["out_port"] = m.group(2)
        elif line.lower() == "exit":
            if current:
                rows.append([
                    current.get("name",""),
                    current.get("description",""),
                    current.get("position",""),
                    current.get("ips",""),
                    current.get("reputation",""),
                    current.get("in_port",""),
                    current.get("out_port","")
                ])
                current = {}

    if not rows:
        return "[No virtual segments found]"

    headers = ["Name","Description","Position","IPS Profile","Reputation Profile","In Port","Out Port"]
    return tabulate(rows, headers=headers, tablefmt="grid")


# -------------------------
# Main interactive loop
# -------------------------
def main():
    filename = "general.txt"
    sections = parse_sections_from_file(filename)
    # parse boxed subsections only from the display-config running section (if exists)
    display_section_text = sections.get("display-config running", "")
    subsections = parse_boxed_subsections_from_display(display_section_text)

    # flat index: top-level sections + boxed subsections
    index = {}
    index.update(sections)
    index.update(subsections)

    # prepare case-insensitive lookup map
    lookup = {k.lower(): k for k in index.keys()}
    # add "filter detail" as a special command
    lookup["filter detail"] = "Filter Detail"

    prompt = "\nEnter option (or 'list' to see sections, 'Filter Detail' for per-profile filter table, 'exit' to quit): "

    print("Script loaded. Type 'list' to view available sections and 'exit' to quit.")

    while True:
        choice = input(prompt).strip()
        if not choice:
            continue
        if choice.lower() == "exit":
            break
        if choice.lower() == "list":
            print("\nAvailable options:")
            for key in sorted(index.keys()):
                print(" -", key)
            print(" - Filter Detail")
            continue

        # Handle Filter Detail special command
        if choice.lower() == "filter detail":
            # Ask for profile name
            prof_name = input("Enter profile name (exact as in IPS PREFERENCES): ").strip()
            if not prof_name:
                print("No profile name entered.")
                continue
            # find the profile raw text from IPS PREFERENCES
            ips_section_key = None
            # find the exact key for IPS PREFERENCES (case-insensitive)
            for k in index.keys():
                if k.lower() == "ips preferences" or "ips preferences" in k.lower():
                    ips_section_key = k
                    break
            if not ips_section_key:
                print("IPS PREFERENCES section not found.")
                continue
            _, profile_map = handle_ips_preferences(index[ips_section_key])
            # profile_map returned earlier maps profile_name -> raw profile_text
            if prof_name not in profile_map:
                # try case-insensitive match
                matched = None
                for pname in profile_map.keys():
                    if pname.lower() == prof_name.lower():
                        matched = pname
                        break
                if matched:
                    prof_name = matched
                else:
                    print("Profile not found in IPS PREFERENCES. Use 'list' to view section names and check spelling.")
                    continue
            profile_raw = profile_map[prof_name]
            rows = build_filter_detail_table(profile_raw)
            if not rows:
                print(f"No filters found for profile '{prof_name}'.")
                continue
            headers = ["Filter", "Type", "Actionset", "Status", "AFC", "Scan/Sweep", "EXCEPTIONS"]
            print(f"\nProfile Name: {prof_name}\n")
            print(tabulate(rows, headers=headers, tablefmt="grid"))
            continue

        # otherwise try to match the choice to an index key (case-insensitive)
        key = lookup.get(choice.lower())
        if not key:
            print("Option not found. Type 'list' to see available options.")
            continue

        print(f"\n{key}\n{'-'*40}")
        content = index[key]
        # route to handlers by normalized key
        nkey = key.lower()
        if "ips preferences" in nkey:
            output_text, _ = handle_ips_preferences(content)
            print(output_text)
        elif "traffic-management" in nkey or "traffic management" in nkey:
            print(handle_traffic_management(content))
        elif "virtual segments" in nkey or "virtual-segments" in nkey:
            print(handle_virtual_segments(content))
        else:
            print(content)


if __name__ == "__main__":
    main()

