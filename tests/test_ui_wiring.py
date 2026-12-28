import re
from pathlib import Path

MODULES = [
    "main.py", "jarvis_hub.py", "ai_studio.py", "automation_engine.py", "security_center.py",
    "competitor_intel.py", "mokivo_comment_agent.py",
    "mokivo_action_engine.py", "instagram_oauth.py",
]


def test_jarvis_quick_controls_call_real_settings_apis():
    source = Path("jarvis_hub.py").read_text()
    assert "api('/api/comments/settings',{comments_enabled:true})" in source
    assert "api('/api/comments/settings',{comments_enabled:true,auto_replies_enabled:true})" in source
    assert "api('/api/jarvis/settings',{bot_paused:true,automation_enabled:false})" in source
    assert "api('/api/jarvis/settings',{bot_paused:false,automation_enabled:true})" in source
    assert 'data-command="Resume automation"' in source
    assert "if(value==='show my automation status'){const ok=await refresh();if(ok)addEvent('System status refreshed.');return;}" in source
    assert "return false}}" in source
    assert "async function runQuickCommand" in source


def test_frontend_api_paths_have_matching_backend_routes():
    sources = {name: Path(name).read_text() for name in MODULES}
    all_source = "\n".join(sources.values())
    routes = set(re.findall(
        r"@(?:app|router)\.(?:get|post|put|patch|delete|api_route)\(\s*['\"]([^'\"]+)",
        all_source,
    ))
    missing = []
    for name, source in sources.items():
        paths = re.findall(r"(?:fetch|api)\(\s*['\"]([^'\"]+)", source)
        for path in paths:
            if not path.startswith("/"):
                continue
            base = path.split("?", 1)[0].rstrip("/")
            matched = any(
                base == route.rstrip("/")
                or base.startswith(route.split("{", 1)[0].rstrip("/"))
                or route.startswith(base + "/")
                for route in routes
            )
            if not matched:
                missing.append((name, path))
    assert not missing, "Frontend API calls without backend routes: " + repr(missing)


def test_non_submit_buttons_have_event_wiring():
    for name in MODULES:
        source = Path(name).read_text()
        buttons = re.findall(r"<button\b([^>]*)>", source, re.I)
        for attrs in buttons:
            found = re.search(r"\bid=['\"]([^'\"]+)['\"]", attrs)
            if not found or re.search(r"\btype=['\"]submit['\"]", attrs):
                continue
            element_id = found.group(1)
            if "$" in element_id or "{" in element_id:
                continue
            wired = (
                f"$('{element_id}')" in source
                or f'getElementById("{element_id}")' in source
                or f"getElementById('{element_id}')" in source
                or f"querySelector('#{element_id}')" in source
            )
            assert wired, f"{name}: button #{element_id} has no JS event wiring"
