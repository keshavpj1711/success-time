import re, html, json, os

ROOT = '/home/nightfury/myStuff/testing-random/Placement_JD_2025_2026'
RAW_ROWS = os.path.join(ROOT, 'tools', 'raw_rows.json')
JD_DIR = os.path.join(ROOT, 'JDs_Phase2')
OUT = os.path.join(ROOT, 'data.js')

# Approximate flat conversion rates to INR, used only to make the numeric
# sliders comparable across currencies. These are NOT live/precise rates —
# just enough to rank a foreign-currency posting alongside rupee ones. The
# UI always displays the figure exactly as the company filed it (ctcRaw),
# never a converted amount.
FX_TO_INR = {
    'USD': 90.0,
    'EUR': 98.0,
    'EURO': 98.0,
    'GBP': 112.0,
    'JPY': 0.60,
}


def load_base_rows():
    with open(RAW_ROWS, encoding='utf-8') as f:
        return json.load(f)


def detect_currency(raw):
    # e.g. "8186180 JPY", "108810 GBP", "135879 EURO", "150000 USD"
    m = re.fullmatch(r'([\d.]+)\s*([A-Z]{3,5})', (raw or '').strip())
    if not m:
        return None, None
    code = m.group(2)
    if code not in FX_TO_INR:
        return None, None
    return float(m.group(1)), code


def parse_ctc(raw):
    """Returns CTC in LPA (lakhs per annum), converting foreign currencies
    to an INR-lakhs equivalent for filtering purposes only."""
    m = re.fullmatch(r'([\d.]+)\s*LPA', (raw or '').strip())
    if m:
        return float(m.group(1))
    amount, code = detect_currency(raw)
    if amount is not None:
        return round(amount * FX_TO_INR[code] / 100000, 2)
    return None


FIELD_RE = {
    'gross': r'Gross \(per Annum\)',
    'fixedTakeHome': r'Fixed Take Home Salary \(per Annum\)',
    'baseSalary': r'Base Salary',
    'firstYearCtc': r'1st Year CTC',
    'bonds': r'Bonds',
    'pwd': r'Is the position also open to PwD/ DAP\?',
    'cgpaCriteria': r'Is there a CGPA Criteria\?',
    'cgpaRaw': r'If Yes, minimum CGPA required',
    'backlogRaw': r'Backlog Eligibility',
    'shortlist': r'Shortlist from resumes',
    'writtenTest': r'Written Test',
    'writtenTestMode': r'If Yes, Mode',
}

FIELD_PATTERNS = {
    k: re.compile(r'<div>' + v + r'\s*:</div>\s*</div>\s*<div class="col-xs-3">\s*<div><b>([^<]*)</b>')
    for k, v in FIELD_RE.items()
}


def parse_num_field(raw, fx_rate):
    """Parses a salary-breakdown figure. These fields are filed in whatever
    currency the posting's CTC is in (no per-field currency label), so a
    posting-level fx_rate (None for INR) is applied to normalize to INR."""
    raw = (raw or '').strip()
    if not raw:
        return None
    try:
        v = float(raw)
    except ValueError:
        return None
    # 0 on these fields means "not filled in", not a real zero salary —
    # treat the same as blank so it doesn't skew the sliders.
    if v == 0:
        return None
    if fx_rate is not None:
        return round(v * fx_rate, 2)
    # INR postings only: some forms were filled in LPA (e.g. "17") instead
    # of full rupee figures (e.g. "1700000"). No real annual salary is under
    # 1000 rupees, so treat sub-1000 values as LPA and rescale.
    if v < 1000:
        v = v * 100000
    return v


def parse_cgpa(raw):
    raw = (raw or '').strip()
    if not raw:
        return None
    if len(raw) > 20:
        return None
    try:
        v = float(raw)
    except ValueError:
        m = re.match(r'^([\d.]+)', raw)
        if not m:
            return None
        try:
            v = float(m.group(1))
        except ValueError:
            return None
    if v > 10:
        return None
    return v


BACKLOG_MAP = {
    'No': 'Not Eligible', 'NA': 'Not Specified', 'Yes': 'Eligible', '0': 'Not Specified',
    'NO': 'Not Eligible', 'no': 'Not Eligible', 'yes': 'Eligible', 'No Backlog': 'Not Eligible',
    'Eligible': 'Eligible', 'No active backlogs': 'Not Eligible', 'No Backlogs': 'Not Eligible',
    'No backlogs': 'Not Eligible', 'NOT ALLOWED': 'Not Eligible', 'No Active Backlogs': 'Not Eligible',
    'No backlog': 'Not Eligible', 'No Backlog allowed': 'Not Eligible', 'Not eligible': 'Not Eligible',
    'ok': 'Eligible', 'NO ACTIVE BACKLOG': 'Not Eligible', 'No Backlogs allowed': 'Not Eligible',
    '2026': 'Not Specified', 'No current backlog': 'Not Eligible', 'YES': 'Eligible',
    'No standing backlog/arrears': 'Not Eligible', 'Yes, No Backlogs': 'Not Eligible',
    'No active backlog': 'Not Eligible', 'Graduated or graduation by 2026': 'Not Specified',
    'No Active Backlog': 'Not Eligible', 'Na': 'Not Specified', 'No history of backlogs.': 'Not Eligible',
    'N/A': 'Not Specified', 'no backlog': 'Not Eligible', 'na': 'Not Specified', '8': 'Not Specified',
    'No existing backlogs': 'Not Eligible', 'No backlog at the time of selection': 'Not Eligible',
    'Based on the candidates capability': 'Not Specified', 'yes , no current backlogs': 'Not Eligible',
    '2025': 'Not Specified', '10': 'Not Specified', 'Should not be a year down': 'Not Specified',
    'no backlog allowed': 'Not Eligible', 'None': 'Not Specified', 'Conditional': 'Not Specified',
    'Yes, no backlogs': 'Not Eligible', 'Ok': 'Eligible', 'Backlogs not allowed': 'Not Eligible',
    'Candidates with active backlog are not eligible': 'Not Eligible', '20': 'Not Specified',
    'Maybe': 'Not Specified', 'Not Eligible': 'Not Eligible',
    'Candidates must have cleared all academic backlogs at the time of application.': 'Not Eligible',
    'NO Backlogs': 'Not Eligible',
    'yes Backlog must be cleared within the graduation year': 'Not Eligible',
    'No backlog candidates': 'Not Eligible', 'no backlogs ( active or passive)': 'Not Eligible',
    'Not allowed': 'Not Eligible', 'Y': 'Eligible',
    'yes, academic records in good standing': 'Eligible', 'No active backlogs allowed': 'Not Eligible',
    'Yes allowed': 'Eligible',
    'One Backlog is allowed at the time of the Online Assessment. Candidates are expected to clear the backlogs along with final semester.': 'Eligible',
    'NO backlog': 'Not Eligible', 'NO active backlog': 'Not Eligible',
    'No active backlog in current degree': 'Not Eligible',
    'No active backlogs till the time of interview.': 'Not Eligible',
    'No backlogs (past/cleared or live/current) during B.E./ B.Tech / B.Arch Course. All subjects/papers (including but not limited to; core, non-core / electives & labs) should be cleared in the first attempt only. Any subject/paper appeared and not cleared in the first attempt is considered a backlog.': 'Not Eligible',
    'No existing Backlogs': 'Not Eligible', 'Candidates must not have any backlogs.': 'Not Eligible',
    '100': 'Not Specified', 'Backlog - not eligible': 'Not Eligible', '7': 'Not Specified',
    'No Backlog, everything should be clear.': 'Not Eligible', '-': 'Not Specified',
    '': 'Not Specified',
}


def normalize_backlog(raw):
    raw = (raw or '').strip()
    return BACKLOG_MAP.get(raw, 'Not Specified')


def normalize_yn(raw):
    raw = (raw or '').strip().lower()
    if raw == 'yes':
        return 'Yes'
    if raw == 'no':
        return 'No'
    return None


def parse_jd(href):
    path = os.path.join(ROOT, href)
    with open(path, encoding='utf-8', errors='ignore') as f:
        t = f.read()
    out = {}
    for k, pat in FIELD_PATTERNS.items():
        m = pat.search(t)
        out[k] = html.unescape(m.group(1)).strip() if m else None
    return out


def main():
    base_rows = load_base_rows()
    records = []
    for row in base_rows:
        jd = parse_jd(row['href'])
        cgpaCriteria = normalize_yn(jd['cgpaCriteria'])
        amount, code = detect_currency(row['ctcRaw'])
        fx_rate = FX_TO_INR[code] if code else None
        record = {
            'company': row['company'],
            'role': row['role'],
            'ctcRaw': row['ctcRaw'],
            'ctc': parse_ctc(row['ctcRaw']),
            'ctcCurrency': code or 'INR',
            'cvOpenDate': row['cvOpenDate'],
            'cvOpenTime': row['cvOpenTime'],
            'deadlineDate': row['deadlineDate'],
            'deadlineTime': row['deadlineTime'],
            'href': row['href'],
            'gross': parse_num_field(jd['gross'], fx_rate),
            'fixedTakeHome': parse_num_field(jd['fixedTakeHome'], fx_rate),
            'baseSalary': parse_num_field(jd['baseSalary'], fx_rate),
            'firstYearCtc': parse_num_field(jd['firstYearCtc'], fx_rate),
            'bonds': normalize_yn(jd['bonds']),
            'pwd': normalize_yn(jd['pwd']),
            'cgpaCriteria': cgpaCriteria,
            'cgpa': parse_cgpa(jd['cgpaRaw']),
            'backlog': normalize_backlog(jd['backlogRaw']),
            'shortlist': normalize_yn(jd['shortlist']),
            'writtenTest': normalize_yn(jd['writtenTest']),
            'writtenTestMode': jd['writtenTestMode'] if jd['writtenTestMode'] in ('Online', 'Offline') else None,
        }
        records.append(record)

    print('total records:', len(records))
    ctc_vals = [r['ctc'] for r in records if r['ctc'] is not None]
    cgpa_vals = [r['cgpa'] for r in records if r['cgpa'] is not None]
    print('ctc range:', min(ctc_vals), max(ctc_vals), 'missing ctc:', len(records) - len(ctc_vals))
    print('cgpa range:', min(cgpa_vals), max(cgpa_vals), 'missing cgpa (incl No-criteria):', len(records) - len(cgpa_vals))
    for f in ['gross', 'fixedTakeHome', 'baseSalary', 'firstYearCtc']:
        vals = [r[f] for r in records if r[f] is not None]
        print(f, 'range:', min(vals), max(vals), 'missing:', len(records) - len(vals))
    from collections import Counter
    print('backlog buckets:', Counter(r['backlog'] for r in records))
    print('cgpaCriteria:', Counter(r['cgpaCriteria'] for r in records))
    print('bonds:', Counter(r['bonds'] for r in records))
    print('pwd:', Counter(r['pwd'] for r in records))
    print('shortlist:', Counter(r['shortlist'] for r in records))
    print('writtenTest:', Counter(r['writtenTest'] for r in records))
    print('writtenTestMode:', Counter(r['writtenTestMode'] for r in records))
    print('ctcCurrency:', Counter(r['ctcCurrency'] for r in records))

    with open(OUT, 'w', encoding='utf-8') as f:
        f.write('// Auto-generated by tools/build_data.py from tools/raw_rows.json +\n')
        f.write('// JDs_Phase2/*.html — do not hand-edit, re-run the script instead.\n')
        f.write('const jobData = ')
        f.write(json.dumps(records, ensure_ascii=False, indent=None))
        f.write(';\n')
    print('wrote', OUT)


if __name__ == '__main__':
    main()
