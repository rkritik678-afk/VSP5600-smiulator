import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

# Find all occurrences of <div class="operation-container...">
container_matches = list(re.finditer(r'<div class="operation-container[^"]*">(.*?)</div>\s*</div>', html, re.DOTALL | re.IGNORECASE))
print(f'Total containers: {len(container_matches)}')

all_details = []
for idx, m in enumerate(container_matches):
    content = m.group(1)
    # Find preceding heading
    start_pos = max(0, m.start() - 500)
    preceding = html[start_pos:m.start()]
    h_match = re.findall(r'<h[1-4][^>]*>(.*?)</h[1-4]>', preceding, re.DOTALL | re.IGNORECASE)
    title = re.sub(r'<[^>]+>', '', h_match[-1]).strip() if h_match else f'Operation {idx+1}'
    
    clean_text = re.sub(r'<[^>]+>', ' ', content)
    clean_text = ' '.join(clean_text.split())
    
    # Search for Request Line
    req_match = re.search(r'Request\s+Line\s+(GET|POST|PATCH|DELETE|PUT)\s+([^\s]+)', clean_text, re.IGNORECASE)
    req_line = f"{req_match.group(1).upper()} {req_match.group(2)}" if req_match else "NO_REQ_LINE"
    
    # Search for Execution Permission
    perm_match = re.search(r'Execution\s+Permission\s+(.*?)(?:Request|Query|Status|Object|Body)', clean_text, re.IGNORECASE)
    perm = perm_match.group(1).strip() if perm_match else "None"
    
    all_details.append({
        'idx': idx + 1,
        'title': title,
        'req_line': req_line,
        'perm': perm,
        'text': clean_text
    })

with open(r'e:\VSP5600\clean_operations_list.txt', 'w', encoding='utf-8') as out:
    for d in all_details:
        out.write(f"[{d['idx']}] {d['req_line']} | {d['title']}\n")
        out.write(f"    Permission: {d['perm']}\n")
        out.write(f"    Sample: {d['text'][:300]}\n\n")

print('Wrote clean operations list to clean_operations_list.txt')
