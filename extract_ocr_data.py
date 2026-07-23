import csv
import os
import json

# Column order matching Final.csv
columns = ["Name", "ER No", "State", "District", "Taluka", "Address", "Mobile No", "Email ID", "Bar Council Name", "Bar Association Name", "Practice Area", "Place of Practice", "Source File Name"]

output_dir = "/Users/ankit/Desktop/Bar Council"

# Load records from external JSON file (stored outside repository to protect PII)
json_path = os.path.join(output_dir, "ocr_records.json")
if not os.path.exists(json_path):
    raise FileNotFoundError(f"OCR records JSON not found at: {json_path}. Please place the ocr_records.json file there.")

with open(json_path, "r", encoding="utf-8") as f:
    ocr_data = json.load(f)

meghalaya_records = ocr_data.get("meghalaya_records", [])
maharashtra_records = ocr_data.get("maharashtra_records", [])

all_records = meghalaya_records + maharashtra_records
print(f"Meghalaya records: {len(meghalaya_records)}")
print(f"Maharashtra & Goa records: {len(maharashtra_records)}")
print(f"Total new records: {len(all_records)}")

# Write to CSV
output_path = os.path.join(output_dir, "extracted_meghalaya_maharashtra.csv")
with open(output_path, 'w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=columns)
    writer.writeheader()
    writer.writerows(all_records)

print(f"Written to: {output_path}")