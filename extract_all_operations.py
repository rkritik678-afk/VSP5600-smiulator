import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

# Find all operations
# Pattern: <h2><a ...>(.*?)</a></h2>\s*<div>\s*<div class="operation-container
op_pattern = re.compile(r'<h[1-3][^>]*><a[^>]*>(.*?)</a></h[1-3]>\s*<div>\s*<div class="operation-container[^"]*">(.*?)</div>\s*</div>', re.DOTALL | re.IGNORECASE)

matches = list(op_pattern.finditer(html))
print(f'Total operation containers found: {len(matches)}')

extracted_ops = []
for m in matches:
    title = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    content = m.group(2)
    # clean HTML
    clean_content = re.sub(r'<[^>]+>', ' ', content)
    clean_content = ' '.join(clean_content.split())
    extracted_ops.append({'title': title, 'raw': clean_content})

print(f'Extracted {len(extracted_ops)} operations.')

with open(r'e:\VSP5600\all_rest_operations.txt', 'w', encoding='utf-8') as out:
    for idx, op in enumerate(extracted_ops):
        out.write(f"=== [{idx+1}] {op['title']} ===\n")
        out.write(op['raw'][:1500] + '\n\n')

print('Wrote all extracted operations to all_rest_operations.txt')
