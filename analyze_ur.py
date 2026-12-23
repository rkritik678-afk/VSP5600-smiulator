import re

with open('ur_full_text.txt', 'r', encoding='utf-8') as f:
    text = f.read()

pages = text.split('=== PAGE ')

def search_pages(query, max_results=30):
    results = []
    for p in pages[1:]:
        p_num = int(p.split(' ===')[0])
        if re.search(r'\b' + query + r'\b', p, re.IGNORECASE) if not any(c in query for c in '.*+?[]()') else re.search(query, p, re.IGNORECASE):
            results.append(p_num)
    print(f'Query "{query}": found in {len(results)} pages: {results[:max_results]}')
    return results

print("=== SEARCH RESULTS ===")
search_pages('VSP 5600')
search_pages('VSP 5000')
search_pages('VSP 5100')
search_pages('VSP 5200')
search_pages('VSP 5500')
search_pages('VSP G')
search_pages('VSP F')
search_pages('VSP E')
search_pages('journal status')
search_pages('mirror status')
search_pages('pair status')
search_pages('SSB')
search_pages('SIM')
search_pages('PFUL')
search_pages('PFUS')
search_pages('SSWS')
search_pages('PSUS')
search_pages('PSUE')
search_pages('inflow control')
search_pages('overflow watch')
search_pages('delta resync')
search_pages('3DC')
search_pages('path group')
search_pages('consistency group')
search_pages('CCI')
search_pages('REST')
search_pages('microcode')
search_pages('firmware')
