"""Zoomable / pannable image viewer for Streamlit (scroll to zoom, drag to pan)."""
from __future__ import annotations

import base64
from functools import lru_cache
from pathlib import Path

import streamlit as st


@lru_cache(maxsize=64)
def _dimensions(path_str: str) -> tuple[int, int]:
    from PIL import Image
    try:
        with Image.open(path_str) as im:
            return im.size
    except Exception:
        return (1000, 700)


@lru_cache(maxsize=64)
def _data_uri(path_str: str) -> str:
    p = Path(path_str)
    ext = p.suffix.lower().lstrip(".") or "jpeg"
    mime = {"jpg": "jpeg", "jpeg": "jpeg", "png": "png", "gif": "gif"}.get(ext, "jpeg")
    b64 = base64.b64encode(p.read_bytes()).decode()
    return f"data:image/{mime};base64,{b64}"


_TEMPLATE = """
<!doctype html>
<html>
<head>
<meta charset="utf-8">
<style>
  html, body {{ margin:0; padding:0; height:100%; background:transparent;
      font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }}
  .zv {{ display:flex; flex-direction:column; height:100%; width:100%; }}
  .bar {{ display:flex; align-items:center; gap:6px; padding:0 0 6px 0; flex:0 0 auto; }}
  .bar button {{
      border:1px solid rgba(128,128,128,.45); background:rgba(128,128,128,.10);
      color:inherit; border-radius:7px; padding:3px 9px; font-size:13px; line-height:1.2;
      cursor:pointer; }}
  .bar button:hover {{ background:rgba(128,128,128,.22); }}
  .bar .pct {{ font-size:12px; opacity:.65; min-width:42px; text-align:center;
      font-variant-numeric: tabular-nums; }}
  .bar .hint {{ font-size:11.5px; opacity:.55; margin-left:auto; white-space:nowrap;
      overflow:hidden; text-overflow:ellipsis; }}
  .stage {{ position:relative; flex:1 1 auto; min-height:0; display:flex; align-items:center;
      justify-content:center; overflow:hidden; border-radius:10px;
      border:1px solid rgba(128,128,128,.30); background:rgba(128,128,128,.06);
      cursor:grab; touch-action:none; }}
  .stage.dragging {{ cursor:grabbing; }}
  .stage img {{ width:100%; height:100%; object-fit:contain; transform-origin:center center;
      will-change:transform; user-select:none; -webkit-user-drag:none; pointer-events:none;
      display:block; }}
{extra_css}
</style>
</head>
<body>
<div class="zv">
  <div class="bar">
    <button type="button" data-act="out" title="Zoom out">&minus;</button>
    <button type="button" data-act="in" title="Zoom in">+</button>
    <button type="button" data-act="reset" title="Reset zoom">Fit</button>
    <span class="pct">100%</span>
    <span class="hint">scroll / pinch to zoom &middot; drag to pan &middot; double-click to reset</span>
  </div>
  <div class="stage" id="stage">
    <img id="img" src="{src}" alt="case image" draggable="false">
  </div>
</div>
<script>
(function() {{
  var stage = document.getElementById('stage');
  var img = document.getElementById('img');
  var pct = document.querySelector('.pct');
  var s = 1, tx = 0, ty = 0;
  var MIN = 1, MAX = 12;

  function apply() {{
    img.style.transform = 'translate(' + tx + 'px,' + ty + 'px) scale(' + s + ')';
    pct.textContent = Math.round(s * 100) + '%';
  }}
  function clamp() {{
    if (s <= 1.001) {{ s = 1; tx = 0; ty = 0; }}
  }}
  function reset() {{ s = 1; tx = 0; ty = 0; apply(); }}

  function zoomAt(factor, cx, cy) {{
    var rect = stage.getBoundingClientRect();
    var px = cx - rect.left - rect.width / 2;
    var py = cy - rect.top - rect.height / 2;
    var ns = Math.min(MAX, Math.max(MIN, s * factor));
    if (ns === s) return;
    tx = px - (px - tx) * (ns / s);
    ty = py - (py - ty) * (ns / s);
    s = ns;
    clamp();
    apply();
  }}

  stage.addEventListener('wheel', function(e) {{
    e.preventDefault();
    var f = Math.exp(-e.deltaY * 0.0015);
    zoomAt(f, e.clientX, e.clientY);
  }}, {{ passive: false }});

  // pointer drag + pinch
  var pointers = new Map();
  var lastPinch = null;

  stage.addEventListener('pointerdown', function(e) {{
    stage.setPointerCapture(e.pointerId);
    pointers.set(e.pointerId, {{ x: e.clientX, y: e.clientY }});
    stage.classList.add('dragging');
    lastPinch = null;
  }});

  stage.addEventListener('pointermove', function(e) {{
    if (!pointers.has(e.pointerId)) return;
    var prev = pointers.get(e.pointerId);
    pointers.set(e.pointerId, {{ x: e.clientX, y: e.clientY }});
    if (pointers.size === 1) {{
      tx += e.clientX - prev.x;
      ty += e.clientY - prev.y;
      apply();
    }} else if (pointers.size === 2) {{
      var pts = Array.from(pointers.values());
      var dist = Math.hypot(pts[0].x - pts[1].x, pts[0].y - pts[1].y);
      var mid = {{ x: (pts[0].x + pts[1].x) / 2, y: (pts[0].y + pts[1].y) / 2 }};
      if (lastPinch) {{
        zoomAt(dist / lastPinch.dist, mid.x, mid.y);
      }}
      lastPinch = {{ dist: dist }};
    }}
  }});

  function endPointer(e) {{
    pointers.delete(e.pointerId);
    lastPinch = null;
    if (pointers.size === 0) stage.classList.remove('dragging');
  }}
  stage.addEventListener('pointerup', endPointer);
  stage.addEventListener('pointercancel', endPointer);
  stage.addEventListener('pointerleave', endPointer);

  stage.addEventListener('dblclick', function(e) {{
    if (s > 1.01) {{ reset(); }} else {{ zoomAt(2.6, e.clientX, e.clientY); }}
  }});

  document.querySelector('[data-act="in"]').addEventListener('click', function() {{
    var r = stage.getBoundingClientRect();
    zoomAt(1.35, r.left + r.width / 2, r.top + r.height / 2);
  }});
  document.querySelector('[data-act="out"]').addEventListener('click', function() {{
    var r = stage.getBoundingClientRect();
    zoomAt(1 / 1.35, r.left + r.width / 2, r.top + r.height / 2);
  }});
  document.querySelector('[data-act="reset"]').addEventListener('click', reset);

  apply();
}})();
</script>
</body>
</html>
"""


_DARK_CSS = """
  html, body { color: #e6edf3; }
  .bar button { border-color: rgba(255,255,255,.22); background: rgba(255,255,255,.07);
      color: #e6edf3; }
  .bar button:hover { background: rgba(255,255,255,.15); }
  .stage { border-color: rgba(255,255,255,.14); background: #07090c; }
"""


def zoom_image(
    path: str | Path,
    height: int | None = None,
    *,
    max_height: int = 540,
    width_hint: int = 1020,
    min_height: int = 260,
    dark: bool = False,
) -> None:
    """Render a zoomable image inside the Streamlit page.

    When ``height`` is None the viewer is sized from the image aspect ratio so
    the radiograph fills the frame instead of floating in empty space.
    """
    p = Path(path)
    if not p.exists():
        return
    if height is None:
        w, h = _dimensions(str(p))
        ratio = h / max(1, w)
        height = int(max(min_height, min(max_height, width_hint * ratio + 36)))
    src = _data_uri(str(p))
    st.iframe(_TEMPLATE.format(src=src, extra_css=_DARK_CSS if dark else ""), height=height)
