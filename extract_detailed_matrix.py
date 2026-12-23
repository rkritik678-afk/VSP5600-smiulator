import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

# Let's find all detail/ sections in HTML
# In HTML, detail sections are marked like: <h1 class="..."><a ...>detail/ldevs</a></h1> or similar
detail_sections = re.findall(r'<h[1-2][^>]*><a[^>]*>(detail/[^<]+)</a></h[1-2]>', html, re.IGNORECASE)
print(f'Total detail sections: {len(detail_sections)}')
print(detail_sections)

# Find all operations within detail/ sections
# Extract each operation: title, request line, parameters, body, permissions, notes
ops_pattern = re.compile(r'<h[2-3][^>]*><a[^>]*>(.*?)</a></h[2-3]>\s*(?:<div>\s*)?<div class="operation-container[^"]*">(.*?)</div>\s*</div>', re.DOTALL | re.IGNORECASE)

ops = list(ops_pattern.finditer(html))
print(f'Total operations matched: {len(ops)}')

detailed_ops = []
for m in ops:
    title = re.sub(r'<[^>]+>', '', m.group(1)).strip()
    content = m.group(2)
    clean_text = re.sub(r'<[^>]+>', ' ', content)
    clean_text = ' '.join(clean_text.split())
    
    # check if this is simple or detailed
    is_simple = 'simple/' in clean_text or clean_text.startswith('get /simple') or clean_text.startswith('post /simple') or clean_text.startswith('patch /simple') or clean_text.startswith('delete /simple')
    
    req_match = re.search(r'Request\s+Line\s+(GET|POST|PATCH|DELETE|PUT)\s+([^\s]+)', clean_text, re.IGNORECASE)
    req_line = f"{req_match.group(1).upper()} {req_match.group(2)}" if req_match else ""
    if not req_line:
        # check if starts with method
        m_start = re.match(r'^(get|post|patch|delete|put)\s+([^\s]+)', clean_text, re.IGNORECASE)
        if m_start:
            req_line = f"{m_start.group(1).upper()} {m_start.group(2)}"
    
    perm_match = re.search(r'Execution\s+Permission\s+(.*?)(?:Request|Query|Status|Object|Body|None|\.)', clean_text, re.IGNORECASE)
    perm = perm_match.group(1).strip() if perm_match else "None"
    
    detailed_ops.append({
        'title': title,
        'req_line': req_line,
        'perm': perm,
        'is_simple': is_simple,
        'text': clean_text
    })

print(f'Total parsed: {len(detailed_ops)}')
print(f'Simple count: {sum(1 for o in detailed_ops if o["is_simple"])}')
print(f'Detailed count: {sum(1 for o in detailed_ops if not o["is_simple"])}')

with open(r'e:\VSP5600\detailed_ops_extracted.txt', 'w', encoding='utf-8') as out:
    for o in detailed_ops:
        if not o['is_simple']:
            out.write(f"=== {o['req_line']} | {o['title']} ===\n")
            out.write(f"Permission: {o['perm']}\n")
            out.write(f"Content: {o['text'][:600]}\n\n")

print('Wrote detailed operations to detailed_ops_extracted.txt')
