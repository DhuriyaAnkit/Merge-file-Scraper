import os
import re
import pandas as pd
import numpy as np
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io
from concurrent.futures import ProcessPoolExecutor, as_completed

# Standard Columns in order
STANDARD_COLUMNS = [
    'Name', 'ER No', 'State', 'District', 'Taluka', 'Address', 
    'Mobile No', 'Email ID', 'Bar Council Name', 'Bar Association Name', 
    'Practice Area', 'Place of Practice', 'Source File Name'
]

# Column Synonym Mapping
SYNONYMS = {
    'name': 'Name',
    'advocate name': 'Name',
    'lawyer name': 'Name',
    'member name': 'Name',
    'applicant name': 'Name',
    'name of advocate': 'Name',
    'name of applicant': 'Name',
    'name of advocate/candidate': 'Name',
    'advocate_name': 'Name',
    'name\nshriyuths': 'Name',
    'vice chairman name': 'Name',
    'full name': 'Name',
    'applicant_name': 'Name',
    
    'er no': 'ER No',
    'enrollment no': 'ER No',
    'enrollment no.': 'ER No',
    'enrolment number': 'ER No',
    'enrolment no': 'ER No',
    'registration no': 'ER No',
    'enrollno': 'ER No',
    'enroll. no.': 'ER No',
    'enrollment_no': 'ER No',
    'bar regn no': 'ER No',
    'enroll. no': 'ER No',
    
    'state': 'State',
    'state name': 'State',
    
    'district': 'District',
    'district name': 'District',
    'place of practice': 'District',
    'city': 'District',
    'location / city': 'District',
    'district/city': 'District',
    'station': 'District',
    'judgeship': 'District',
    'pp': 'District',
    
    'taluka': 'Taluka',
    'taluk': 'Taluka',
    'tehsil': 'Taluka',
    
    'address': 'Address',
    'office address': 'Address',
    
    'mobile': 'Mobile No',
    'mobile no': 'Mobile No',
    'mobile number': 'Mobile No',
    'mobile no.': 'Mobile No',
    'phone': 'Mobile No',
    'contact number': 'Mobile No',
    'contact no': 'Mobile No',
    'contact no.': 'Mobile No',
    'mobile/phone': 'Mobile No',
    'contact': 'Mobile No',
    
    'email': 'Email ID',
    'email id': 'Email ID',
    'e-mail': 'Email ID',
    
    'bar council': 'Bar Council Name',
    'bar council name': 'Bar Council Name',
    'bar_council': 'Bar Council Name',
    
    'bar association': 'Bar Association Name',
    'bar association name': 'Bar Association Name',
    'bar_association': 'Bar Association Name',
    'name of bar association': 'Bar Association Name',
    
    'practice': 'Practice Area',
    'practice area': 'Practice Area',
    'specialization': 'Practice Area',
    'area of practice': 'Practice Area',
    'designation': 'Practice Area',
    'posts': 'Practice Area',
    'role': 'Practice Area'
}

# Subdirectory State Map
DIR_STATE_MAP = {
    'Andhra Pradesh': 'Andhra Pradesh',
    'TamilNadu': 'Tamil Nadu',
    'ManiPur': 'Manipur',
    'Karnatka': 'Karnataka',
    'Himachal Pradesh': 'Himachal Pradesh',
    'Delhi': 'Delhi',
    'Kerla': 'Kerala',
    'UP': 'Uttar Pradesh',
    'MP': 'Madhya Pradesh',
    'Rajasthan': 'Rajasthan',
    'Assam': 'Assam',
    'Uttarakhand': 'Uttarakhand',
    'Bihar': 'Bihar',
    'Jharkhand': 'Jharkhand',
    ' CHHATTISGARH': 'Chhattisgarh',
    'CHHATTISGARH': 'Chhattisgarh',
    'Meghalaya': 'Meghalaya',
    'Maharastra and Goa': 'Maharashtra',
    'Punjab Hariyana ': 'Punjab',
    'Punjab Hariyana': 'Punjab',
    'Gujarat': 'Gujarat',
    'JK': 'Jammu and Kashmir'
}

# Exclusion rules
EXCLUDED_SHEETS = {
    'karnatka.xlsx': ['Sheet1'],
    'himachal pradesh.xlsx': ['Sheet1'],
    'Tamil nadu merge list.xlsx': ['Bar Associaition ', 'Recognized Advocates Clerk Asso'],
    'MAster sheet.xlsx': ['List of Office Staff Members'],
    'JK MAster Sheet.xlsx': ['Staff List']
}

EXCLUDED_FILES = [
    'BCR_Election_2026_Report.csv',
    'Rajasthan_RAWF_Dues_Failures.csv',
    'Rajasthan_RAWF_Dues_ComboSummary.csv'
]

# Stations to Haryana / Punjab Map
HARYANA_STATIONS = [
    'ambala', 'naraingarh', 'bhiwani', 'tosham', 'siwani', 'loharu',
    'charki-dadri', 'faridabad', 'ballabgarh', 'fatehabad', 'tohana', 'ratia',
    'gurugram', 'sohna', 'pataudi', 'hisar', 'hansi', 'narnaund', 'jhajjar', 'bahadurgarh',
    'jind', 'safidon', 'narwana', 'karnal', 'assandh', 'indri', 'tba karnal',
    'kaithal', 'guhla', 'kurukshetra', 'pehowa', 'shahabad-m', 'mahendergarh', 'kanina',
    'narnaul', 'nuh', 'mewat', 'ferozepur jhirka', 'panipat', 'samalkha', 'palwal',
    'hathin', 'hodal', 'panchkula', 'kalka', 'rewari', 'bawal', 'kosli', 'rohtak',
    'meham', 'sampla', 'punhana', 'sirsa', 'mandi dabwali', 'ellenabad', 'kalanwali',
    'rania', 'sonipat', 'kharkhoda', 'ganaur', 'rai', 'gohana', 'jagadhri', 'bilaspur'
]

PUNJAB_STATIONS = [
    'amritsar', 'ajnala', 'baba bakala', 'barnala', 'bathinda', 'rampura phul',
    'talwandi sabo', 'faridkot', 'jaitu', 'kotkapura', 'ferozepur', 'zira',
    'guru har sahai', 'fazilka', 'abohar', 'jalalabad', 'f.g. sahib', 'amloh',
    'khamanon', 'mandi gobindgarh', 'gurdaspur', 'batala', 'hoshiarpur', 'dasuya',
    'mukerian', 'garhshankar', 'jalandhar', 'phillaur', 'nakodar', 'kapurthala',
    'phagwara', 'bholath', 'sultanpur lodhi', 'ludhiana', 'jagraon', 'khanna',
    'samrala', 'payal', 'mansa', 'budhlada', 'sardulgarh', 'sas nagar', 'mohali',
    'dera bassi', 'kharar', 'moga', 'bhagha purana', 'nihal singh wala', 'sri muktsar sahib',
    'gidderbaha', 'malout', 'patiala', 'rajpura', 'samana', 'nabha', 'pathankot',
    'ropar', 'sri anandpur sahib', 'nangal', 'sbs nagar', 'balachaur', 'sangrur',
    'dhuri', 'sunam', 'moonak', 'malerkotla', 'tarn taran', 'khadur sahib', 'patti'
]

# Cleaners
def clean_name(val):
    if pd.isna(val) or val is None:
        return "SKIP"
    s = str(val).strip()
    s = re.sub(r'^\s*[\d\(\)\.\-\#\*]+\s*', '', s)
    s = re.sub(r'[\r\n\t]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    
    lower_s = s.lower()
    skip_keywords = ['advocate general', 'committee', 'staff list', 'office staff', 'ex-officio', 'special committee', 'sexual harassment', 'clerk', 'office bearer', 'executive body', 'past members', 'staff member']
    for kw in skip_keywords:
        if kw in lower_s:
            return "SKIP"
            
    s = re.sub(r'\s*[\-–,]\s*(bci member|designated senior|member|chairman|vice-chairman|advocate|secretary|president|treasurer|executive).*$', '', s, flags=re.IGNORECASE)
    s = re.sub(r'\s*\(.*\)\s*$', '', s)
    
    titles = [
        r'\badvocate\b', r'\badv\b', r'\bshri\b', r'\bsh\b', r'\bmr\b', r'\bmrs\b', r'\bms\b', r'\bdr\b', 
        r'\blate\b', r'\bsri\b', r'\bkm\b', r'\bco\b', r'\bcol\b', r'\bretd\b', r'\bsenior advocate\b',
        r'\bsr\s+advocate\b', r'\bjustice\b', r'\bthiru\b'
    ]
    pattern = re.compile('|'.join(titles), re.IGNORECASE)
    s = pattern.sub('', s)
    s = re.sub(r'[,.\(\)\-\[\]]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    s = s.title()
    return s if s else "SKIP"

def clean_er(val):
    if pd.isna(val) or val is None:
        return "NA"
    s = str(val).strip()
    if not s or s.lower() in ['nan', 'na', '-', 'nil']:
        return "NA"
    s = re.sub(r'[\r\n\t]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    return s.upper()

def clean_mobile(val):
    if pd.isna(val) or val is None:
        return "NA"
    s = str(val).strip()
    seqs = re.findall(r'\b\d{10}\b', s)
    if seqs:
        return ";".join(seqs)
    cleaned = re.sub(r'\D', '', s)
    if len(cleaned) >= 10:
        return cleaned[-10:]
    return "NA"

def clean_email(val):
    if pd.isna(val) or val is None:
        return "NA"
    s = str(val).strip().lower()
    emails = re.findall(r'[a-z0-9._%+-]+@[a-z0-9.-]+\.[a-z]{2,}', s)
    if emails:
        return ";".join(emails)
    if "@" in s and "." in s:
        return s
    return "NA"

def clean_address(val):
    if pd.isna(val) or val is None:
        return "NA"
    s = str(val).strip()
    if not s or s.lower() in ['nan', 'na', '-', 'nil']:
        return "NA"
    s = re.sub(r'[\r\n\t]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    s = s.title()
    return s

def clean_text_field(val):
    if pd.isna(val) or val is None:
        return "NA"
    s = str(val).strip()
    if not s or s.lower() in ['nan', 'na', '-', 'nil']:
        return "NA"
    s = re.sub(r'[\r\n\t]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    s = s.title()
    return s

# Union-Find equivalent classifiers / helpers
def classify_punjab_haryana(station):
    if not isinstance(station, str) or station == "NA":
        return "Punjab"  
    s = station.strip().lower()
    
    if 'chandigarh' in s or 'drt' in s or 'aft' in s or 'cat' in s:
        return "Chandigarh"
        
    for kw in HARYANA_STATIONS:
        if kw in s:
            return "Haryana"
    for kw in PUNJAB_STATIONS:
        if kw in s:
            return "Punjab"
            
    return "Punjab" 

def split_names(val):
    if pd.isna(val):
        return []
    s = str(val).strip()
    if "\n" in s:
        parts = [p.strip() for p in s.split("\n") if p.strip()]
        if len(parts) > 1 and all(len(p.split()) >= 2 for p in parts):
            return parts
    return [s]

def get_row_value(row, mapped_cols, std_col):
    cols = mapped_cols.get(std_col, [])
    if not cols:
        return None
    vals = []
    for c in cols:
        val = row[c]
        if not pd.isna(val):
            vals.append(str(val).strip())
    if vals:
        return " / ".join(vals)
    return None

# OCR and PDF helpers
def ocr_pdf_page_with_fitz(doc, page_num):
    page = doc[page_num]
    pix = page.get_pixmap(dpi=150)
    img_data = pix.tobytes("png")
    img = Image.open(io.BytesIO(img_data))
    text = pytesseract.image_to_string(img)
    return text

# PDF State Specific Parsers
def parse_jk_pdf(doc, state_name, filename):
    records = []
    if len(doc) == 0:
        return records
        
    first_page_text = doc[0].get_text().lower()
    
    # Format 2 check (Address \n Phone No. \n eMail)
    if "address" in first_page_text and "phone no." in first_page_text:
        for page_num in range(len(doc)):
            text = doc[page_num].get_text()
            lines = [l.strip() for l in text.split('\n') if l.strip()]
            
            i = 0
            while i < len(lines):
                line = lines[i]
                if line.isdigit():
                    s_num = int(line)
                    if i + 1 < len(lines):
                        next_line = lines[i+1]
                        er_no_str = None
                        name_idx = None
                        
                        if next_line == str(s_num) and i + 2 < len(lines) and lines[i+2].isdigit() and len(lines[i+2]) == 4:
                            er_no_str = f"JK/{s_num}/{lines[i+2]}"
                            name_idx = i + 3
                        elif next_line.startswith(str(s_num) + " ") or next_line.startswith(str(s_num) + "\t"):
                            parts = next_line.split()
                            if len(parts) >= 2 and parts[1].isdigit() and len(parts[1]) == 4:
                                er_no_str = f"JK/{s_num}/{parts[1]}"
                                name_idx = i + 2
                        
                        if er_no_str and name_idx < len(lines):
                            name = lines[name_idx]
                            addr_parts = []
                            k = name_idx + 1
                            while k < len(lines):
                                if lines[k].isdigit() and int(lines[k]) == s_num + 1:
                                    break
                                if lines[k].lower() in ['address', 'phone no.', 'email']:
                                    break
                                addr_parts.append(lines[k])
                                k += 1
                            
                            address = ' '.join(addr_parts)
                            records.append({
                                'Name': clean_name(name),
                                'ER No': clean_er(er_no_str),
                                'State': state_name,
                                'District': "NA",
                                'Taluka': "NA",
                                'Address': clean_address(address),
                                'Mobile No': "NA",
                                'Email ID': "NA",
                                'Bar Council Name': "NA",
                                'Bar Association Name': "NA",
                                'Practice Area': "NA",
                                'Source File Name': filename
                            })
                            i = k - 1
                            continue
                i += 1
    else:
        # Format 1 parser
        for page_num in range(len(doc)):
            text = doc[page_num].get_text()
            lines = [l.strip() for l in text.split('\n') if l.strip()]
            
            i = 0
            while i < len(lines):
                line = lines[i]
                if line.isdigit():
                    s_num = int(line)
                    if i + 3 < len(lines):
                        name = lines[i+1]
                        er_no = lines[i+2]
                        addr = lines[i+3]
                        
                        if not name.isdigit() and ("v.l.no" in er_no.lower() or "p.l.no" in er_no.lower() or "l.no" in er_no.lower() or "no" in er_no.lower() or "/" in er_no):
                            addr_parts = [addr]
                            k = i + 4
                            while k < len(lines):
                                if lines[k].isdigit() and int(lines[k]) == s_num + 1:
                                    break
                                if lines[k].lower() in ['s.no', 'name of advocate', 'enrolment no.', 'parentage']:
                                    break
                                addr_parts.append(lines[k])
                                k += 1
                            
                            address = ' '.join(addr_parts)
                            records.append({
                                'Name': clean_name(name),
                                'ER No': clean_er(er_no),
                                'State': state_name,
                                'District': "NA",
                                'Taluka': "NA",
                                'Address': clean_address(address),
                                'Mobile No': "NA",
                                'Email ID': "NA",
                                'Bar Council Name': "NA",
                                'Bar Association Name': "NA",
                                'Practice Area': "NA",
                                'Source File Name': filename
                            })
                            i = k - 1
                            continue
                i += 1
                
    return records

def parse_karnataka_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'^[a-zA-Z]{3,4}/\d+/\d{2,4}$', re.IGNORECASE)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if er_pattern.match(line):
                if i - 1 >= 0:
                    name = lines[i-1]
                    er_no = line
                    addr_parts = []
                    k = i + 1
                    while k < len(lines):
                        next_l = lines[k]
                        if er_pattern.match(next_l) or (next_l.isdigit() and int(next_l) < 50000):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    address = ' '.join(addr_parts)
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': clean_address(address),
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    i = k
                else:
                    i += 1
            else:
                i += 1
    return records

def extract_ap_district_from_filename(filename):
    name_clean = filename.upper()
    if "-DIST" in name_clean:
        dist = name_clean.split("-DIST")[0].split("BELONGS-TO-")[-1].strip()
        return dist.title()
    elif "NELLORE" in name_clean:
        return "Nellore"
    elif "DELHI" in name_clean:
        return "Delhi"
    return "NA"

def parse_ap_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'\b[a-zA-Z]{2,3}/\d+/\d{2,4}\b', re.IGNORECASE)
    district_val = extract_ap_district_from_filename(filename)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            m = er_pattern.search(line)
            if m:
                er_no = m.group(0)
                name = lines[i+1] if i+1 < len(lines) else 'NA'
                addr_parts = []
                k = i + 2
                while k < len(lines):
                    next_l = lines[k]
                    if er_pattern.search(next_l):
                        break
                    parts = next_l.split()
                    if parts and parts[0].isdigit() and int(parts[0]) < 100000:
                        break
                    addr_parts.append(next_l)
                    k += 1
                address = ' '.join(addr_parts)
                c_name = clean_name(name)
                if c_name != "SKIP":
                     records.append({
                        'Name': c_name,
                        'ER No': clean_er(er_no),
                        'State': state_name,
                        'District': district_val,
                        'Taluka': "NA",
                        'Address': clean_address(address),
                        'Mobile No': "NA",
                        'Email ID': "NA",
                        'Bar Council Name': "NA",
                        'Bar Association Name': "NA",
                        'Practice Area': "NA",
                        'Source File Name': filename
                    })
                i = k
            else:
                i += 1
    return records

def parse_uttarakhand_pdf(doc, state_name, filename):
    records = []
    date_pattern = re.compile(r'^\d{2}-\d{2}-\d{4}$')
    code_pattern = re.compile(r'^\d+/\d{2}$')
    
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.isdigit() and int(line) < 100000:
                if i+3 < len(lines) and code_pattern.match(lines[i+1]) and code_pattern.match(lines[i+2]):
                    er_no = "UK/" + lines[i+2]
                    name = lines[i+3]
                    addr_parts = []
                    k = i + 4
                    while k < len(lines):
                        next_l = lines[k]
                        if date_pattern.match(next_l):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    address = ' '.join(addr_parts)
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': clean_address(address),
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    i = k + 1
                else:
                    i += 1
            else:
                i += 1
    return records

def parse_jharkhand_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'^(JH)?\s*\d+/\d{4}$', re.IGNORECASE)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.isdigit() and int(line) < 100000:
                if i+3 < len(lines) and er_pattern.match(lines[i+3]):
                    name = lines[i+1]
                    er_no = lines[i+3]
                    if not er_no.upper().startswith('JH'):
                        er_no = "JH/" + er_no
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': "NA",
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    i += 4
                else:
                    i += 1
            else:
                i += 1
    return records

def parse_punjab_haryana_pdf(doc, state_name, filename):
    records = []
    start_pattern = re.compile(r'^(\d+)\s+([a-zA-Z]{1,2}/\d+/\d{4})$', re.IGNORECASE)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            m = start_pattern.match(line)
            if m:
                er_no = m.group(2)
                name = lines[i+1] if i+1 < len(lines) else 'NA'
                addr_parts = []
                k = i + 2
                while k < len(lines):
                    next_l = lines[k]
                    if start_pattern.match(next_l) or (next_l.isdigit() and int(next_l) < 50000):
                        break
                    addr_parts.append(next_l)
                    k += 1
                
                district = "NA"
                if len(addr_parts) > 0:
                    last_l = addr_parts[-1]
                    if "court" in last_l.lower() or "chandigarh" in last_l.lower() or "haryana" in last_l.lower() or "punjab" in last_l.lower():
                        district = addr_parts.pop()
                        
                address = ' '.join(addr_parts)
                c_name = clean_name(name)
                if c_name != "SKIP":
                    records.append({
                        'Name': c_name,
                        'ER No': clean_er(er_no),
                        'State': state_name,
                        'District': clean_text_field(district),
                        'Taluka': "NA",
                        'Address': clean_address(address),
                        'Mobile No': "NA",
                        'Email ID': "NA",
                        'Bar Council Name': "NA",
                        'Bar Association Name': "NA",
                        'Practice Area': "NA",
                        'Source File Name': filename
                    })
                i = k
            else:
                i += 1
    return records

def parse_delhi_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'^D/\d+[-A-Za-z]*/\d{4}$', re.IGNORECASE)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.isdigit() and len(line) < 6:
                if i+3 < len(lines) and er_pattern.match(lines[i+2]):
                    er_no = lines[i+2]
                    name = lines[i+3]
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': "NA",
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    k = i + 4
                    while k < len(lines):
                        if lines[k].isdigit() and len(lines[k]) < 6:
                            break
                        k += 1
                    i = k
                else:
                    i += 1
            else:
                i += 1
    return records

def parse_chhattisgarh_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'^CG/\d+/\d{4}/ADV\.?$', re.IGNORECASE)
    date_pattern = re.compile(r'^\d{2}/\d{2}/\d{4}$')
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if line.isdigit() and int(line) < 100000:
                if i+2 < len(lines) and er_pattern.match(lines[i+1]):
                    er_no = lines[i+1]
                    name = lines[i+2]
                    addr_parts = []
                    k = i + 3
                    if k < len(lines) and any(lines[k].upper().startswith(prefix) for prefix in ['S/O', 'D/O', 'W/O', 'S/O/D/O/W/O']):
                        k += 1
                    while k < len(lines):
                        next_l = lines[k]
                        if date_pattern.match(next_l):
                            break
                        addr_parts.append(next_l)
                        k += 1
                    place = lines[k+1] if k+1 < len(lines) else 'NA'
                    address = ' '.join(addr_parts)
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': clean_text_field(place),
                            'Taluka': "NA",
                            'Address': clean_address(address),
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    i = k + 2
                else:
                    i += 1
            else:
                i += 1
    return records

def parse_tamilnadu_pdf(doc, state_name, filename):
    records = []
    app_pattern = re.compile(r'^(\d+)\s+(PR/\d+/\d+|OLD APP)$', re.IGNORECASE)
    ms_pattern = re.compile(r'^\d+/\d{4}$')
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            m = app_pattern.match(line)
            if m:
                if i+3 < len(lines) and ms_pattern.match(lines[i+3]):
                    name = lines[i+1]
                    er_no = "MS/" + lines[i+3]
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(er_no),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': "NA",
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                    i += 4
                else:
                    i += 1
            else:
                i += 1
    return records

def parse_up_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'\b(UP)[\s./-]*(\d+)[\s./-]*(\d{2,4})\b', re.IGNORECASE)
    date_pattern = re.compile(r'\b\d{1,2}/\d{1,2}/\d{4}\b')
    
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            er_match = er_pattern.search(line)
            if er_match:
                er_no = er_match.group(0)
                date_match = date_pattern.search(line)
                if date_match:
                    date_str = date_match.group(0)
                    clean_line = line.replace(er_no, '').replace(date_str, '').strip()
                    addr_start = i + 1
                else:
                    next_l = lines[i+1] if i+1 < len(lines) else ''
                    if date_pattern.search(next_l):
                        date_str = next_l
                        clean_line = line.replace(er_no, '').strip()
                        addr_start = i + 2
                    else:
                        date_str = None
                        clean_line = line.replace(er_no, '').strip()
                        addr_start = i + 1
                
                clean_line = re.sub(r'^\s*\d+\s*(R\d+-\d+|\d+)?\s*', '', clean_line)
                clean_line = clean_line.strip()
                
                name_parts = []
                addr_parts = []
                
                if clean_line:
                    addr_indicator = re.search(r'\b(H\.?NO|H\.?\s*NO\.?|\d{2,3}|\#|Flat|Plot|Vill|Post|P\.O|PO|Near|Opp)\b', clean_line, re.IGNORECASE)
                    if addr_indicator:
                        idx_addr = addr_indicator.start()
                        name_parts.append(clean_line[:idx_addr].strip())
                        addr_parts.append(clean_line[idx_addr:].strip())
                    else:
                        if clean_line.isupper():
                            name_parts.append(clean_line)
                        else:
                            addr_parts.append(clean_line)
                            
                k = addr_start
                in_address = len(addr_parts) > 0
                while k < len(lines):
                    next_l = lines[k]
                    if er_pattern.search(next_l):
                        break
                    if re.match(r'^R\d+-\d+$', next_l, re.IGNORECASE):
                        break
                    if next_l.isdigit() and k+1 < len(lines) and (er_pattern.search(lines[k+1]) or re.match(r'^R\d+-\d+$', lines[k+1], re.IGNORECASE)):
                        break
                        
                    if not in_address:
                        if re.match(r'^(H\.?NO|H\.?\s*NO\.?|\d+|\#|Flat|Plot|Vill|Post|P\.O|PO|Near|Opp)', next_l, re.IGNORECASE) or any(c.islower() for c in next_l) or ':' in next_l or ',' in next_l:
                            in_address = True
                            
                    if in_address:
                        addr_parts.append(next_l)
                    else:
                        name_parts.append(next_l)
                    k += 1
                    
                name = ' '.join([p for p in name_parts if p.strip()])
                address = ' '.join([p for p in addr_parts if p.strip()])
                
                parts = er_no.replace('UP', '').replace('up', '').strip().split('/')
                if len(parts) == 2:
                    num_part = parts[0].strip().lstrip('0')
                    year_part = parts[1].strip()
                    if len(year_part) == 2:
                        year_val = int(year_part)
                        year_part = f"19{year_part}" if year_val > 26 else f"20{year_part}"
                    er_no_std = f"UP/{num_part}/{year_part}"
                else:
                    er_no_std = er_no
                    
                c_name = clean_name(name)
                if c_name != "SKIP":
                    records.append({
                        'Name': c_name,
                        'ER No': clean_er(er_no_std),
                        'State': state_name,
                        'District': "NA",
                        'Taluka': "NA",
                        'Address': clean_address(address),
                        'Mobile No': "NA",
                        'Email ID': "NA",
                        'Bar Council Name': "NA",
                        'Bar Association Name': "NA",
                        'Practice Area': "NA",
                        'Source File Name': filename
                    })
                i = k
            else:
                i += 1
    return records

def parse_himachal_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'\b(HIM|HIIM|HiIW|HiW|H|HM|HP|H\.P\.)[\s./]*\d+[\s./-]*\d{2,4}\b', re.IGNORECASE)
    skip_kws = [
        'high court', 'district', 'voter', 'election', 'association', 'enrolment', 
        'upcoming', 'upcoming elections', 'provisional', 'page', 'date', 'status', 
        'member', 'office', 'staff', 'clerk', 'bar council', 'solan', 'shimla', 
        'mandi', 'solan', 'dharamshala'
    ]
    
    for page_num in range(len(doc)):
        try:
            text = doc[page_num].get_text()
            if len(text.strip()) < 50:
                text = ocr_pdf_page_with_fitz(doc, page_num)
        except Exception as e:
            print(f"Failed to read/OCR page {page_num} in {filename}: {e}")
            continue
            
        ers = [m.group(0) for m in er_pattern.finditer(text)]
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        names = []
        for l in lines:
            l_lower = l.lower()
            if any(kw in l_lower for kw in skip_kws):
                continue
            if er_pattern.search(l):
                continue
            cleaned = re.sub(r'[^a-zA-Z\s.]', '', l).strip()
            words = cleaned.split()
            if len(words) >= 2 and len(cleaned) > 5 and len(cleaned) < 50:
                names.append(cleaned)
                
        for e, n in zip(ers, names):
            c_name = clean_name(n)
            if c_name != "SKIP":
                records.append({
                    'Name': c_name,
                    'ER No': clean_er(e),
                    'State': state_name,
                    'District': "NA",
                    'Taluka': "NA",
                    'Address': "NA",
                    'Mobile No': "NA",
                    'Email ID': "NA",
                    'Bar Council Name': "NA",
                    'Bar Association Name': "NA",
                    'Practice Area': "NA",
                    'Source File Name': filename
                })
    return records

def parse_generic_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'\b[a-zA-Z]{1,4}[\s./]*\d+[\s./]*\d{2,4}\b')
    for page_num in range(len(doc)):
        try:
            text = doc[page_num].get_text()
            if len(text.strip()) < 50:
                text = ocr_pdf_page_with_fitz(doc, page_num)
        except Exception as e:
            continue
            
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if er_pattern.match(line):
                name = "NA"
                if i - 1 >= 0 and len(lines[i-1].split()) >= 2 and not er_pattern.match(lines[i-1]):
                    name = lines[i-1]
                elif i + 1 < len(lines) and len(lines[i+1].split()) >= 2 and not er_pattern.match(lines[i+1]):
                    name = lines[i+1]
                    
                if name != "NA":
                    c_name = clean_name(name)
                    if c_name != "SKIP":
                        records.append({
                            'Name': c_name,
                            'ER No': clean_er(line),
                            'State': state_name,
                            'District': "NA",
                            'Taluka': "NA",
                            'Address': "NA",
                            'Mobile No': "NA",
                            'Email ID': "NA",
                            'Bar Council Name': "NA",
                            'Bar Association Name': "NA",
                            'Practice Area': "NA",
                            'Source File Name': filename
                        })
                i += 1
            else:
                i += 1
    return records

def parse_pdf_file(filepath, default_state, filename):
    doc = fitz.open(filepath)
    if len(doc) == 0:
        return []
        
    first_page_text = doc[0].get_text()
    is_scanned = len(first_page_text.strip()) < 50
    
    if is_scanned:
        try:
            first_page_text = ocr_pdf_page_with_fitz(doc, 0)
        except Exception as e:
            print(f"OCR failed on first page of {filename}: {e}")
            
    text_lower = first_page_text.lower()
    
    # Check for Jammu & Kashmir first to avoid wrong routing
    if "jammu" in text_lower or "kashmir" in text_lower or "v.l.no" in text_lower or "p.l.no" in text_lower or "a.l.no" in text_lower:
        return parse_jk_pdf(doc, default_state, filename)
    elif "voter list" in text_lower and "karnataka" in text_lower:
        return parse_karnataka_pdf(doc, default_state, filename)
    elif "uttarakhand" in text_lower:
        return parse_uttarakhand_pdf(doc, default_state, filename)
    elif "punjab" in text_lower or "hparams" in text_lower or "haryana" in text_lower:
        return parse_punjab_haryana_pdf(doc, default_state, filename)
    elif "sno" in text_lower and "enrtno" in text_lower:
        return parse_ap_pdf(doc, default_state, filename)
    elif "enrt.no." in text_lower:
        return parse_ap_pdf(doc, default_state, filename)
    elif "enrolment no." in text_lower:
        return parse_jharkhand_pdf(doc, default_state, filename)
    elif "provisional enrollment list" in text_lower:
        return parse_chhattisgarh_pdf(doc, default_state, filename)
    elif "advocate name" in text_lower and "application id" in text_lower:
        return parse_delhi_pdf(doc, default_state, filename)
    elif "application number" in text_lower and "full name" in text_lower:
        return parse_tamilnadu_pdf(doc, default_state, filename)
    elif "cop no." in text_lower and "enroll no." in text_lower:
        return parse_up_pdf(doc, default_state, filename)
    else:
        if is_scanned or "himachal" in text_lower:
            return parse_himachal_pdf(doc, default_state, filename)
        return parse_generic_pdf(doc, default_state, filename)

def process_dataframe(df, filename, default_state, rel_path, raw_records):
    mapped_cols = {}
    for col in df.columns:
        col_clean = str(col).strip().lower()
        if col_clean in SYNONYMS:
            std = SYNONYMS[col_clean]
            mapped_cols.setdefault(std, []).append(col)
            
    col_set = set(df.columns)
    
    if 'Name of Bar Association' in col_set:
        mapped_cols['Bar Association Name'] = ['Name of Bar Association']
    if 'Station' in col_set:
        mapped_cols['District'] = ['Station']
    if 'Committee / Area' in col_set:
        mapped_cols['District'] = ['Committee / Area']
    if 'Position' in col_set:
        mapped_cols['Practice Area'] = ['Position']
    if 'Role/Type' in col_set:
        mapped_cols['Practice Area'] = ['Role/Type']
    if 'PP' in col_set:
        mapped_cols['District'] = ['PP']
    if 'Place of Practice' in col_set:
        mapped_cols['District'] = ['Place of Practice']
    if 'Application Number' in col_set:
        mapped_cols['ER No'] = ['Application Number']
    if 'Enroll. No.' in col_set:
        mapped_cols['ER No'] = ['Enroll. No.']
    if 'Mobile Number' in col_set:
        mapped_cols['Mobile No'] = ['Mobile Number']
    if 'Mobile No.' in col_set:
        mapped_cols['Mobile No'] = ['Mobile No.']
    if 'District/City' in col_set:
        mapped_cols['District'] = ['District/City']
        
    if 'Name' not in mapped_cols:
        print(f"Skipping dataframe/sheet in '{filename}' - No Name column detected. Columns: {list(df.columns)}")
        return
        
    for index, row in df.iterrows():
        raw_name = get_row_value(row, mapped_cols, 'Name')
        
        if pd.isna(raw_name) or str(raw_name).strip() == "" or str(raw_name).lower() == 'nan':
            continue
            
        raw_er = get_row_value(row, mapped_cols, 'ER No')
        raw_state = get_row_value(row, mapped_cols, 'State')
        raw_district = get_row_value(row, mapped_cols, 'District')
        raw_taluka = get_row_value(row, mapped_cols, 'Taluka')
        raw_address = get_row_value(row, mapped_cols, 'Address')
        raw_mobile = get_row_value(row, mapped_cols, 'Mobile No')
        raw_email = get_row_value(row, mapped_cols, 'Email ID')
        raw_bc = get_row_value(row, mapped_cols, 'Bar Council Name')
        raw_ba = get_row_value(row, mapped_cols, 'Bar Association Name')
        raw_pa = get_row_value(row, mapped_cols, 'Practice Area')
        
        state = clean_text_field(raw_state)
        if state == "NA":
            if "punjab" in rel_path.lower() or "hariyana" in rel_path.lower():
                district_val = clean_text_field(raw_district)
                state = classify_punjab_haryana(district_val)
            else:
                state = default_state
                
        names = split_names(raw_name)
        for nm in names:
            c_name = clean_name(nm)
            if c_name == "SKIP":
                continue
            rec = {
                'Name': c_name,
                'ER No': clean_er(raw_er),
                'State': state,
                'District': clean_text_field(raw_district),
                'Taluka': clean_text_field(raw_taluka),
                'Address': clean_address(raw_address),
                'Mobile No': clean_mobile(raw_mobile),
                'Email ID': clean_email(raw_email),
                'Bar Council Name': clean_text_field(raw_bc),
                'Bar Association Name': clean_text_field(raw_ba),
                'Practice Area': clean_text_field(raw_pa),
                'Source File Name': filename
            }
            raw_records.append(rec)


def process_single_file(filepath):
    filename = os.path.basename(filepath)
    workspace_dir = "/Users/ankit/Desktop/Bar Council"
    rel_path = os.path.relpath(filepath, workspace_dir)
    
    state_dir = rel_path.split(os.sep)[0]
    default_state = DIR_STATE_MAP.get(state_dir, "Unknown State")
    file_exclusions = EXCLUDED_SHEETS.get(filename, [])
    ext = os.path.splitext(filename)[1].lower()
    
    file_records = []
    sheet_summaries = []
    try:
        if ext == '.csv':
            df = pd.read_csv(filepath)
            temp_records = []
            process_dataframe(df, filename, default_state, rel_path, temp_records)
            file_records.extend(temp_records)
            sheet_summaries.append({
                'Folder': state_dir,
                'File': filename,
                'Sheet': 'NA',
                'Lawyer Count': len(temp_records)
            })
        elif ext == '.pdf':
            pdf_records = parse_pdf_file(filepath, default_state, filename)
            file_records.extend(pdf_records)
            sheet_summaries.append({
                'Folder': state_dir,
                'File': filename,
                'Sheet': 'NA',
                'Lawyer Count': len(pdf_records)
            })
        else:
            xl = pd.ExcelFile(filepath)
            for sheet in xl.sheet_names:
                if sheet in file_exclusions:
                    continue
                df = pd.read_excel(filepath, sheet_name=sheet)
                temp_records = []
                process_dataframe(df, filename, default_state, rel_path, temp_records)
                file_records.extend(temp_records)
                sheet_summaries.append({
                    'Folder': state_dir,
                    'File': filename,
                    'Sheet': sheet,
                    'Lawyer Count': len(temp_records)
                })
    except Exception as e:
        print(f"Error processing {rel_path}: {e}")
        sheet_summaries.append({
            'Folder': state_dir,
            'File': filename,
            'Sheet': 'ERROR',
            'Lawyer Count': 0
        })
        
    return rel_path, file_records, sheet_summaries


def main():
    workspace_dir = "/Users/ankit/Desktop/Bar Council"
    
    # 1. FIND ALL TABULAR & PDF FILES
    # ONLY files located in subfolders (state folders). Ignore files in the root folder of Bar Council.
    files_to_process = []
    for root, dirs, files in os.walk(workspace_dir):
        # Exclude hidden directories, .venv, .git
        dirs[:] = [d for d in dirs if d not in ['.venv', '.git'] and not d.startswith('.')]
        
        # Exclude the generated Raw_Records_CSV directory
        if 'Raw_Records_CSV' in root:
            continue
            
        # Exclude files in the root directory itself (only process subfolders)
        if root == workspace_dir:
            continue
            
        for f in files:
            if f.startswith('.') or f.startswith('~$') or f in EXCLUDED_FILES:
                continue
            if f in ['Final_Advocates_Master.xlsx', 'Duplicate_Records_Report.xlsx']:
                continue
            ext = os.path.splitext(f)[1].lower()
            if ext in ['.xlsx', '.xls', '.csv', '.pdf']:
                files_to_process.append(os.path.join(root, f))
                
    print(f"Found {len(files_to_process)} input files to process in subfolders.")
    
    raw_records = []
    
    # 2. INGEST DATA IN PARALLEL
    max_workers = os.cpu_count() or 4
    print(f"Using ProcessPoolExecutor with {max_workers} worker processes...")
    
    with ProcessPoolExecutor(max_workers=max_workers) as executor:
        futures = {executor.submit(process_single_file, filepath): filepath for filepath in files_to_process}
        
        completed = 0
        total_files = len(files_to_process)
        all_sheet_summaries = []
        for future in as_completed(futures):
            completed += 1
            rel_path, file_records, sheet_summaries = future.result()
            raw_records.extend(file_records)
            all_sheet_summaries.extend(sheet_summaries)
            if completed % 50 == 0 or completed == total_files:
                print(f"Progress: {completed}/{total_files} files processed. Total records loaded: {len(raw_records)}")
                
    print(f"Successfully loaded {len(raw_records)} records before merging.")
    
    if len(raw_records) == 0:
        print("No records found to process.")
        return
        
    # 3. WRITE RECORDS SEPARATED BY STATE
    df_raw = pd.DataFrame(raw_records)
    
    # Populate Place of Practice from District
    df_raw['Place of Practice'] = df_raw['District']
    
    # Standardize columns ordering
    df_raw = df_raw[STANDARD_COLUMNS]
    
    def normalize_state_name(st):
        if st == "NA" or not st:
            return "Unknown State"
        sanitized = re.sub(r'[^a-zA-Z0-9\s]', '', str(st)).strip()
        return sanitized if sanitized else "Unknown State"
        
    df_raw['State_Normalized'] = df_raw['State'].apply(normalize_state_name)
    
    output_dir = os.path.join(workspace_dir, "Raw_Records_CSV")
    os.makedirs(output_dir, exist_ok=True)
    
    states = df_raw['State_Normalized'].unique()
    print(f"\nWriting state-wise CSV files into: {output_dir}")
    
    state_counts = {}
    processed_dfs = []
    for state in sorted(states):
        df_state = df_raw[df_raw['State_Normalized'] == state].copy()
        
        # Populate Bar Council Name based on the State Name
        if state == "Unknown State":
            df_state['Bar Council Name'] = "NA"
        else:
            df_state['Bar Council Name'] = f"Bar Council of {state}"
            
        df_state = df_state[STANDARD_COLUMNS]
        # Sort by Name for readability
        df_state = df_state.sort_values(by='Name').reset_index(drop=True)
        
        filename = f"Raw_{state.replace(' ', '_')}.csv"
        filepath = os.path.join(output_dir, filename)
        df_state.to_csv(filepath, index=False)
        state_counts[state] = len(df_state)
        print(f"  Wrote {filename}: {len(df_state)} records")
        processed_dfs.append(df_state)
        
    # Write combined Raw_Records.csv
    df_combined = pd.concat(processed_dfs, ignore_index=True)
    df_combined = df_combined.sort_values(by=['State', 'Name']).reset_index(drop=True)
    
    combined_filepath = os.path.join(output_dir, "Raw_Records.csv")
    df_combined.to_csv(combined_filepath, index=False)
    print(f"\n  Wrote combined CSV file: {combined_filepath} ({len(df_combined)} records)")
    
    combined_filepath_root = os.path.join(workspace_dir, "Raw_Records.csv")
    df_combined.to_csv(combined_filepath_root, index=False)
    print(f"  Wrote combined CSV file to root: {combined_filepath_root}")
        
    # Write combined Next.csv
    df_next = pd.DataFrame(all_sheet_summaries)
    df_next = df_next.sort_values(by=['Folder', 'File', 'Sheet']).reset_index(drop=True)
    
    next_filepath = os.path.join(output_dir, "Next.csv")
    df_next.to_csv(next_filepath, index=False)
    print(f"\n  Wrote sheet summary file: {next_filepath} ({len(df_next)} rows)")
    
    next_filepath_root = os.path.join(workspace_dir, "Next.csv")
    df_next.to_csv(next_filepath_root, index=False)
    print(f"  Wrote sheet summary file to root: {next_filepath_root}")
        
    print("\nSummary of records by state:")
    total_written = 0
    for state, count in sorted(state_counts.items()):
        print(f"  {state}: {count} records")
        total_written += count
        
    print(f"\nTotal records written to CSVs: {total_written}")
    print("Export completed successfully!")

if __name__ == '__main__':
    main()
