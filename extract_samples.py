import re

with open(r'e:\VSP5600\rest_api_extracted.html', 'r', encoding='utf-8', errors='ignore') as f:
    html = f.read()

def extract_api_details(topic_title, max_len=4000):
    idx = html.find(topic_title)
    if idx == -1:
        return f'Topic {topic_title} not found'
    snippet = html[idx: idx + max_len]
    clean = re.sub(r'<[^>]+>', ' ', snippet)
    clean = ' '.join(clean.split())
    return clean

topics = [
    'Creating a volume',
    'Creating a pool',
    'Creating a parity group',
    'Creating a host group or an iSCSI target',
    'Setting the LU path',
    'Getting a list of job information',
    'Getting job information',
    'Locking a Resource Group'
]

with open(r'e:\VSP5600\rest_api_samples.txt', 'w', encoding='utf-8') as out:
    for t in topics:
        res = extract_api_details(t, 2500)
        out.write(f'=== {t} ===\n{res}\n\n')

print('Wrote samples to rest_api_samples.txt')
