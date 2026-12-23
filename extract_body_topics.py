import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

def find_topic_content(title, max_len=3000):
    # Search for <h1, <h2, or <h3 with title
    pattern = re.compile(r'<h[1-4][^>]*>\s*' + re.escape(title) + r'\s*</h[1-4]>', re.IGNORECASE)
    matches = list(pattern.finditer(html))
    if not matches:
        return f'Not found as heading: {title}'
    # Return content after the last match (body section, not TOC)
    m = matches[-1]
    snippet = html[m.start(): m.start() + max_len]
    clean = re.sub(r'<[^>]+>', ' ', snippet)
    clean = ' '.join(clean.split())
    return clean

topics = [
    'Getting a list of storage systems',
    'Getting information about a specific storage system',
    'Getting volume information',
    'Creating a volume',
    'Deleting a volume',
    'Getting pool information',
    'Creating a pool',
    'Getting information about parity groups',
    'Creating a parity group',
    'Getting information about host groups or iSCSI targets',
    'Creating a host group or an iSCSI target',
    'Setting the LU path',
    'Getting a list of job information',
    'Getting job information',
    'Getting information about Thin Image pairs',
    'Creating a Thin Image pair',
    'Creating a pair (TrueCopy, Universal Replicator, or global-active device)'
]

with open(r'e:\VSP5600\api_topic_contents.txt', 'w', encoding='utf-8') as out:
    for t in topics:
        res = find_topic_content(t, 2500)
        out.write(f'=== {t} ===\n{res}\n\n')

print('Wrote actual topic contents to api_topic_contents.txt')
