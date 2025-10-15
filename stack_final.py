# stacking_parser.py

def load_sections(filename, section_headers):
    """
    Parse the stacking.txt file and split it into sections
    based on known section headers.
    Returns a dict {section_header: [lines]}.
    """
    sections = {header: [] for header in section_headers}
    current_section = None

    with open(filename, "r", encoding="utf-8") as f:
        for line in f:
            line = line.rstrip("\n")

            if line in section_headers:  # Found a new section
                current_section = line
                continue

            if current_section:
                # Keep adding lines until another section header is found
                if line in section_headers:
                    current_section = line
                else:
                    sections[current_section].append(line)

    return sections


def main():
    # Fixed section headers (only these will exist)
    section_headers = [
        "show stacking",
        "debug np stack load -details -nocolor",
        "debug np stack show",
        "debug np stack topo -nocolor",
        "debug np stack rti-state -nocolor",
        "debug np stack cpudb -nocolor"
    ]

    filename = "stacking.txt"
    sections = load_sections(filename, section_headers)

    print("Type 'list' to see available sections, or type section name to view its content.")
    print("Type 'exit' to quit.\n")

    while True:
        user_input = input("Enter section: ").strip()

        if user_input.lower() == "exit":
            print("Exiting.")
            break

        elif user_input.lower() == "list":
            print("\nAvailable sections:")
            for header in section_headers:
                print(" -", header)
            print()

        elif user_input in section_headers:
            content = sections.get(user_input, [])
            if content:
                print(f"\n--- {user_input} ---")
                for line in content:
                    print(line)
                print("--- End ---\n")
            else:
                print(f"\nSection '{user_input}' found but has no content.\n")

        else:
            print("Invalid input. Type 'list' to see available sections.\n")


if __name__ == "__main__":
    main()

