"""Find all </ that are NOT </script> in the main script"""
import re

with open('app/frontend/admin.html', encoding='utf-8') as f:
    html = f.read()
m = re.search(r'<script>(.*?)</script>', html, re.DOTALL)
script = m.group(1)

# Find all </ that are NOT </script>
count = 0
for match in re.finditer(r'</(?!script)', script):
    pos = match.start()
    ctx = script[max(0, pos-50):pos+50]
    line = script[:pos].count('\n') + 1
    ctx_safe = ctx.encode('ascii', 'replace').decode('ascii')
    print(f'Line {line}: ...{ctx_safe}...')
    count += 1
    if count > 5:
        break

print(f'\nTotal: {count}+ occurrences')
