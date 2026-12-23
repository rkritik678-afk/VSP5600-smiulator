import pypdf
import re

reader = pypdf.PdfReader(r'e:\VSP5600\Virtual Storage Platform Block Storage REST API Reference.pdf')
print(f'Total pages: {len(reader.pages)}')

endpoints = []
for idx, page in enumerate(reader.pages):
    txt = page.extract_text()
    matches = re.findall(r'(GET|POST|PATCH|DELETE|PUT)\s+(base-URL[^\s\n\r]+)', txt)
    if matches:
        for m, u in matches:
            # clean trailing punctuation
            u_clean = u.rstrip('.,;:')
            endpoints.append({'page': idx + 1, 'method': m, 'url': u_clean})

print(f'Total request line matches found: {len(endpoints)}')

unique_eps = {}
for ep in endpoints:
    key = f"{ep['method']} {ep['url']}"
    if key not in unique_eps:
        unique_eps[key] = []
    unique_eps[key].append(ep['page'])

with open(r'e:\VSP5600\rest_endpoints_list.txt', 'w', encoding='utf-8') as f:
    for key, pages in sorted(unique_eps.items()):
        f.write(f'{key}  (Pages: {pages[:5]})\n')

print(f'Unique endpoints count: {len(unique_eps)}')
