import re

with open(r'e:\VSP5600\all_rest_operations.txt', 'r', encoding='utf-8') as f:
    text = f.read()

ops = text.split('=== [')
print(f'Total ops sections: {len(ops) - 1}')

parsed_ops = []
for op_text in ops[1:]:
    lines = op_text.strip().split('\n')
    header_line = lines[0] # e.g. "1] Getting setting information for server management ==="
    body = ' '.join(lines[1:])
    
    # Extract Title
    title_match = re.search(r'^\d+\]\s*(.*?)\s*===', header_line)
    title = title_match.group(1) if title_match else header_line
    
    # Extract Request Line
    req_line_match = re.search(r'Request Line\s+(GET|POST|PATCH|DELETE|PUT)\s+([^\s]+)', body)
    method = req_line_match.group(1) if req_line_match else 'UNKNOWN'
    endpoint = req_line_match.group(2) if req_line_match else 'UNKNOWN'
    
    # Extract Execution Permission
    perm_match = re.search(r'Execution Permission\s+(.*?)(?:Request Line|Request Headers|Request Message|Status codes)', body)
    permission = perm_match.group(1).strip() if perm_match else 'None'
    
    is_simple = '/simple/' in endpoint or 'Simple API' in body
    
    parsed_ops.append({
        'title': title,
        'method': method,
        'endpoint': endpoint,
        'permission': permission,
        'is_simple': is_simple,
        'body_sample': body[:400]
    })

with open(r'e:\VSP5600\parsed_rest_catalog.txt', 'w', encoding='utf-8') as out:
    for idx, op in enumerate(parsed_ops):
        out.write(f"[{idx+1}] {op['method']} {op['endpoint']}\n")
        out.write(f"    Title: {op['title']}\n")
        out.write(f"    Permission: {op['permission']}\n")
        out.write(f"    API Type: {'Simple API (VSP One B only)' if op['is_simple'] else 'Detailed API (Applies to VSP 5000)'}\n\n")

print('Wrote parsed catalog to parsed_rest_catalog.txt')
