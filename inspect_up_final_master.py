import pandas as pd

path = "/Users/ankit/Desktop/Bar Council/Final_Advocates_Master.xlsx"
try:
    xl = pd.ExcelFile(path)
    print("Sheets in Master:", xl.sheet_names)
    for sheet in xl.sheet_names:
        if 'Uttar' in sheet or 'UP' in sheet:
            df = pd.read_excel(path, sheet_name=sheet)
            print(f"Sheet: {sheet}, Shape: {df.shape}")
except Exception as e:
    print("Error:", e)
