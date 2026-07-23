import os
import pandas as pd

output_csv = "/Users/ankit/Desktop/Bar Council/merged_panel_lawyers.csv"

if not os.path.exists(output_csv):
    print(f"Error: Merged file not found at {output_csv}")
    exit(1)

print("=" * 60)
print("Loading merged CSV...")
df = pd.read_csv(output_csv)
print(f"File loaded successfully. Shape: {df.shape}")
print("=" * 60)

# Check columns
expected_cols = ["Name", "Enrollment No", "Mobile No", "Email ID", "Role", "Experience", "State", "Address", "Panel Name", "Organisation", "Court Name", "Source File"]
print("\nChecking columns and non-null values:")
for col in expected_cols:
    non_null = df[col].notna().sum()
    pct = (non_null / len(df)) * 100
    print(f"  {col:<15}: {non_null:>6} non-null ({pct:.1f}%)")

# Group by Panel Name
print("\n" + "=" * 60)
print("Record count by Panel Name:")
print("=" * 60)
print(df["Panel Name"].fillna("[BLANK]").value_counts().to_string())

# Group by Source File
print("\n" + "=" * 60)
print("Record count by Source File:")
print("=" * 60)
print(df["Source File"].value_counts().to_string())

# Print samples for each source file
print("\n" + "=" * 60)
print("Sample records from each panel:")
print("=" * 60)
panels = df["Panel Name"].fillna("[BLANK]").unique()
for p in sorted(panels):
    print(f"\n--- Panel: {p} ---")
    sub_df = df[df["Panel Name"].fillna("[BLANK]") == p].head(2)
    for idx, row in sub_df.iterrows():
        print(f"  Record {idx}:")
        print(f"    Name        : {row['Name']}")
        print(f"    Enrollment  : {row['Enrollment No']}")
        print(f"    Mobile      : {row['Mobile No']}")
        print(f"    Email       : {row['Email ID']}")
        print(f"    Role        : {row['Role']}")
        print(f"    Experience  : {row['Experience']}")
        print(f"    State       : {row['State']}")
        print(f"    Address     : {row['Address']}")
        print(f"    Organisation: {row['Organisation']}")
        print(f"    Court Name  : {row['Court Name']}")
        print(f"    Source File : {row['Source File']}")
