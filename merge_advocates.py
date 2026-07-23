import os
import re
import json
import difflib
import requests
import pandas as pd
import numpy as np
import fitz  # PyMuPDF
import pytesseract
from PIL import Image
import io

# API configuration
LLM_URL = os.getenv("AZURE_OPENAI_URL", "")
LLM_HEADERS = {
    "Content-Type": "application/json",
    "Authorization": f"Bearer {os.getenv('AZURE_OPENAI_KEY', '')}"
}

# Standard Columns in order
STANDARD_COLUMNS = [
    'Name', 'ER No', 'State', 'District', 'Taluka', 'Address', 
    'Mobile No', 'Email ID', 'Bar Council Name', 'Bar Association Name', 
    'Practice Area', 'Source File Name'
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
    'Punjab Hariyana': 'Punjab'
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

# LLM verification helper
def llm_verify_match(name1, name2, context):
    data = {
        "model": "DeepSeek-V4-Pro",
        "messages": [
            {
                "role": "system", 
                "content": "You are a professional database verification assistant. Check if the two advocate names refer to the same person, given they share a unique identifier (context) like phone or email. Reply ONLY with JSON: {\"match\": true} or {\"match\": false}."
            },
            {
                "role": "user", 
                "content": f"Name 1: {name1}\nName 2: {name2}\nShared Context: {context}"
            }
        ],
        "temperature": 0.0,
        "max_tokens": 15
    }
    try:
        response = requests.post(LLM_URL, headers=LLM_HEADERS, json=data, timeout=8)
        if response.status_code == 200:
            content = response.json()['choices'][0]['message']['content'].strip()
            if "```json" in content:
                content = content.split("```json")[1].split("```")[0].strip()
            elif "```" in content:
                content = content.split("```")[1].split("```")[0].strip()
            res = json.loads(content)
            return bool(res.get("match", False))
    except Exception as e:
        print(f"LLM verification failed: {e}")
    return False

# Cleaners
def clean_name(val):
    if pd.isna(val) or val is None:
        return "SKIP"
    s = str(val).strip()
    # Strip leading numbers/symbols like 1), 2., 3-
    s = re.sub(r'^\s*[\d\(\)\.\-\#\*]+\s*', '', s)
    # Remove linebreaks
    s = re.sub(r'[\r\n\t]', ' ', s)
    s = re.sub(r'\s+', ' ', s).strip()
    
    # Check if name represents a position or non-person
    lower_s = s.lower()
    skip_keywords = ['advocate general', 'committee', 'staff list', 'office staff', 'ex-officio', 'special committee', 'sexual harassment', 'clerk', 'office bearer', 'executive body', 'past members', 'staff member']
    for kw in skip_keywords:
        if kw in lower_s:
            return "SKIP"
            
    # Remove trailing roles/descriptions separated by comma, dash, parenthesis
    s = re.sub(r'\s*[\-–,]\s*(bci member|designated senior|member|chairman|vice-chairman|advocate|secretary|president|treasurer|executive).*$', '', s, flags=re.IGNORECASE)
    # Remove parenthetical details
    s = re.sub(r'\s*\(.*\)\s*$', '', s)
    
    # Remove titles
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
    # Find all 10 digit sequences
    seqs = re.findall(r'\b\d{10}\b', s)
    if seqs:
        return ";".join(seqs)
    # Fallback to strip punctuation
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

# Normalizers for deduplication
def normalize_name(name):
    if name == "NA":
        return ""
    s = name.lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

def normalize_er(er):
    if er == "NA":
        return ""
    s = er.lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

def normalize_phone_single(mobile):
    if mobile == "NA":
        return ""
    parts = mobile.split(";")
    return parts[0].strip()

def normalize_email_single(email):
    if email == "NA":
        return ""
    parts = email.split(";")
    return parts[0].strip()

def normalize_address_prefix(addr):
    if addr == "NA":
        return ""
    s = addr.lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s[:25]

def normalize_simple(val):
    if val == "NA":
        return ""
    s = val.lower()
    s = re.sub(r'[^a-z0-9]', '', s)
    return s

# Union-Find
class UnionFind:
    def __init__(self, n):
        self.parent = list(range(n))
        
    def find(self, i):
        path = []
        while self.parent[i] != i:
            path.append(i)
            i = self.parent[i]
        for node in path:
            self.parent[node] = i
        return i
        
    def union(self, i, j):
        root_i = self.find(i)
        root_j = self.find(j)
        if root_i != root_j:
            self.parent[root_i] = root_j

# OCR and PDF helpers
def ocr_pdf_page_with_fitz(doc, page_num):
    page = doc[page_num]
    pix = page.get_pixmap(dpi=150)
    img_data = pix.tobytes("png")
    img = Image.open(io.BytesIO(img_data))
    text = pytesseract.image_to_string(img)
    return text

# PDF State Specific Parsers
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

def parse_ap_pdf(doc, state_name, filename):
    records = []
    er_pattern = re.compile(r'^[a-zA-Z]{2,3}/\d+/\d{2,4}$', re.IGNORECASE)
    for page_num in range(len(doc)):
        text = doc[page_num].get_text()
        lines = [l.strip() for l in text.split('\n') if l.strip()]
        i = 0
        while i < len(lines):
            line = lines[i]
            if er_pattern.match(line):
                er_no = line
                name = lines[i+1] if i+1 < len(lines) else 'NA'
                addr_parts = []
                k = i + 2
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
                
                # Standardize UP ER number format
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
    
    if "voter list" in text_lower and "karnataka" in text_lower:
        return parse_karnataka_pdf(doc, default_state, filename)
    elif "uttarakhand" in text_lower:
        return parse_uttarakhand_pdf(doc, default_state, filename)
    elif "punjab" in text_lower or "haryana" in text_lower:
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

def main():
    workspace_dir = "/Users/ankit/Desktop/Bar Council"
    raw_records = []
    
    # 1. FIND ALL TABULAR & PDF FILES
    files_to_process = []
    for root, dirs, files in os.walk(workspace_dir):
        dirs[:] = [d for d in dirs if d not in ['.venv', '.git'] and not d.startswith('.')]
        for f in files:
            if f.startswith('.') or f in EXCLUDED_FILES:
                continue
            ext = os.path.splitext(f)[1].lower()
            if ext in ['.xlsx', '.xls', '.csv', '.pdf']:
                files_to_process.append(os.path.join(root, f))
                
    print(f"Found {len(files_to_process)} input files to process.")
    
    # 2. INGEST DATA
    for filepath in files_to_process:
        rel_path = os.path.relpath(filepath, workspace_dir)
        filename = os.path.basename(filepath)
        
        state_dir = rel_path.split(os.sep)[0]
        default_state = DIR_STATE_MAP.get(state_dir, "Unknown State")
        file_exclusions = EXCLUDED_SHEETS.get(filename, [])
        ext = os.path.splitext(filename)[1].lower()
        
        try:
            if ext == '.csv':
                df = pd.read_csv(filepath)
                process_dataframe(df, filename, default_state, rel_path, raw_records)
            elif ext == '.pdf':
                pdf_records = parse_pdf_file(filepath, default_state, filename)
                raw_records.extend(pdf_records)
                print(f"Loaded {len(pdf_records)} records from PDF: {rel_path}")
            else:
                xl = pd.ExcelFile(filepath)
                for sheet in xl.sheet_names:
                    if sheet in file_exclusions:
                        print(f"Skipping excluded sheet '{sheet}' in file '{filename}'")
                        continue
                    df = pd.read_excel(filepath, sheet_name=sheet)
                    process_dataframe(df, filename, default_state, rel_path, raw_records)
        except Exception as e:
            print(f"Error reading file {rel_path}: {e}")
            
    print(f"Successfully loaded {len(raw_records)} records before merging.")
    if len(raw_records) == 0:
        print("No records found to process.")
        return
        
    # 3. DEDUPLICATION VIA UNION-FIND
    n = len(raw_records)
    uf = UnionFind(n)
    
    name_indices = {}  
    er_indices = {}    
    mobile_indices = {} 
    email_indices = {}  
    
    for i, r in enumerate(raw_records):
        n_name = normalize_name(r['Name'])
        n_er = normalize_er(r['ER No'])
        n_mob = normalize_phone_single(r['Mobile No'])
        n_email = normalize_email_single(r['Email ID'])
        
        if n_name:
            name_indices.setdefault(n_name, []).append(i)
        if n_er:
            er_indices.setdefault(n_er, []).append(i)
        if n_mob:
            mobile_indices.setdefault(n_mob, []).append(i)
        if n_email:
            email_indices.setdefault(n_email, []).append(i)
            
    def has_other_identifier_match(r1, r2):
        er1, er2 = normalize_er(r1['ER No']), normalize_er(r2['ER No'])
        if er1 and er2 and er1 == er2:
            return True
        m1, m2 = normalize_phone_single(r1['Mobile No']), normalize_phone_single(r2['Mobile No'])
        if m1 and m2 and m1 == m2:
            return True
        e1, e2 = normalize_email_single(r1['Email ID']), normalize_email_single(r2['Email ID'])
        if e1 and e2 and e1 == e2:
            return True
        a1, a2 = normalize_address_prefix(r1['Address']), normalize_address_prefix(r2['Address'])
        if a1 and a2 and a1 == a2:
            return True
        d1, d2 = normalize_simple(r1['District']), normalize_simple(r2['District'])
        if d1 and d2 and d1 == d2:
            return True
        s1, s2 = normalize_simple(r1['State']), normalize_simple(r2['State'])
        if s1 and s2 and s1 == s2:
            return True
        bc1, bc2 = normalize_simple(r1['Bar Council Name']), normalize_simple(r2['Bar Council Name'])
        if bc1 and bc2 and bc1 == bc2:
            return True
        ba1, ba2 = normalize_simple(r1['Bar Association Name']), normalize_simple(r2['Bar Association Name'])
        if ba1 and ba2 and ba1 == ba2:
            return True
        return False
        
    # --- Exact Name + Identifiers ---
    for n_name, idx_list in name_indices.items():
        if len(idx_list) < 2:
            continue
        for i in range(len(idx_list)):
            for j in range(i + 1, len(idx_list)):
                idx1 = idx_list[i]
                idx2 = idx_list[j]
                if has_other_identifier_match(raw_records[idx1], raw_records[idx2]):
                    uf.union(idx1, idx2)
                    
    # --- Fuzzy Name Match for shared Mobile, Email, ER No ---
    def check_fuzzy_matches(indices_dict, context_type):
        for val, idx_list in indices_dict.items():
            if len(idx_list) < 2:
                continue
            for i in range(len(idx_list)):
                for j in range(i + 1, len(idx_list)):
                    idx1 = idx_list[i]
                    idx2 = idx_list[j]
                    
                    if uf.find(idx1) == uf.find(idx2):
                        continue
                        
                    n1 = raw_records[idx1]['Name']
                    n2 = raw_records[idx2]['Name']
                    
                    sim = difflib.SequenceMatcher(None, n1.lower(), n2.lower()).ratio()
                    if sim >= 0.85:
                        uf.union(idx1, idx2)
                    elif sim >= 0.6:
                        context_val = f"{context_type}: {val}"
                        if llm_verify_match(n1, n2, context_val):
                            print(f"[LLM MATCH] Unioned: '{n1}' and '{n2}' sharing {context_val}")
                            uf.union(idx1, idx2)
                            
    print("Running fuzzy matching on ER Numbers...")
    check_fuzzy_matches(er_indices, "ER No")
    print("Running fuzzy matching on Mobile Numbers...")
    check_fuzzy_matches(mobile_indices, "Mobile")
    print("Running fuzzy matching on Email IDs...")
    check_fuzzy_matches(email_indices, "Email")
    
    # 4. GROUP AND MERGE
    components = {}
    for idx in range(n):
        root = uf.find(idx)
        components.setdefault(root, []).append(idx)
        
    print(f"Grouped into {len(components)} unique components (advocates).")
    
    merged_records = []
    duplicate_report_rows = []
    dup_group_counter = 1
    
    for root, idx_list in components.items():
        if len(idx_list) == 1:
            rec = raw_records[idx_list[0]].copy()
            merged_records.append(rec)
        else:
            merged_rec = merge_group_records(idx_list, raw_records)
            merged_records.append(merged_rec)
            
            matching_keys = get_matching_keys_for_report(idx_list, raw_records)
            sources = merged_rec['Source File Name']
            duplicate_report_rows.append({
                'Duplicate Group ID': f"DG-{dup_group_counter:05d}",
                'Name': merged_rec['Name'],
                'Matching Keys Used': matching_keys,
                'Source File Names': sources,
                'Number of Records Merged': len(idx_list)
            })
            dup_group_counter += 1
            
    print(f"Deduplicated count: {len(merged_records)} unique advocates.")
    
    # 5. Master Sorted
    df_master = pd.DataFrame(merged_records)
    df_master = df_master[STANDARD_COLUMNS]
    df_master = df_master.sort_values(by='Name').reset_index(drop=True)
    
    # 6. WRITE Master & State sheets to Final_Advocates_Master.xlsx
    master_excel_path = os.path.join(workspace_dir, "Final_Advocates_Master.xlsx")
    
    def normalize_sheet_name(st):
        if st == "NA" or not st:
            return "Unknown State"
        return st
        
    df_master['State_Normalized'] = df_master['State'].apply(normalize_sheet_name)
    
    print("Writing Final_Advocates_Master.xlsx...")
    with pd.ExcelWriter(master_excel_path, engine='openpyxl') as writer:
        df_master[STANDARD_COLUMNS].to_excel(writer, sheet_name='All Council', index=False)
        
        states = df_master['State_Normalized'].unique()
        states_sorted = sorted([s for s in states if s != 'Unknown State'])
        if 'Unknown State' in states:
            states_sorted.append('Unknown State')
            
        for state in states_sorted:
            df_state = df_master[df_master['State_Normalized'] == state][STANDARD_COLUMNS]
            if len(df_state) > 0:
                sheet_name = state[:30]
                df_state.to_excel(writer, sheet_name=sheet_name, index=False)
                print(f"  Wrote sheet: {sheet_name} ({len(df_state)} records)")
                
    # 7. WRITE Duplicate_Records_Report.xlsx
    dup_excel_path = os.path.join(workspace_dir, "Duplicate_Records_Report.xlsx")
    print("Writing Duplicate_Records_Report.xlsx...")
    if duplicate_report_rows:
        df_dup = pd.DataFrame(duplicate_report_rows)
    else:
        df_dup = pd.DataFrame(columns=['Duplicate Group ID', 'Name', 'Matching Keys Used', 'Source File Names', 'Number of Records Merged'])
    df_dup.to_excel(dup_excel_path, index=False)
    
    # 8. WRITE Merge_Summary.txt
    summary_path = os.path.join(workspace_dir, "Merge_Summary.txt")
    print("Writing Merge_Summary.txt...")
    
    total_files = len(files_to_process)
    total_before = n
    total_after = len(merged_records)
    duplicates_removed = total_before - total_after
    num_states = len(states_sorted)
    
    missing_er = sum(df_master['ER No'] == 'NA')
    missing_mobile = sum(df_master['Mobile No'] == 'NA')
    missing_email = sum(df_master['Email ID'] == 'NA')
    
    summary_text = f"""Total input files processed: {total_files}
Total records before merging: {total_before}
Duplicate records removed: {duplicates_removed}
Final unique advocates: {total_after}
Number of state sheets created: {num_states}
Records with missing ER No: {missing_er}
Records with missing Mobile No: {missing_mobile}
Records with missing Email ID: {missing_email}
Processing completion status: Completed Successfully
"""
    with open(summary_path, 'w') as f_sum:
        f_sum.write(summary_text)
        
    print("Merge Completed Successfully!")
    print(summary_text)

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

def merge_group_records(idx_list, raw_records):
    merged = {}
    for field in ['Name', 'ER No', 'State', 'District', 'Taluka', 'Address', 'Mobile No', 'Email ID', 'Bar Council Name', 'Bar Association Name', 'Practice Area']:
        best_val = "NA"
        for idx in idx_list:
            val = raw_records[idx][field]
            if val != "NA" and val != "":
                if best_val == "NA":
                    best_val = val
                else:
                    if len(val) > len(best_val):
                        best_val = val
        merged[field] = best_val
        
    sources = set()
    for idx in idx_list:
        sources.add(raw_records[idx]['Source File Name'])
    merged['Source File Name'] = ";".join(sorted(list(sources)))
    return merged

def get_matching_keys_for_report(idx_list, raw_records):
    keys = []
    er_vals = set(normalize_er(raw_records[idx]['ER No']) for idx in idx_list if normalize_er(raw_records[idx]['ER No']))
    if len(er_vals) == 1:
        keys.append("ER No")
    mob_vals = set(normalize_phone_single(raw_records[idx]['Mobile No']) for idx in idx_list if normalize_phone_single(raw_records[idx]['Mobile No']))
    if len(mob_vals) == 1:
        keys.append("Mobile No")
    email_vals = set(normalize_email_single(raw_records[idx]['Email ID']) for idx in idx_list if normalize_email_single(raw_records[idx]['Email ID']))
    if len(email_vals) == 1:
        keys.append("Email ID")
    addr_vals = set(normalize_address_prefix(raw_records[idx]['Address']) for idx in idx_list if normalize_address_prefix(raw_records[idx]['Address']))
    if len(addr_vals) == 1:
        keys.append("Address")
    dist_vals = set(normalize_simple(raw_records[idx]['District']) for idx in idx_list if normalize_simple(raw_records[idx]['District']))
    if len(dist_vals) == 1:
        keys.append("District")
    bc_vals = set(normalize_simple(raw_records[idx]['Bar Council Name']) for idx in idx_list if normalize_simple(raw_records[idx]['Bar Council Name']))
    if len(bc_vals) == 1:
        keys.append("Bar Council Name")
    ba_vals = set(normalize_simple(raw_records[idx]['Bar Association Name']) for idx in idx_list if normalize_simple(raw_records[idx]['Bar Association Name']))
    if len(ba_vals) == 1:
        keys.append("Bar Association Name")
    if not keys:
        keys.append("Name Similarity")
    return "; ".join(keys)

if __name__ == '__main__':
    main()
