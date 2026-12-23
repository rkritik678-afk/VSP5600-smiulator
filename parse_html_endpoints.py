import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

# Find all request lines in HTML
req_lines = re.findall(r'(GET|POST|PATCH|DELETE|PUT)\s+(base-URL[^\s<\"\']+)', html)
print(f'Total request lines from HTML: {len(req_lines)}')

unique = {}
for m, u in req_lines:
    u = u.rstrip('.,;:')
    key = f'{m} {u}'
    unique[key] = unique.get(key, 0) + 1

with open(r'e:\VSP5600\html_endpoints.txt', 'w', encoding='utf-8') as out:
    for k in sorted(unique.keys()):
        out.write(f'{k} (count: {unique[k]})\n')

print(f'Unique endpoints from HTML: {len(unique)}')
