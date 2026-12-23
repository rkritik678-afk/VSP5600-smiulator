import re

with open('ur_full_text.txt', 'r', encoding='utf-8') as f:
    text = f.read()

# Search for state transitions, initial copy pace, split modes, resync modes
pages = text.split('=== PAGE ')

def search_text(pattern):
    print(f"=== SEARCH: {pattern} ===")
    for p in pages[1:]:
        p_num = int(p.split(' ===')[0])
        content = p.split(' ===\n', 1)[1] if ' ===\n' in p else p
        if re.search(pattern, content, re.IGNORECASE):
            print(f"P.{p_num}:")
            for line in content.split('\n'):
                if re.search(pattern, line, re.IGNORECASE):
                    print(f"  {line.strip()}")

search_text(r'Split Mode')
search_text(r'Delta Resync Failure')
search_text(r'horctakeover')
search_text(r'Inflow Control')
search_text(r'Data Overflow Watch')
