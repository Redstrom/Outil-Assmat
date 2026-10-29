"""Use Node.js to parse the JS and find the exact error"""
import subprocess
import os
import re

# First extract the script
with open('app/frontend/admin.html', encoding='utf-8') as f:
    html = f.read()
m = re.search(r'<script>(.*?)</script>', html, re.DOTALL)
script = m.group(1)

# Write to a temp file
js_path = os.path.join(os.environ.get('TEMP', 'C:/Users/Redstrom/AppData/Local/Temp'), 'kilo/extract.js')
with open(js_path, 'w', encoding='utf-8') as f:
    f.write(script)
print(f'Wrote {len(script)} bytes to {js_path}')

# Try parsing with esprima via node
try:
    import esprima
    esprima.parseScript(script)
    print('esprima: OK')
except esprima.Error as e:
    print(f'esprima ERROR: line {e.lineNumber}, col {e.column}, msg: {e.message}')

# Try with acorn (different parser)
acorn_script = f'''
try {{
    require('acorn').parse(require('fs').readFileSync("{js_path.replace(chr(92), "/")}", "utf8"), {{ecmaVersion: 2024, sourceType: "script"}});
    console.log("ACORN OK");
}} catch (e) {{
    console.log("ACORN ERROR:", e.message, "at line", e.loc?.start?.line);
}}
'''
acorn_path = os.path.join(os.environ.get('TEMP', 'C:/Users/Redstrom/AppData/Local/Temp'), 'kilo/test_acorn.js')
with open(acorn_path, 'w', encoding='utf-8') as f:
    f.write(acorn_script)
result = subprocess.run(['node', acorn_path], capture_output=True, text=True)
print(result.stdout)
if result.stderr:
    print('STDERR:', result.stderr)
