import re

def parse_statistics_file(filename="statistics.txt"):
    with open(filename, "r", encoding="utf-8") as f:
        content = f.read()

    # Split on lines of equal signs
    parts = re.split(r"^=+\s*$", content, flags=re.MULTILINE)

    sections = {}
    for i in range(1, len(parts) - 1, 2):
        title = parts[i].strip()
        data = parts[i + 1].strip()
        sections[title] = data

    return sections


def print_section(title, data):
    print("\n" + "=" * 24)
    print(title)
    print("=" * 24)
    print(data)
    print("=" * 24 + "\n")


def print_regex_section(title, data):
    lines = data.splitlines()

    header = []
    filtered_rows = []

    for line in lines:
        if re.match(r"^-{5,}", line):  # separator lines
            header.append(line)
        elif line.strip().startswith("Filter"):
            header.append(line)
        elif line.strip():
            parts = line.split()
            try:
                matches = int(parts[-2])  # second to last column is Matches
                if matches == 0:
                    filtered_rows.append(line)
            except (ValueError, IndexError):
                filtered_rows.append(line)

    print("\n" + "=" * 24)
    print(title)
    print("=" * 24)
    for h in header:
        print(h)
    for row in filtered_rows:
        print(row)
    print("=" * 24 + "\n")


def print_packet_stats(title, data):
    lines = data.splitlines()
    capture = False
    captured_lines = []

    for line in lines:
        if line.strip().startswith("Totals across all network ports:"):
            capture = True
        if capture:
            captured_lines.append(line)

    print("\n" + "=" * 24)
    print(title)
    print("=" * 24)
    if captured_lines:
        print("\n".join(captured_lines))
    else:
        print("⚠️ No totals found in this section.")
    print("=" * 24 + "\n")


def main():
    sections = parse_statistics_file()

    while True:
        user_input = input("\nEnter section title (or type 'exit' to quit): ").strip()

        if user_input.lower() in ("exit", "quit"):
            print("👋 Exiting...")
            break

        if user_input not in sections:
            print(f"⚠️ Section '{user_input}' not found in file.\n")
            continue

        if user_input == "debug np regex show count 1000 maximum":
            print_regex_section(user_input, sections[user_input])
        elif user_input == "show np packet-size details":
            print_packet_stats(user_input, sections[user_input])
        else:
            print_section(user_input, sections[user_input])


if __name__ == "__main__":
    main()

