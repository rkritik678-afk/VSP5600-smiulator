import re

with open('ur_ssb_extracted.txt', 'r', encoding='utf-8') as f:
    text = f.read()

pages = text.split('=== PAGE ')

current_ssb1 = "UNKNOWN"
entries = []

for p in pages[1:]:
    p_num = int(p.split(' ===\n')[0])
    content = p.split(' ===\n', 1)[1]
    
    # Check if SSB1 header appears
    ssb1_matches = re.findall(r'CCI error codes for (?:Universal Replicator|UR):?\s*SSB1\s*=\s*([^\n\r]+)', content)
    
    lines = content.split('\n')
    for idx, l in enumerate(lines):
        m_ssb1 = re.search(r'CCI error codes for (?:Universal Replicator|UR):?\s*SSB1\s*=\s*([^\n\r]+)', l)
        if m_ssb1:
            current_ssb1 = m_ssb1.group(1).strip()
        
        # Check for SSB2 code pattern like "2E20", "EA80", "EB01", "B901", etc. at line start
        m_ssb2 = re.match(r'^([0-9A-Fa-f]{4})\s+(.*)', l.strip())
        if m_ssb2:
            code = m_ssb2.group(1)
            desc = m_ssb2.group(2)
            # collect next lines of description if they don't start with a new code
            next_idx = idx + 1
            while next_idx < len(lines) and lines[next_idx].strip() and not re.match(r'^[0-9A-Fa-f]{4}\s+', lines[next_idx].strip()) and not lines[next_idx].startswith('===') and not 'CCI error codes' in lines[next_idx] and not 'Error code' in lines[next_idx]:
                desc += " " + lines[next_idx].strip()
                next_idx += 1
            entries.append((p_num, current_ssb1, code, desc))

print(f"Extracted {len(entries)} SSB entries.")
with open('ur_ssb_parsed.txt', 'w', encoding='utf-8') as out:
    for p_num, ssb1, ssb2, desc in entries:
        out.write(f"P.{p_num} | SSB1: {ssb1} | SSB2: {ssb2} | Desc: {desc}\n")

print("Saved to ur_ssb_parsed.txt")
