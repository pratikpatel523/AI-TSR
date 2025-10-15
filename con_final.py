import glob
import os
import openpyxl
from openpyxl.styles import Font, Border, Side

def get_all_data_from_files(base_file_pattern):
    """
    Finds and reads all files matching the pattern into a single list of data.
    """
    files_to_process = glob.glob(f"{base_file_pattern}*")
    
    if not files_to_process:
        print(f"No files found matching the pattern '{base_file_pattern}*'.")
        return []
    
    print(f"Found {len(files_to_process)} files to process: {files_to_process}")
    all_data = []
    for filepath in sorted(files_to_process):
        try:
            with open(filepath, 'r') as infile:
                for line in infile:
                    line = line.strip()
                    if not line:
                        continue
                    fields = line.split(',')
                    if len(fields) == 11:
                        all_data.append(fields)
        except IOError as e:
            print(f"Could not read file {filepath}: {e}")
            
    return all_data

def get_top_src_ip_drops(data, top_n=10):
    """
    Calculates the top N source IPs by drop count.
    Returns a sorted list of (ip, drops) tuples.
    """
    src_ip_drops = {}
    for fields in data:
        try:
            drop_count = int(fields[10])
            src_ip_drops[fields[2]] = src_ip_drops.get(fields[2], 0) + drop_count
        except (ValueError, IndexError):
            continue
    return sorted(src_ip_drops.items(), key=lambda item: item[1], reverse=True)[:top_n]

def get_top_dst_ip_drops(data, top_n=10):
    """
    Calculates the top N destination IPs by drop count.
    Returns a sorted list of (ip, drops) tuples.
    """
    dst_ip_drops = {}
    for fields in data:
        try:
            drop_count = int(fields[10])
            dst_ip_drops[fields[4]] = dst_ip_drops.get(fields[4], 0) + drop_count
        except (ValueError, IndexError):
            continue
    return sorted(dst_ip_drops.items(), key=lambda item: item[1], reverse=True)[:top_n]

def get_top_src_port_drops(data, top_n=10):
    """
    Calculates the top N source ports by drop count.
    Returns a sorted list of (port, drops) tuples.
    """
    src_port_drops = {}
    for fields in data:
        try:
            drop_count = int(fields[10])
            src_port_drops[fields[3]] = src_port_drops.get(fields[3], 0) + drop_count
        except (ValueError, IndexError):
            continue
    return sorted(src_port_drops.items(), key=lambda item: item[1], reverse=True)[:top_n]

def get_top_dst_port_drops(data, top_n=10):
    """
    Calculates the top N destination ports by drop count.
    Returns a sorted list of (port, drops) tuples.
    """
    dst_port_drops = {}
    for fields in data:
        try:
            drop_count = int(fields[5])
            dst_port_drops[fields[5]] = dst_port_drops.get(fields[5], 0) + drop_count
        except (ValueError, IndexError):
            continue
    return sorted(dst_port_drops.items(), key=lambda item: item[1], reverse=True)[:top_n]

def get_top_traffic_drops(data, top_n=50):
    """
    Calculates the top N traffic streams by drop count.
    Returns a sorted list of (stream_key, drops) tuples.
    """
    traffic_drops = {}
    for fields in data:
        try:
            stream_key = (fields[2], fields[3], fields[4], fields[5])
            drop_count = int(fields[10])
            traffic_drops[stream_key] = traffic_drops.get(stream_key, 0) + drop_count
        except (ValueError, IndexError):
            continue
    return sorted(traffic_drops.items(), key=lambda item: item[1], reverse=True)[:top_n]

def apply_styles(worksheet):
    """
    Applies bold font to headers and adds borders to all cells in the worksheet.
    """
    # Define styles
    bold_font = Font(bold=True)
    thin_border = Border(left=Side(style='thin'), 
                         right=Side(style='thin'), 
                         top=Side(style='thin'), 
                         bottom=Side(style='thin'))

    # Apply bold font to headers
    for cell in worksheet[1]:
        cell.font = bold_font

    # Apply border to all cells
    for row in worksheet.iter_rows():
        for cell in row:
            cell.border = thin_border

def create_excel_report(all_data, src_ip_data, dst_ip_data, src_port_data, dst_port_data, traffic_data, output_filename):
    """
    Combines all data into a single Excel workbook with multiple sheets.
    """
    print(f"Creating an Excel workbook with multiple sheets: '{output_filename}'...")
    try:
        # Create a new workbook
        workbook = openpyxl.Workbook()

        # Sheet 1: Main Data Table
        ws1 = workbook.active
        ws1.title = "Main Data"
        headers_main = ["Time", "IP Type", "SRC IP", "SRC Port", "DST IP", "DST Port", "Protocol", "Extra 1", "Extra 2", "Extra 3", "Drop"]
        ws1.append(headers_main)
        for row in all_data:
            ws1.append(row)
        apply_styles(ws1)

        # Sheet 2: Top 10 Traffic Streams
        ws6 = workbook.create_sheet(title="Top 10 Traffic Streams", index=1)
        headers_traffic = ["SRC IP", "SRC Port", "DST IP", "DST Port", "Total Drops"]
        ws6.append(headers_traffic)
        for stream, drops in traffic_data:
            ws6.append(list(stream) + [drops])
        apply_styles(ws6)

        # Sheet 3: Top 10 Source IP Drops
        ws2 = workbook.create_sheet(title="Top 10 SRC IP Drops")
        headers_src_ip = ["SRC IP", "Total Drops"]
        ws2.append(headers_src_ip)
        for row in src_ip_data:
            ws2.append(row)
        apply_styles(ws2)

        # Sheet 4: Top 10 Destination IP Drops
        ws3 = workbook.create_sheet(title="Top 10 DST IP Drops")
        headers_dst_ip = ["DST IP", "Total Drops"]
        ws3.append(headers_dst_ip)
        for row in dst_ip_data:
            ws3.append(row)
        apply_styles(ws3)

        # Sheet 5: Top 10 Source Port Drops
        ws4 = workbook.create_sheet(title="Top 10 SRC Port Drops")
        headers_src_port = ["SRC Port", "Total Drops"]
        ws4.append(headers_src_port)
        for row in src_port_data:
            ws4.append(row)
        apply_styles(ws4)

        # Sheet 6: Top 10 Destination Port Drops
        ws5 = workbook.create_sheet(title="Top 10 DST Port Drops")
        headers_dst_port = ["DST Port", "Total Drops"]
        ws5.append(headers_dst_port)
        for row in dst_port_data:
            ws5.append(row)
        apply_styles(ws5)

        # Save the workbook
        workbook.save(output_filename)
        
        print(f"Successfully created Excel workbook: '{output_filename}'.")

    except Exception as e:
        print(f"Error creating Excel workbook: {e}")

def print_top_report(title, headers, data):
    """
    Prints a formatted table to the console.
    """
    print(f"\n--- {title} ---")
    header_str = " | ".join(headers)
    print(header_str)
    print("-" * len(header_str))
    for row in data:
        row_str = " | ".join(map(str, row))
        print(row_str)

if __name__ == "__main__":
    base_file_pattern = "convis."
    output_xlsx_file = "Convis_Top_Ten.xlsx"
    
    all_data = get_all_data_from_files(base_file_pattern)

    if all_data:
        top_src_ips = get_top_src_ip_drops(all_data)
        top_dst_ips = get_top_dst_ip_drops(all_data)
        top_src_ports = get_top_src_port_drops(all_data)
        top_dst_ports = get_top_dst_port_drops(all_data)
        top_traffic = get_top_traffic_drops(all_data)
        
        create_excel_report(all_data, top_src_ips, top_dst_ips, top_src_ports, top_dst_ports, top_traffic, output_xlsx_file)
        
        # Print reports to console
        print_top_report("Top 10 Traffic Streams", ["SRC IP", "SRC Port", "DST IP", "DST Port", "Total Drops"], [(f"{stream[0]}", f"{stream[1]}", f"{stream[2]}", f"{stream[3]}", drops) for stream, drops in top_traffic])
        print_top_report("Top 10 SRC IP Drops", ["SRC IP", "Total Drops"], top_src_ips)
        print_top_report("Top 10 DST IP Drops", ["DST IP", "Total Drops"], top_dst_ips)
        print_top_report("Top 10 SRC Port Drops", ["SRC Port", "Total Drops"], top_src_ports)
        print_top_report("Top 10 DST Port Drops", ["DST Port", "Total Drops"], top_dst_ports)
    else:
        print("No valid data found to process.")