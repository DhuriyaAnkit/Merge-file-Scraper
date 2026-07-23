import os
import pandas as pd
import re
import glob

directory = "/Users/ankit/Desktop/Bar Council/Panel lawer"
output_csv = "/Users/ankit/Desktop/Bar Council/merged_panel_lawyers.csv"

# Combined lists to store data
all_records = []

# Helper Regex Patterns
email_pattern = re.compile(r'\b[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+\b')
phone_pattern = re.compile(r'\b\d{10}\b|\b\d{5}\s*\d{5}\b')
enroll_pattern = re.compile(r'\b[A-Za-z]{1,4}\s*[-/]\s*\d+(?:-[A-Za-z]+|[A-Za-z])?\s*[-/]\s*(?:\d{4}|\d{2})\b')

# Normalize state names to standard Indian states
state_mapping = {
    "DELHI": "Delhi", "NEW DELHI": "Delhi", "UP": "Uttar Pradesh", "UTTAR PRADESH": "Uttar Pradesh",
    "WEST BENGAL": "West Bengal", "RAJASTHAN": "Rajasthan", "TAMIL NADU": "Tamil Nadu",
    "TELANGANA": "Telangana", "KARNATAKA": "Karnataka", "MAHARASHTRA": "Maharashtra",
    "ANDHRA PRADESH": "Andhra Pradesh", "ARUNACHAL PRADESH": "Arunachal Pradesh",
    "ASSAM": "Assam", "BIHAR": "Bihar", "CHANDIGARH": "Chandigarh", "GOA": "Goa",
    "GUJARAT": "Gujarat", "HARYANA": "Haryana", "HIMACHAL PRADESH": "Himachal Pradesh",
    "JAMMU & KASHMIR": "Jammu & Kashmir", "JHARKHAND": "Jharkhand", "MADHYA PRADESH": "Madhya Pradesh",
    "MEGHALAYA": "Meghalaya", "NAGALAND": "Nagaland", "SIKKIM": "Sikkim", "UTTARAKHAND": "Uttarakhand"
}

def clean_state(state_val):
    if pd.isna(state_val):
        return ""
    state_str = str(state_val).strip().upper()
    # Simple matching
    for key, normalized in state_mapping.items():
        if key in state_str:
            return normalized
    return str(state_val).strip()

def clean_name(name_val):
    if pd.isna(name_val):
        return ""
    name_str = str(name_val).strip()
    # Replace newlines with spaces
    name_str = name_str.replace("\n", " ").replace("\r", " ")
    # Split by common delimiters of notes or roles
    name_str = re.split(r'\b(ENROLMENT\s*NO|ENRL\s*NO|ENROL\s*NO|ADVOCATE|SENIOR|JUNIOR|STANDING|COUNSEL|GOVERNMENT|PLEADER|PANEL|REMOVED|DELETED|VACANT)\b', name_str, flags=re.IGNORECASE)[0]
    # Remove professional titles
    name_str = re.sub(r'\b(MR|MRS|MS|DR|ADV|ADVOCATE|SHRI|SMT|S/SHRI|M/S|S-SHRI)\.?\b', '', name_str, flags=re.IGNORECASE)
    # Remove remaining enrollment numbers
    name_str = enroll_pattern.sub('', name_str)
    # Remove numbers like "1. ", "243. "
    name_str = re.sub(r'^\s*\d+[\s\.\)-]*', '', name_str)
    # Clean up spaces/punctuation
    name_str = name_str.strip(" ,.\n\t\xa0-\"'/()")
    name_str = re.sub(r'\s+', ' ', name_str)
    # Ignore names that look like headers or placeholders
    if name_str.upper() in ["NAME", "NAME OF ADVOCATE", "ADVOCATE NAME", "NAME/FIRM", ""]:
        return ""
    return name_str

def extract_emails(text):
    if not isinstance(text, str):
        return ""
    emails = email_pattern.findall(text)
    return ", ".join(sorted(list(set([e.lower().strip() for e in emails]))))

def extract_phones(text):
    if not isinstance(text, str):
        return ""
    phones = phone_pattern.findall(text)
    # Standardize spaces in 5+5 numbers
    cleaned = []
    for p in phones:
        c = p.replace(" ", "").strip()
        if len(c) == 10:
            cleaned.append(c)
    return ", ".join(sorted(list(set(cleaned))))

def extract_enrollment(text):
    if not isinstance(text, str):
        return ""
    match = enroll_pattern.search(text)
    if match:
        return match.group(0).strip().upper()
    return ""

def clean_address(address_val):
    if pd.isna(address_val):
        return ""
    addr_str = str(address_val).strip()
    addr_str = addr_str.replace("\n", " ").replace("\r", " ")
    addr_str = re.sub(r'\s+', ' ', addr_str)
    addr_str = addr_str.strip(" ,;\xa0-")
    return addr_str

# File processing helper
def append_row(name, enroll_no, mobile, email, role, experience, state, address, panel, org, court, source):
    cleaned_name = clean_name(name)
    if not cleaned_name:
        return
    
    # Clean and extract fields
    email_clean = extract_emails(email) if email else ""
    if not email_clean and isinstance(address, str):
        email_clean = extract_emails(address)
        
    mobile_clean = extract_phones(mobile) if mobile else ""
    if not mobile_clean and isinstance(address, str):
        mobile_clean = extract_phones(address)
        
    enroll_clean = extract_enrollment(enroll_no) if enroll_no else ""
    if not enroll_clean:
        if isinstance(name, str):
            enroll_clean = extract_enrollment(name)
        if not enroll_clean and isinstance(address, str):
            enroll_clean = extract_enrollment(address)
            
    # Clean address
    addr_clean = clean_address(address)
    # Remove emails/phones/enrollments from address to keep it clean
    if addr_clean:
        if email_clean:
            for e in email_clean.split(", "):
                addr_clean = addr_clean.replace(e, "")
        if mobile_clean:
            for p in mobile_clean.split(", "):
                addr_clean = addr_clean.replace(p, "")
        if enroll_clean:
            addr_clean = addr_clean.replace(enroll_clean, "")
        addr_clean = re.sub(r'\b(MOB|MOBILE|EMAIL|PH|PHONE|TEL|CONTACT|ENROL|ENRL)\b.*$', '', addr_clean, flags=re.IGNORECASE)
        addr_clean = clean_address(addr_clean)
        
    role_str = str(role).strip() if pd.notna(role) else ""
    exp_str = str(experience).strip() if pd.notna(experience) else ""
    state_str = clean_state(state) if pd.notna(state) else ""
    org_str = str(org).strip() if pd.notna(org) else ""
    court_str = str(court).strip() if pd.notna(court) else ""
    panel_str = str(panel).strip() if pd.notna(panel) else ""
    
    all_records.append({
        "Name": cleaned_name,
        "Enrollment No": enroll_clean,
        "Mobile No": mobile_clean,
        "Email ID": email_clean,
        "Role": role_str,
        "Experience": exp_str,
        "State": state_str,
        "Address": addr_clean,
        "Panel Name": panel_str,
        "Organisation": org_str,
        "Court Name": court_str,
        "Source File": source
    })

# 1. 05_HC_master_records.xlsx
print("Processing 05_HC_master_records.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "05_HC_master_records.xlsx"), sheet_name="Master_Records")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name / Officer(s)"),
            enroll_no=r.get("Enrollment No"),
            mobile=r.get("Contact Number(s)"),
            email=r.get("Email(s)"),
            role=r.get("Designation / Role / Category"),
            experience=None,
            state=clean_state(r.get("Court Name")), # Map state from Court Name
            address=r.get("Address / Contact Details"),
            panel="High Court Panel",
            org="",
            court=r.get("Court Name"),
            source="05_HC_master_records.xlsx"
        )
except Exception as e:
    print(f"Error processing 05_HC_master_records.xlsx: {e}")

# 2. 06_States_master_records.xlsx
print("Processing 06_States_master_records.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "06_States_master_records.xlsx"), sheet_name="Master_Records")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name / Officer(s)"),
            enroll_no=r.get("Enrollment / Ref No"),
            mobile=r.get("Contact Number(s)"),
            email=r.get("Email(s)"),
            role=r.get("Designation / Role"),
            experience=None,
            state=r.get("State Name"),
            address=r.get("Address / Contact Details"),
            panel="State Panel",
            org=r.get("Subject / Organization / Section"),
            court=r.get("Court / Bench / Office"),
            source="06_States_master_records.xlsx"
        )
except Exception as e:
    print(f"Error processing 06_States_master_records.xlsx: {e}")

# 3. Education_Extracted.xlsx
print("Processing Education_Extracted.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Education_Extracted.xlsx"), sheet_name="Extracted Data")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name/Firm"),
            enroll_no=r.get("Enrol No"),
            mobile=r.get("Phone"),
            email=r.get("Email"),
            role="",
            experience=None,
            state="",
            address=r.get("Address"),
            panel="",  # BLANK as requested!
            org=r.get("Organization"),
            court="",
            source="Education_Extracted.xlsx"
        )
except Exception as e:
    print(f"Error processing Education_Extracted.xlsx: {e}")

# 4. Enforce_Extracted.xlsx
print("Processing Enforce_Extracted.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Enforce_Extracted.xlsx"), sheet_name="Extracted Data")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name/Firm"),
            enroll_no=r.get("Enrol No"),
            mobile=r.get("Phone"),
            email=r.get("Email"),
            role="",
            experience=None,
            state="",
            address=r.get("Address"),
            panel="Enforce Extracted Panel",
            org=r.get("Organization"),
            court="",
            source="Enforce_Extracted.xlsx"
        )
except Exception as e:
    print(f"Error processing Enforce_Extracted.xlsx: {e}")

# 5. Insurance_Lawyers_Master_updated.xlsx
print("Processing Insurance_Lawyers_Master_updated.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Insurance_Lawyers_Master_updated.xlsx"), sheet_name="Master_Insurance_Lawyers")
    for _, r in df.iterrows():
        addr = ""
        addresses = [r.get("Office_Address"), r.get("Chamber_Address"), r.get("Residence_Address")]
        addr = " | ".join([str(a) for a in addresses if pd.notna(a)])
        append_row(
            name=r.get("Lawyer_or_Firm_Name"),
            enroll_no=r.get("Enrollment_No"),
            mobile=r.get("Mobile_Numbers") if pd.notna(r.get("Mobile_Numbers")) else r.get("Phone_Numbers"),
            email=r.get("Email_Addresses"),
            role=r.get("Role_or_Designation"),
            experience=None,
            state="",
            address=addr,
            panel="Insurance Lawyers Master Panel",
            org=r.get("Insurance_Company"),
            court="",
            source="Insurance_Lawyers_Master_updated.xlsx"
        )
except Exception as e:
    print(f"Error processing Insurance_Lawyers_Master_updated.xlsx: {e}")

# 6. Legal Aid.xlsx
print("Processing Legal Aid.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Legal Aid.xlsx"), sheet_name="All Panel Lawyers")
    for _, r in df.iterrows():
        name = r.get("Name") if pd.notna(r.get("Name")) else r.get("Name_2")
        enroll = r.get("Bar Enrollment No") if pd.notna(r.get("Bar Enrollment No")) else r.get("Bar Enrollment No_2")
        mobile = r.get("Mobile Number") if pd.notna(r.get("Mobile Number")) else (r.get("Mobile Number_2") if pd.notna(r.get("Mobile Number_2")) else r.get("Phone"))
        email = r.get("Email")
        role = r.get("Category") if pd.notna(r.get("Category")) else r.get("Category_2")
        exp = r.get("Experience") if pd.notna(r.get("Experience")) else r.get("Experience_2")
        state = r.get("State")
        address = r.get("Address")
        append_row(
            name=name,
            enroll_no=enroll,
            mobile=mobile,
            email=email,
            role=role,
            experience=exp,
            state=state,
            address=address,
            panel="Legal Aid Panel",
            org="",
            court="",
            source="Legal Aid.xlsx"
        )
except Exception as e:
    print(f"Error processing Legal Aid.xlsx: {e}")

# 7. Local_Extracted.xlsx
print("Processing Local_Extracted.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Local_Extracted.xlsx"), sheet_name="Extracted Data")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name/Firm"),
            enroll_no=r.get("Enrol No"),
            mobile=r.get("Phone"),
            email=r.get("Email"),
            role="",
            experience=None,
            state="",
            address=r.get("Address"),
            panel="Local Extracted Panel",
            org=r.get("Organization"),
            court="",
            source="Local_Extracted.xlsx"
        )
except Exception as e:
    print(f"Error processing Local_Extracted.xlsx: {e}")

# 8. Master_Bank_Lawyers_Combined_with_PNB.xlsx
print("Processing Master_Bank_Lawyers_Combined_with_PNB.xlsx...")
try:
    # Read the sheet
    df = pd.read_excel(os.path.join(directory, "Master_Bank_Lawyers_Combined_with_PNB.xlsx"), sheet_name="Master_Bank_Lawyers")
    
    # We will search the original columns for any text that matches enrollment numbers row-by-row
    original_cols = [c for c in df.columns if "Original |" in c]
    
    for _, r in df.iterrows():
        # Try to find enrollment number in all cells of this row
        enroll_val = ""
        for col in original_cols:
            val = r.get(col)
            if pd.notna(val) and isinstance(val, str):
                m = enroll_pattern.search(val)
                if m:
                    enroll_val = m.group(0)
                    break
        
        # Fallback to checking other fields
        name_val = r.get("Common | Name")
        if not enroll_val and isinstance(name_val, str):
            m = enroll_pattern.search(name_val)
            if m:
                enroll_val = m.group(0)
                
        append_row(
            name=name_val,
            enroll_no=enroll_val,
            mobile=r.get("Common | Contact Numbers"),
            email=r.get("Common | Emails"),
            role=r.get("Common | Role / Designation"),
            experience=None,
            state=r.get("Common | Location / Jurisdiction"),
            address=r.get("Common | Address"),
            panel="Master Bank Lawyers Combined Panel",
            org=r.get("Bank"),
            court=r.get("Original | NCLT Centre") if pd.notna(r.get("Original | NCLT Centre")) else "",
            source="Master_Bank_Lawyers_Combined_with_PNB.xlsx"
        )
except Exception as e:
    print(f"Error processing Master_Bank_Lawyers_Combined_with_PNB.xlsx: {e}")

# 9. PSUs_Extracted_V3.xlsx
print("Processing PSUs_Extracted_V3.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "PSUs_Extracted_V3.xlsx"), sheet_name="Sheet1")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name/Firm"),
            enroll_no=r.get("Enrol No"),
            mobile=r.get("Phone"),
            email=r.get("Email"),
            role="",
            experience=None,
            state="",
            address=r.get("Address"),
            panel="PSUs Extracted Panel",
            org=r.get("Organization"),
            court="",
            source="PSUs_Extracted_V3.xlsx"
        )
except Exception as e:
    print(f"Error processing PSUs_Extracted_V3.xlsx: {e}")

# 10. Panel_Lawyers_Updated_Verified_FINAL_v10.xlsx
print("Processing Panel_Lawyers_Updated_Verified_FINAL_v10.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Panel_Lawyers_Updated_Verified_FINAL_v10.xlsx"), sheet_name="All Panel Lawyers Combined")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name"),
            enroll_no=r.get("Bar Enrollment No"),
            mobile=r.get("Mobile Number"),
            email=r.get("Email"),
            role=r.get("Category"),
            experience=r.get("Experience"),
            state=r.get("State"),
            address=r.get("Address"),
            panel="Panel Lawyers Updated Verified Panel",
            org=r.get("Authority"),
            court=r.get("Authority / Court"),
            source="Panel_Lawyers_Updated_Verified_FINAL_v10.xlsx"
        )
except Exception as e:
    print(f"Error processing Panel_Lawyers_Updated_Verified_FINAL_v10.xlsx: {e}")

# 11. Private_Extracted.xlsx
print("Processing Private_Extracted.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Private_Extracted.xlsx"), sheet_name="Extracted Data")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name/Firm"),
            enroll_no=r.get("Enrol No"),
            mobile=r.get("Phone"),
            email=r.get("Email"),
            role="",
            experience=None,
            state="",
            address=r.get("Address"),
            panel="Private Extracted Panel",
            org=r.get("Organization"),
            court="",
            source="Private_Extracted.xlsx"
        )
except Exception as e:
    print(f"Error processing Private_Extracted.xlsx: {e}")

# 12. SC.xlsx
print("Processing SC.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "SC.xlsx"), sheet_name="Master_Records")
    for _, r in df.iterrows():
        append_row(
            name=r.get("Name / Officer(s)"),
            enroll_no=r.get("Enrollment No"),
            mobile=r.get("Contact Number(s)"),
            email=r.get("Email(s)"),
            role=r.get("Designation / Role"),
            experience=None,
            state=r.get("State / Jurisdiction"),
            address=r.get("Address / Contact Details"),
            panel="Supreme Court Panel",
            org=r.get("Panel Name"),
            court="Supreme Court of India",
            source="SC.xlsx"
        )
except Exception as e:
    print(f"Error processing SC.xlsx: {e}")

# 13. Statutory_Merged_Panel.xlsx
print("Processing Statutory_Merged_Panel.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Statutory_Merged_Panel.xlsx"), sheet_name="All_Advocates_Combined", skiprows=2)
    for _, r in df.iterrows():
        append_row(
            name=r.get("Advocate Name"),
            enroll_no=r.get("Enrolment No."),
            mobile=r.get("Mobile") if pd.notna(r.get("Mobile")) else r.get("Phone"),
            email=r.get("Email"),
            role=r.get("Role / Designation"),
            experience=None,
            state=r.get("Location / Bench"),
            address=r.get("Address"),
            panel="Statutory Merged Panel",
            org=r.get("Organisation"),
            court=r.get("Court / Forum"),
            source="Statutory_Merged_Panel.xlsx"
        )
except Exception as e:
    print(f"Error processing Statutory_Merged_Panel.xlsx: {e}")

# 14. Transport.csv
print("Processing Transport.csv...")
try:
    df = pd.read_csv(os.path.join(directory, "Transport.csv"))
    for _, r in df.iterrows():
        append_row(
            name=r.get("Advocate Name"),
            enroll_no="",
            mobile="",
            email="",
            role=r.get("Panel Category"),
            experience=None,
            state="",
            address="",
            panel="Transport Panel",
            org="",
            court=r.get("Forum"),
            source="Transport.csv"
        )
except Exception as e:
    print(f"Error processing Transport.csv: {e}")

# 15. Union-Gov.xlsx
print("Processing Union-Gov.xlsx...")
try:
    df = pd.read_excel(os.path.join(directory, "Union-Gov.xlsx"), sheet_name="Table 1")
    current_court = "Delhi High Court"
    union_records = []
    current_record = None

    for idx, row in df.iterrows():
        row_str = " ".join([str(val) for val in row.values if pd.notna(val)])
        if "HIGHCOURT" in row_str.upper() or "HIGH COURT" in row_str.upper():
            for val in row.values:
                if pd.notna(val) and ("HIGHCOURT" in str(val).upper() or "HIGH COURT" in str(val).upper()):
                    current_court = str(val).strip(" \xa0\n\t")
                    break

        is_new = False
        name_val = ""
        sno = ""

        val1 = row.get('Unnamed: 1')
        val2 = row.get('Unnamed: 2')
        val_counsel = row.get('NOMINATED/STANDING\nCOUNSEL')
        val_org = row.get('ORGANISATION')

        if pd.notna(val1) and (isinstance(val1, int) or str(val1).strip().isdigit()):
            is_new = True
            sno = str(val1).strip()
            if pd.notna(val2):
                name_val = str(val2).strip()
        elif pd.notna(val2) and re.match(r'^\d+\.', str(val2).strip()):
            is_new = True
            name_val = str(val2).strip()
        elif pd.notna(val_counsel) and re.match(r'^\d+\.', str(val_counsel).strip()):
            is_new = True
            name_val = str(val_counsel).strip()
        elif pd.notna(val_org) and str(val_org).strip().isdigit():
            is_new = True
            sno = str(val_org).strip()
            if pd.notna(val_counsel):
                name_val = str(val_counsel).strip()

        if not is_new and pd.notna(val_counsel):
            val_str = str(val_counsel).strip()
            if val_str.startswith("MR. ") or val_str.startswith("MS. ") or val_str.startswith("MRS. "):
                if "ADVOCATE" in val_str.upper() or "PANEL" in val_str.upper() or "COUNSEL" in val_str.upper():
                    is_new = True
                    name_val = val_str

        if is_new:
            cleaned_n = clean_name(name_val)
            if cleaned_n and not any(k in cleaned_n.upper() for k in ["REMOVED", "DELETED", "VACANT", "NAME OF ADVOCATE", "NOMINATED/STANDING"]):
                if current_record:
                    union_records.append(current_record)
                current_record = {
                    "name": name_val,
                    "enroll_no": "",
                    "mobile": "",
                    "email": "",
                    "address": "",
                    "role": "Panel Counsel" if "PANEL" in name_val.upper() else "",
                    "court": current_court,
                    "panel": "Union Government Panel",
                    "org": "Union Government"
                }
                # process cells of this new row
                for col_name, val in row.items():
                    if pd.notna(val):
                        val_s = str(val).strip()
                        emails = email_pattern.findall(val_s)
                        if emails:
                            current_record["email"] = ", ".join(emails)
                        phones = phone_pattern.findall(val_s)
                        if phones:
                            current_record["mobile"] = ", ".join(phones)
                        enr = enroll_pattern.search(val_s)
                        if enr:
                            current_record["enroll_no"] = enr.group(0)
        else:
            if current_record:
                for col_name, val in row.items():
                    if pd.notna(val) and col_name not in ['Unnamed: 1']:
                        val_s = str(val).strip()
                        if not val_s:
                            continue
                        emails = email_pattern.findall(val_s)
                        if emails:
                            existing = current_record["email"]
                            new_emails = [e for e in emails if e not in existing]
                            if new_emails:
                                current_record["email"] = (existing + ", " + ", ".join(new_emails)).strip(", ")
                        phones = phone_pattern.findall(val_s)
                        if phones:
                            existing = current_record["mobile"]
                            new_phones = [p for p in phones if p not in existing]
                            if new_phones:
                                current_record["mobile"] = (existing + ", " + ", ".join(new_phones)).strip(", ")
                        enr = enroll_pattern.search(val_s)
                        if enr and not current_record["enroll_no"]:
                            current_record["enroll_no"] = enr.group(0)
                        
                        if col_name in ['ADDRESS', 'NOMINATED/STANDING\nCOUNSEL', 'CONTACT NOS.'] or 'address' in col_name.lower():
                            clean_val = val_s
                            for e in emails:
                                clean_val = clean_val.replace(e, "")
                            for p in phones:
                                clean_val = clean_val.replace(p, "")
                            if current_record["enroll_no"]:
                                clean_val = clean_val.replace(current_record["enroll_no"], "")
                            clean_val = re.sub(r'\b(MOB|MOBILE|EMAIL|PH|PHONE|TEL|CONTACT|ENROL|ENRL)\b.*$', '', clean_val, flags=re.IGNORECASE)
                            clean_val = clean_val.strip(" ,;\n\t\xa0")
                            if clean_val and len(clean_val) > 3 and clean_val.lower() not in current_record["name"].lower():
                                current_record["address"] = (current_record["address"] + " " + clean_val).strip()

    if current_record:
        union_records.append(current_record)

    for r in union_records:
        append_row(
            name=r["name"],
            enroll_no=r["enroll_no"],
            mobile=r["mobile"],
            email=r["email"],
            role=r["role"],
            experience=None,
            state="Delhi",
            address=r["address"],
            panel="Union Government Panel",
            org=r["org"],
            court=r["court"],
            source="Union-Gov.xlsx"
        )
except Exception as e:
    print(f"Error processing Union-Gov.xlsx: {e}")

# Save all merged records to CSV
print(f"Total merged records: {len(all_records)}")
df_merged = pd.DataFrame(all_records)
df_merged.to_csv(output_csv, index=False)
print(f"Merged CSV successfully saved to: {output_csv}")
