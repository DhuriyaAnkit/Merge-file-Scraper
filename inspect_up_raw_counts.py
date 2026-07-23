import os
from export_raw_records import process_single_file, EXCLUDED_FILES

workspace_dir = "/Users/ankit/Desktop/Bar Council"
up_voters_dir = os.path.join(workspace_dir, "UP", "Voters List")

print("Processing files inside UP/Voters List...")
total_up = 0
for f in sorted(os.listdir(up_voters_dir)):
    if f.startswith('.') or f.startswith('~$') or f in EXCLUDED_FILES:
        continue
    ext = os.path.splitext(f)[1].lower()
    if ext in ['.xlsx', '.xls', '.csv', '.pdf']:
        filepath = os.path.join(up_voters_dir, f)
        rel_path, records = process_single_file(filepath)
        print(f"  {f}: {len(records)} records")
        total_up += len(records)

print(f"\nTotal UP records parsed: {total_up}")
