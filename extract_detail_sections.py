import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

# Let's inspect sections in detail
def search_section(keyword, max_chars=3000):
    idx = 0
    results = []
    while True:
        idx = html.find(keyword, idx)
        if idx == -1:
            break
        snippet = html[max(0, idx - 100): min(len(html), idx + max_chars)]
        clean = re.sub(r'<[^>]+>', ' ', snippet)
        clean = ' '.join(clean.split())
        results.append(clean)
        idx += len(keyword) + 100
        if len(results) >= 3:
            break
    return results

print('Testing search_section...')
for item in ['detail/ldevs', 'detail/pools', 'detail/parity-groups', 'detail/ports', 'detail/host-groups', 'detail/luns', 'detail/jobs', 'detail/storages', 'detail/snapshots', 'detail/remote-mirror-copypairs']:
    res = search_section(item, 800)
    print(f'=== {item} ({len(res)} matches) ===')
    if res:
        print(res[0][:300] + '...\n')
