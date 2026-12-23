import pypdf
import re

reader = pypdf.PdfReader(r'e:\VSP5600\Virtual Storage Platform Block Storage REST API Reference.pdf')
print(f'Total pages: {len(reader.pages)}')

# Extract page titles, endpoints, and VSP 5000 applicability notes
all_pages_summary = []
current_section = "Start"

for idx, page in enumerate(reader.pages):
    txt = page.extract_text()
    lines = [l.strip() for l in txt.split('\n') if l.strip()]
    if not lines:
        continue
    
    first_line = lines[0]
    
    # Check if page has an API request line
    req_match = re.search(r'(GET|POST|PATCH|DELETE|PUT)\s+([^\s\n\r]+)', txt)
    req_str = f"{req_match.group(1)} {req_match.group(2)}" if req_match else ""
    
    # Check if page mentions VSP 5000 / 5600
    vsp5k = 'VSP 5000' in txt or '5600' in txt
    
    # Check if page has execution permission
    perm_match = re.search(r'Execution\s+Permission\s+([^\n\r]+)', txt)
    perm_str = perm_match.group(1).strip() if perm_match else ""
    
    all_pages_summary.append({
        'page': idx + 1,
        'first_line': first_line,
        'req': req_str,
        'vsp5k': vsp5k,
        'perm': perm_str
    })

with open(r'e:\VSP5600\pdf_all_pages_index.txt', 'w', encoding='utf-8') as out:
    for p in all_pages_summary:
        if p['req'] or p['vsp5k'] or p['perm']:
            out.write(f"Page {p['page']}: {p['first_line']} | REQ: {p['req']} | PERM: {p['perm']} | VSP5K: {p['vsp5k']}\n")

print('Wrote all pages summary to pdf_all_pages_index.txt')
