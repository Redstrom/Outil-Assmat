"""Analyseur de profondeur de braces pour le script principal de admin.html"""
import re
import sys

with open('app/frontend/admin.html', encoding='utf-8') as f:
    html = f.read()
m = re.search(r'<script>(.*?)</script>', html, re.DOTALL)
script = m.group(1)
print(f'Script length: {len(script)} chars, {script.count(chr(10))+1} lines')

depth = 0
in_string = None
in_template = False
in_template_expr = 0  # depth inside template string
in_comment = None  # 'line', 'block'
i = 0
last_open_pos = []
last_close_pos = []
char_to_line = [0]  # char offset of line 1
for c in script:
    if c == '\n':
        char_to_line.append(len(char_to_line) and char_to_line[-1] + 1)

def pos_to_line(pos):
    return script[:pos].count('\n') + 1

errors = []
while i < len(script):
    c = script[i]
    nxt = script[i+1] if i+1 < len(script) else ''
    if in_comment == 'line':
        if c == '\n':
            in_comment = None
    elif in_comment == 'block':
        if c == '*' and nxt == '/':
            in_comment = None
            i += 2
            continue
    elif in_string:
        if c == '\\':
            i += 2
            continue
        if c == in_string:
            in_string = None
    elif in_template:
        if in_template_expr == 0:
            if c == '\\':
                i += 2
                continue
            if c == '`':
                in_template = False
            elif c == '$' and nxt == '{':
                in_template_expr = 1
                i += 2
                continue
        else:
            # inside template expression
            if c == '{':
                depth += 1
                last_open_pos.append(i)
            elif c == '}':
                depth -= 1
                last_close_pos.append(i)
                if depth < 0:
                    errors.append(f'Extra closing brace at line {pos_to_line(i)}, pos {i}, context: {script[max(0,i-50):i+50]!r}')
                    depth = 0
                if depth < in_template_expr - 1:
                    in_template_expr = depth + 1
                elif c == '}' and depth == in_template_expr - 1:
                    # closing the template expression
                    in_template_expr = 0
                    i += 1
                    continue
    else:
        if c == '/' and nxt == '/':
            in_comment = 'line'
            i += 2
            continue
        if c == '/' and nxt == '*':
            in_comment = 'block'
            i += 2
            continue
        if c in ('"', "'"):
            in_string = c
        elif c == '`':
            in_template = True
        elif c == '{':
            depth += 1
            last_open_pos.append(i)
        elif c == '}':
            depth -= 1
            last_close_pos.append(i)
            if depth < 0:
                errors.append(f'Extra closing brace at line {pos_to_line(i)}, pos {i}, context: {script[max(0,i-50):i+50]!r}')
                depth = 0
    i += 1

print(f'Final depth: {depth}')
print(f'Errors: {len(errors)}')
for e in errors[:5]:
    print(f'  {e}')

# print the last open positions
if last_open_pos:
    last = last_open_pos[-1]
    print(f'Last unclosed {{ at line {pos_to_line(last)}: ...{script[max(0,last-50):last+50]!r}...')
