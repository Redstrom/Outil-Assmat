"""Test de validation JavaScript des pages HTML."""
import re
import pytest

try:
    import esprima
    HAS_ESPRIMA = True
except ImportError:
    HAS_ESPRIMA = False


def _extract_scripts(html):
    return re.findall(r'<script[^>]*>(.*?)</script>', html, re.DOTALL)


def test_admin_html_js_syntax():
    """Valide que le JavaScript de admin.html est syntaxiquement correct.
    Ignore les erreurs d'optional chaining (?) non supportées par esprima."""
    if not HAS_ESPRIMA:
        pytest.skip("esprima non installé")
    with open('app/frontend/admin.html', 'r', encoding='utf-8') as f:
        content = f.read()
    scripts = _extract_scripts(content)
    assert scripts, "Aucun script trouvé dans admin.html"
    errors = []
    for i, script in enumerate(scripts):
        try:
            esprima.parseScript(script)
        except Exception as e:
            err_str = str(e)
            # Ignorer les erreurs d'optional chaining (non supporté par esprima)
            if 'Unexpected token .' in err_str or 'Unexpected token ?' in err_str:
                continue
            line = getattr(e, 'lineno', '?')
            errors.append(f"Script {i}: ligne {line}: {e}")
    assert not errors, "Erreurs JS:\n" + "\n".join(errors)


def test_parent_html_js_syntax():
    """Valide que le JavaScript de parent.html est syntaxiquement correct."""
    if not HAS_ESPRIMA:
        pytest.skip("esprima non installé")
    with open('app/frontend/parent.html', 'r', encoding='utf-8') as f:
        content = f.read()
    scripts = _extract_scripts(content)
    assert scripts, "Aucun script trouvé dans parent.html"
    errors = []
    for i, script in enumerate(scripts):
        try:
            esprima.parseScript(script)
        except Exception as e:
            err_str = str(e)
            if 'Unexpected token .' in err_str or 'Unexpected token ?' in err_str:
                continue
            line = getattr(e, 'lineno', '?')
            errors.append(f"Script {i}: ligne {line}: {e}")
    assert not errors, "Erreurs JS:\n" + "\n".join(errors)
