"""Build the GitHub Pages demo (docs/) from the real dashboard page.

    uv run python demo/build.py

docs/index.html = linkedin_growth/static/index.html + a demo banner + demo.js,
which fakes the /api backend in the browser with sample data.
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
src = (ROOT / "linkedin_growth/static/index.html").read_text(encoding="utf-8")
out = ROOT / "docs"
out.mkdir(exist_ok=True)

BANNER = """<div style="background:#fff4d6;color:#5a3d00;padding:8px 24px;font-size:13px;text-align:center;border-bottom:1px solid #f0d58a">
  <b>Live demo</b> with sample data, saved only in your browser. Nothing is posted to LinkedIn and no AI is called.
  <a href="https://github.com/AdarshS1612/linkedin-growth-agent" style="color:inherit">Get the real app</a> ·
  <a href="#" onclick="lgDemoReset();return false" style="color:inherit">Reset demo</a>
</div>
"""

page = src.replace("<title>LinkedIn Growth</title>", "<title>LinkedIn Growth (demo)</title>")
page = page.replace("<body>\n", "<body>\n" + BANNER, 1)
page = page.replace("<script>\nconst $", '<script src="demo.js"></script>\n<script>\nconst $', 1)
assert 'src="demo.js"' in page and "Live demo" in page, "injection points not found"

(out / "index.html").write_text(page, encoding="utf-8")
shutil.copy(ROOT / "demo/demo.js", out / "demo.js")
(out / ".nojekyll").write_text("")
print("built", out)
