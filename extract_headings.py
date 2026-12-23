import re

with open('ur_full_text.txt', 'r', encoding='utf-8') as f:
    text = f.read()

pages = text.split('=== PAGE ')

print(f"Total pages extracted: {len(pages)-1}")

# Let's inspect headings / major topics
headings = []
for p in pages[1:]:
    p_num = int(p.split(' ===')[0])
    p_content = p.split(' ===\n', 1)[1] if ' ===\n' in p else p
    lines = [l.strip() for l in p_content.split('\n') if l.strip()]
    for l in lines[:5]:
        if len(l) < 80 and not l.startswith('http') and not l.startswith('10/') and not l.endswith('/477') and not re.match(r'^\d+$', l):
            headings.append((p_num, l))
            break

print("Found headings sample:")
for p_num, h in headings[:40]:
    print(f"P.{p_num}: {h}")
