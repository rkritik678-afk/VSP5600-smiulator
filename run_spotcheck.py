import pypdf, re

tc_reader = pypdf.PdfReader('TrueCopy® User Guide.pdf')
print(f'TrueCopy pages: {len(tc_reader.pages)}')

def check_tc(p_num, pattern):
    text = tc_reader.pages[p_num - 1].extract_text() or ''
    m = re.search(pattern, text, re.IGNORECASE)
    matched_lines = [l.strip() for l in text.split('\n') if re.search(pattern, l, re.IGNORECASE)]
    return (bool(m), matched_lines, text)

print("=== SPOTCHECKS 1-11: SSB CODES ===")
ssb_checks = [
    (1, 129, r'B920'),
    (2, 129, r'B934'),
    (3, 130, r'B93B|B941'),
    (4, 130, r'B945|B97C'),
    (5, 130, r'B994'),
    (6, 146, r'B992'),
    (7, 146, r'B9E0'),
    (8, 147, r'B96D'),
    (9, 139, r'C3B9'),
    (10, 142, r'CB9E'),
    (11, 128, r'D004'),
]

for idx, p_num, pat in ssb_checks:
    found, lines, full_text = check_tc(p_num, pat)
    print(f"#{idx} P.{p_num} '{pat}': {'MATCH' if found else 'MISMATCH'}")
    for l in lines[:3]:
        print(f"   -> {l[:120]}")

print("\n=== SPOTCHECKS 12-16: NUMERICAL LIMITS IN TRUECOPY ===")
num_checks = [
    (12, 13, r'65,?280|65,?279|maximum number of pairs'),
    (13, 71, r'RIO MIH|10|100|15'),
    (13, 96, r'RIO MIH|10|100|15'),
    (14, 71, r'Blocked Path Monitoring|40|45'),
    (14, 72, r'Blocked Path Monitoring|40|45'),
    (15, 7, r'Initial Copy Activities|512|64|16'),
    (15, 72, r'Initial Copy Activities|512|64|16'),
    (16, 51, r'127|4,?096'),
]

for idx, p_num, pat in num_checks:
    found, lines, full_text = check_tc(p_num, pat)
    print(f"#{idx} P.{p_num} '{pat}': {'MATCH' if found else 'MISMATCH'}")
    for l in lines[:3]:
        print(f"   -> {l[:120]}")

print("\n=== SPOTCHECKS 17-19: REST API DOC ===")
with open('all_rest_operations.txt', 'r', encoding='utf-8') as f:
    rest_text = f.read()

# Check 17: Storage Device ID prefix 900000 for 5600/5600H (p.6 of REST API Ref)
with open('rest_core_concepts.txt', 'r', encoding='utf-8') as f:
    rest_core = f.read()

print("Check 17 (prefix 900000):", "MATCH" if '900000' in rest_core else "MISMATCH")
for l in [l for l in rest_core.split('\n') if '900000' in l or 'VSP 5600' in l][:5]:
    print("   ->", l.strip()[:120])

print("Check 18 (Detailed API 90-09-32 or later):", "MATCH" if '90-09-32' in rest_core else "MISMATCH")
for l in [l for l in rest_core.split('\n') if '90-09-32' in l][:5]:
    print("   ->", l.strip()[:120])

print("Check 19 (Simple API not supported on VSP 5000):")
for l in [l for l in rest_core.split('\n') if 'Simple API' in l or 'VSP One' in l][:5]:
    print("   ->", l.strip()[:120])

print("\n=== SPOTCHECK 20: horctakeover OPTIONS in CCI ===")
with open('pair_commands_full.txt', 'r', encoding='utf-8') as f:
    cci_text = f.read()

m_horc = re.findall(r'horctakeover[^\n\r]+', cci_text)
print("horctakeover occurrences in CCI ref:")
for h in m_horc[:10]:
    print("   ->", h)
