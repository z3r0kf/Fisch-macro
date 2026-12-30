import os, threading, http.server, socketserver, subprocess, time
from pathlib import Path
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / "artifacts"
ARTIFACTS.mkdir(exist_ok=True)
PORT = 8765

class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *args): pass

# Serve web/ as the root, exactly as the desktop window does: nothing outside it is reachable.
os.chdir(ROOT / "web")
server = socketserver.TCPServer(("127.0.0.1", PORT), QuietHandler)
thread = threading.Thread(target=server.serve_forever, daemon=True)
thread.start()
try:
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(viewport={"width":1672,"height":941}, device_scale_factor=1)
        page.goto(f"http://127.0.0.1:{PORT}/index.html", wait_until="networkidle")
        page.screenshot(path=str(ARTIFACTS / "dashboard-1672x941.png"), full_page=True)
        expected = {
            ".sidebar": (0,0,285,887),
            ".footer": (0,887,1672,54),
            ".stat-card:nth-child(1)": (317,190,305,111),
            ".stat-card:nth-child(2)": (650,190,305,111),
            ".stat-card:nth-child(3)": (984,190,305,111),
            ".stat-card:nth-child(4)": (1320,190,325,111),
            ".fishing-panel": (317,328,917,325),
            ".detector-panel": (1256,328,388,325),
            ".quick-panel": (317,674,427,181),
            ".activity-panel": (764,674,440,181),
            ".promo-panel": (1227,673,418,188),
            "#start-fishing": (576,460,255,71),
            "#stop-fishing": (576,552,255,61),
        }
        errors=[]
        for selector, box in expected.items():
            loc=page.locator(selector)
            if loc.count()!=1:
                errors.append(f"{selector}: expected one element, found {loc.count()}")
                continue
            actual=loc.bounding_box()
            measured=tuple(round(actual[k],2) for k in ("x","y","width","height"))
            if any(abs(measured[i]-box[i])>2 for i in range(4)):
                errors.append(f"{selector}: expected {box}, got {measured}")
        pictures={
            "#brand-logo":(30,8,225,250),
            "#promo-mascot":(1230,682,192,177),
            "#fishing-scene-art":(320,420,255,229),
            "#mountains-art":(3,832,280,52),
        }
        for selector, box in pictures.items():
            loc=page.locator(selector)
            if loc.count()!=1:
                errors.append(f"{selector}: missing element")
                continue
            info=loc.evaluate("(e)=>({x:e.getBoundingClientRect().x,y:e.getBoundingClientRect().y,w:e.getBoundingClientRect().width,h:e.getBoundingClientRect().height,nw:e.naturalWidth,nh:e.naturalHeight,complete:e.complete})")
            actual=(round(info["x"],2),round(info["y"],2),round(info["w"],2),round(info["h"],2))
            if any(abs(actual[i]-box[i])>2 for i in range(4)):
                errors.append(f"{selector}: expected {box}, got {actual}")
            if not info["complete"] or (info["nw"],info["nh"])!=(box[2],box[3]):
                errors.append(f"{selector}: source image missing or wrong intrinsic size ({info['nw']}x{info['nh']})")
        if not page.evaluate("document.fonts.check('16px Figtree')"):
            errors.append("bundled Figtree font did not load")
        browser.close()
        if errors:
            raise AssertionError("\n".join(errors))
finally:
    server.shutdown()
