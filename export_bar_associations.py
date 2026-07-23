import os
import re
import pandas as pd
import fitz

dir_path = "/Users/ankit/Desktop/Bar Council/Bar Associations  Lawyer Data"
output_dir = "/Users/ankit/Desktop/Bar Council/Raw Association  record CSV"
os.makedirs(output_dir, exist_ok=True)

# Target Columns
TARGET_COLUMNS = [
    'Lawyer Name', 'Role / Designation', 'Mobile Number', 'Phone Number',
    'Email Address', 'Office Address', 'Home Address', 'City', 'State',
    'Membership Number', 'Enrollment Number', 'Court Name', 'Bar Association Name',
    'Source Page Title'
]

# Column Synonyms
SYNONYMS = {
    'Lawyer Name': ['lawyer name', 'advocate name', 'name', 'member name', 'membername', 'lawyername', 'name of advocate', 'name of applicant', 'applicant name', 'applicant_name', 'name of advocate/candidate', 'full name', 'advocate_name'],
    'Role / Designation': ['role', 'designation', 'role / designation', 'roledesignation', 'membertype', 'role/mobile', 'category', 'status', 'role/designation', 'designation/role'],
    'Mobile Number': ['mobile', 'mobile no', 'mobile no.', 'mobile number', 'mobilenumber', 'contact number', 'contact no', 'cleanmobile', 'phone', 'contact_number'],
    'Phone Number': ['phone', 'phone number', 'phonenumber', 'telephone number', 'tel. (o) / mobile', 'phone/mobile', 'telephone_number', 'telephone_no'],
    'Email Address': ['email', 'email id', 'email address', 'emailaddress', 'cleanemail', 'e-mail', 'whatsapp', 'email_address', 'email_id'],
    'Office Address': ['address', 'office address', 'officeaddress', 'local address', 'localaddress', 'chamber number / designation', 'chamber address', 'office_address', 'local_address'],
    'Home Address': ['home address', 'homeaddress', 'residence address', 'residenceaddress', 'address (r)', 'residence_address', 'home_address'],
    'City': ['city', 'district', 'practice_city', 'practice city', 'city/district', 'district/city'],
    'State': ['state'],
    'Membership Number': ['membership number', 'membershipnumber', 'member no', 'bar id', 'member code', 'm.no.', 'ledger', 'bam number', 'membership_number', 'member_no'],
    'Enrollment Number': ['enrollment number', 'enrollmentnumber', 'registration no', 'registration number', 'bar council no.', 'sanad no', 'aor no.', 'license', 'enrollment_no', 'registration_no', 'bar regn. no.', 'license_number'],
    'Court Name': ['court name', 'courtname', 'court address', 'tribunalname', 'court_name'],
    'Bar Association Name': ['bar association name', 'barassociationname', 'association name', 'barassociation', 'associationname', 'bar_association_name', 'association_name'],
    'Source Page Title': ['source page title', 'sourcepagetitle', 'source page', 'sourcepage', 'source_title', 'source_page_title']
}

def clean_value(val):
    if pd.isna(val):
        return "NA"
    s = str(val).strip()
    if s.lower() in ["", "nan", "na", "n/a", "null", "none", "–", "-"]:
        return "NA"
    # Remove trailing .0 from phone numbers or numbers
    if s.endswith('.0'):
        s = s[:-2]
    return s

def clean_lawyer_name(name_str):
    name_str = clean_value(name_str)
    if name_str == "NA":
        return "NA"
    # Capitalize parts
    parts = [p.strip().title() for p in name_str.split() if p.strip()]
    return " ".join(parts)

# Exclude duplicate files or sheet names
EXCLUDED_FILES = ['Trichur_Bar_Association.xlsx'] # keep the clean version
EXCLUDED_SHEETS = ['Source Mapping']

records = []

# 1. Parse all Excel files
excel_files = sorted([f for f in os.listdir(dir_path) if f.endswith(('.xlsx', '.xls', '.xlsm'))])
for f in excel_files:
    if f.startswith('.') or f.startswith('~$') or f in EXCLUDED_FILES:
        continue
    filepath = os.path.join(dir_path, f)
    try:
        xl = pd.ExcelFile(filepath)
        for sheet in xl.sheet_names:
            if sheet in EXCLUDED_SHEETS:
                continue
            df = pd.read_excel(filepath, sheet_name=sheet)
            
            # Map columns
            mapped_cols = {}
            for col in df.columns:
                col_clean = str(col).strip().lower()
                for target, syns in SYNONYMS.items():
                    if col_clean in syns:
                        mapped_cols[target] = col
                        break
            
            # Fallback if name not explicitly mapped
            if 'Lawyer Name' not in mapped_cols:
                for col in df.columns:
                    if 'name' in str(col).lower():
                        mapped_cols['Lawyer Name'] = col
                        break
            
            if 'Lawyer Name' not in mapped_cols:
                continue
                
            for idx, row in df.iterrows():
                name_val = row[mapped_cols['Lawyer Name']]
                if pd.isna(name_val) or str(name_val).strip() == "" or str(name_val).lower() == 'nan':
                    continue
                name_clean = clean_lawyer_name(name_val)
                if name_clean in ["NA", "", "Lawyer Name", "Name Of Advocate", "Advocate Name", "Member Name", "Name"]:
                    continue
                
                rec = {}
                for target in TARGET_COLUMNS:
                    if target in mapped_cols:
                        rec[target] = clean_value(row[mapped_cols[target]])
                    else:
                        rec[target] = "NA"
                
                rec['Lawyer Name'] = name_clean
                
                # Defaults
                if rec['Bar Association Name'] == "NA":
                    rec['Bar Association Name'] = f.replace('_', ' ').replace('.xlsx', '').replace('.xlsm', '')
                
                records.append(rec)
    except Exception as e:
        print(f"Error parsing Excel file {f}: {e}")

# 2. Parse MANGALURU_TALUK.pdf
try:
    pdf_path = os.path.join(dir_path, "MANGALURU_TALUK.pdf")
    doc = fitz.open(pdf_path)
    er_pattern = re.compile(r'^[a-zA-Z]{3,4}/\d+[-A-Za-z]*/\d{2,4}$', re.IGNORECASE)
    karnataka_count = 0
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if er_pattern.match(line):
                if i - 1 >= 0:
                    name = clean_lawyer_name(lines[i-1])
                    er_no = clean_value(line)
                    addr_parts = []
                    k = i + 1
                    while k < len(lines):
                        next_l = lines[k]
                        if er_pattern.match(next_l) or (next_l.isdigit() and int(next_l) < 50000):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    address = clean_value(' '.join(addr_parts))
                    records.append({
                        'Lawyer Name': name,
                        'Role / Designation': 'NA',
                        'Mobile Number': 'NA',
                        'Phone Number': 'NA',
                        'Email Address': 'NA',
                        'Office Address': address,
                        'Home Address': 'NA',
                        'City': 'Mangalore',
                        'State': 'Karnataka',
                        'Membership Number': 'NA',
                        'Enrollment Number': er_no,
                        'Court Name': 'Mangalore District Court',
                        'Bar Association Name': 'Mangalore Bar Association',
                        'Source Page Title': 'Karnataka State Bar Council Voter List 2026 - Mangaluru Taluk'
                    })
                    karnataka_count += 1
                    i = k
                else:
                    i += 1
            else:
                i += 1
    print(f"Karnataka PDF records parsed: {karnataka_count}")
except Exception as e:
    print(f"Error parsing Mangaluru PDF: {e}")

# 3. Parse Delhi Sales Tax PDF
try:
    pdf_path = os.path.join(dir_path, "Delhi Sales Tax Bar Assocation directory.pdf")
    doc = fitz.open(pdf_path)
    delhi_count = 0
    for p_num in range(22, 241):
        text = doc[p_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        m_indices = [idx for idx, l in enumerate(lines) if "M.No. :" in l]
        for j, m_idx in enumerate(m_indices):
            name = clean_lawyer_name(lines[m_idx - 1])
            m_no = clean_value(lines[m_idx].replace("M.No. :", "").strip())
            start_line = m_idx + 1
            end_line = m_indices[j+1] if j + 1 < len(m_indices) else len(lines)
            block_lines = lines[start_line:end_line]
            enrollment_no = "NA"
            office_address = "NA"
            home_address = "NA"
            mobile_no = "NA"
            phone_no = "NA"
            email = "NA"
            k = 0
            while k < len(block_lines):
                l = block_lines[k]
                if "Enrolment No." in l:
                    if k + 1 < len(block_lines):
                        enrollment_no = clean_value(block_lines[k+1])
                        k += 2
                    else:
                        k += 1
                elif "Address (O)" in l:
                    addr_parts = []
                    k += 1
                    while k < len(block_lines):
                        next_l = block_lines[k]
                        if any(header in next_l for header in ["Tel. (O) / Mobile", "Address (R)", "Tel. (R)", "E-mail"]):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    office_address = clean_value(" ".join(addr_parts))
                elif "Tel. (O) / Mobile" in l:
                    if k + 1 < len(block_lines):
                        mobile_no = clean_value(block_lines[k+1])
                        k += 2
                    else:
                        k += 1
                elif "Address (R)" in l:
                    addr_parts = []
                    k += 1
                    while k < len(block_lines):
                        next_l = block_lines[k]
                        if any(header in next_l for header in ["Tel. (R)", "E-mail"]):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    home_address = clean_value(" ".join(addr_parts))
                elif "Tel. (R)" in l:
                    if k + 1 < len(block_lines):
                        phone_no = clean_value(block_lines[k+1])
                        k += 2
                    else:
                        k += 1
                elif "E-mail" in l:
                    if k + 1 < len(block_lines):
                        email = clean_value(block_lines[k+1])
                        k += 2
                    else:
                        k += 1
                else:
                    k += 1
            records.append({
                'Lawyer Name': name,
                'Role / Designation': 'NA',
                'Mobile Number': mobile_no,
                'Phone Number': phone_no,
                'Email Address': email,
                'Office Address': office_address,
                'Home Address': home_address,
                'City': 'Delhi',
                'State': 'Delhi',
                'Membership Number': m_no,
                'Enrollment Number': enrollment_no,
                'Court Name': 'Delhi Sales Tax Bar',
                'Bar Association Name': 'Delhi Sales Tax Bar Association',
                'Source Page Title': f"Delhi Sales Tax Bar Association Directory Page {p_num}"
            })
            delhi_count += 1
    print(f"Delhi PDF records parsed: {delhi_count}")
except Exception as e:
    print(f"Error parsing Delhi PDF: {e}")

print(f"Total merged raw records: {len(records)}")

df_final = pd.DataFrame(records, columns=TARGET_COLUMNS)

# Standardize values: Replace any empty or nan strings with NA
for col in df_final.columns:
    df_final[col] = df_final[col].apply(clean_value)

df_final_dedup = df_final.drop_duplicates()
print(f"Total merged records after dropping duplicates on all columns: {len(df_final_dedup)}")

# Save to Merged_Bar_Association_Lawyers.csv
output_file = os.path.join(output_dir, "Merged_Bar_Association_Lawyers.csv")
df_final_dedup.to_csv(output_file, index=False)
print(f"Saved merged lawyer records to {output_file}")
