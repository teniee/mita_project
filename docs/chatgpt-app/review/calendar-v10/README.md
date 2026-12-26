# Calendar v10 visual review

Run the browser checks with synthetic data on an isolated local test database
migrated to the current schema. The MCP test environment needs the dependencies
from `requirements-mcp-render.txt`, Chromium, WebKit and axe-core. The MCP job
in `.github/workflows/main-ci.yml` installs them.

```sh
export MITA_CALENDAR_SHOTS="$(mktemp -d)"
PYTHONPATH=. MITA_RENDERING_REQUIRED=1 python -m pytest -c tests_mcp/pytest.ini \
  tests_mcp/test_calendar_v10_rendering.py -q
```

The tests render the inline and expanded calendar, open dates and budgets,
check text clipping and keyboard navigation, and verify the exported image.
Review the local screenshots for narrow phone widths, the desktop layout and
dark mode. Keep the captures outside Git.

The fixtures in `tests_mcp/calendar_scenes.py` create synthetic accounts in
rolled-back transactions. After staging deployment, refresh the ChatGPT
connection and review the calendar on the web and on an iPhone separately.
