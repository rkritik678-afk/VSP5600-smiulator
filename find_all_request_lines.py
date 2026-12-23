import pypdf
import re

reader = pypdf.PdfReader(r'e:\VSP5600\Virtual Storage Platform Block Storage REST API Reference.pdf')

# Let's search for lines containing 'Request Line' or HTTP methods followed by a path starting with '/'
all_endpoints = []
for p_idx, page in enumerate(reader.pages):
    txt = page.extract_text()
    if 'Request Line' in txt or 'Request line' in txt or 'RequestLine' in txt:
        # extract lines after Request Line
        lines = txt.split('\n')
        for i, l in enumerate(lines):
            if 'Request Line' in l or 'Request line' in l:
                # get next 3 lines
                snippet = ' '.join(lines[i:i+4])
                all_endpoints.append((p_idx + 1, snippet))

print(f'Total Request Line occurrences: {len(all_endpoints)}')
with open(r'e:\VSP5600\all_request_lines.txt', 'w', encoding='utf-8') as f:
    for page_num, snippet in all_endpoints:
        f.write(f'Page {page_num}: {snippet}\n\n')

print('Wrote to all_request_lines.txt')
