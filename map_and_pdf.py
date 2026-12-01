import os, io, re, json, math, urllib.request, urllib.parse
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image
from fpdf import FPDF

try:
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import matplotlib.patches as patches
    from matplotlib import font_manager
    HAS_MPL = True
except ImportError:
    HAS_MPL = False

try:
    import folium
    HAS_FOLIUM = True
except ImportError:
    HAS_FOLIUM = False

@st.cache_resource
def get_pdf_font():
    for p in ["C:/Windows/Fonts/Nirmala.ttf", "C:/Windows/Fonts/Shruti.ttf", "NotoSansGujarati-Regular.ttf"]:
        if os.path.exists(p):
            return p
    try:
        urllib.request.urlretrieve(
            "[https://github.com/google/fonts/raw/main/ofl/notosansgujarati/NotoSansGujarati%5Bwdth%2Cwght%5D.ttf](https://github.com/google/fonts/raw/main/ofl/notosansgujarati/NotoSansGujarati%5Bwdth%2Cwght%5D.ttf)",
            "NotoSansGujarati-Regular.ttf"
        )
        return "NotoSansGujarati-Regular.ttf"
    except Exception:
        return None

def make_svg_responsive(svg_code):
    svg = svg_code.strip()
    w_match = re.search(r'\bwidth=["\'](\d+(?:\.\d+)?)(?:px)?["\']', svg, flags=re.IGNORECASE)
    h_match = re.search(r'\bheight=["\'](\d+(?:\.\d+)?)(?:px)?["\']', svg, flags=re.IGNORECASE)
    w_val = float(w_match.group(1)) if w_match else 520.0
    h_val = float(h_match.group(1)) if h_match else 340.0

    if "viewbox" not in svg.lower():
        svg = re.sub(r"<svg\b", f'<svg viewBox="0 0 {int(w_val)} {int(h_val)}"', svg, count=1, flags=re.IGNORECASE)

    svg = re.sub(r'\bwidth=["\'][^"\']*["\']', 'width="100%"', svg, count=1, flags=re.IGNORECASE)
    svg = re.sub(r'\bheight=["\'][^"\']*["\']', '', svg, count=1, flags=re.IGNORECASE)
    if 'width="100%"' not in svg.lower():
        svg = re.sub(r"<svg\b", '<svg width="100%"', svg, count=1, flags=re.IGNORECASE)

    svg = re.sub(r"<svg\b", '<svg style="max-width:100%; height:auto; display:block; margin:auto;"', svg, count=1, flags=re.IGNORECASE)
    return svg

def svg_to_png_bytes(svg_code):
    try:
        import fitz
        svg_clean = svg_code.strip()
        if "xmlns=" not in svg_clean:
            svg_clean = re.sub(r"<svg\b", '<svg xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)"', svg_clean, count=1, flags=re.IGNORECASE)
        doc = fitz.open(stream=svg_clean.encode("utf-8"), filetype="svg")
        pix = doc[0].get_pixmap(dpi=180, alpha=False)
        return pix.tobytes("png")
    except Exception:
        return None

def _clean_text_for_pdf(raw_text):
    txt = re.sub(r"```(?:svg|xml|html)?\s*<svg[\s\S]*?</svg>\s*```", "", raw_text, flags=re.IGNORECASE)
    txt = re.sub(r"<svg[\s\S]*?</svg>", "", txt, flags=re.IGNORECASE)
    txt = re.sub(r"```(?:map_json|village_map_json)[\s\S]*?```", "", txt)
    txt = re.sub(r"```[a-zA-Z]*\n[\s\S]*?```", "", txt)
    txt = re.sub(r"<[^>]+>", "", txt)
    txt = txt.replace("**", "").replace("###", "").replace("##", "").replace("* ", "â€¢ ")
    txt = re.sub(r"[\U00010000-\U0010ffff]", "", txt)
    return txt.strip()

def build_pdf_bytes(messages):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    try:
        pdf.set_text_shaping(True)
    except Exception:
        pass

    font_path = get_pdf_font()
    base_font = "Gujarati" if font_path else "helvetica"
    if font_path:
        pdf.add_font("Gujarati", "", font_path)
        pdf.add_font("Gujarati", "B", font_path)

    pdf.add_page()
    pdf.set_font(base_font, "B", 15)
    pdf.set_text_color(55, 48, 163)
    pdf.cell(0, 10, "Standard 3 to 8 Smart AI Palaj Teacher - Classroom Notes", new_x="LMARGIN", new_y="NEXT", align="C")
    pdf.set_draw_color(165, 180, 252)
    pdf.line(12, pdf.get_y(), 198, pdf.get_y())
    pdf.ln(5)

    for m in messages:
        is_user = m["role"] == "user"
        pdf.set_font(base_font, "B", 11)
        pdf.set_text_color(185, 28, 28) if is_user else pdf.set_text_color(30, 27, 75)
        header_lbl = "àªµàª¿àª¦à«àª¯àª¾àª°à«àª¥à«€ / àª¶àª¿àª•à«àª·àª• àªªà«àª°àª¶à«àª¨:" if is_user else "àª¸à«àª®àª¾àª°à«àªŸ AI àª¶àª¿àª•à«àª·àª• àªœàªµàª¾àª¬:"
        pdf.cell(0, 7, header_lbl, new_x="LMARGIN", new_y="NEXT")

        vis_bytes = m.get("map_bytes") or m.get("image_bytes")
        if not vis_bytes and m.get("math_svg"):
            vis_bytes = svg_to_png_bytes(m["math_svg"])
        if not vis_bytes and "<svg" in m.get("content", "").lower():
            svg_m = re.search(r"(<svg[\s\S]*?</svg>)", m["content"], flags=re.IGNORECASE)
            if svg_m:
                vis_bytes = svg_to_png_bytes(svg_m.group(1))

        if vis_bytes:
            try:
                pil_im = Image.open(io.BytesIO(vis_bytes)).convert("RGB")
                img_buf = io.BytesIO()
                pil_im.save(img_buf, format="JPEG", quality=90)
                img_buf.seek(0)
                aspect = pil_im.height / max(pil_im.width, 1)
                disp_w = 174
                disp_h = min(disp_w * aspect, 130)
                if pdf.get_y() + disp_h > 272:
                    pdf.add_page()
                pdf.image(img_buf, x=18, w=disp_w, h=disp_h)
                pdf.ln(4)
            except Exception:
                pass

        pdf.set_font(base_font, "", 10.5)
        pdf.set_text_color(30, 41, 59)
        clean_txt = _clean_text_for_pdf(m.get("content", ""))
        if clean_txt:
            for para in clean_txt.splitlines():
                p_str = para.strip()
                if p_str:
                    try:
                        pdf.multi_cell(0, 6.2, p_str, new_x="LMARGIN", new_y="NEXT")
                    except Exception:
                        safe_str = p_str.encode("latin-1", "ignore").decode("latin-1")
                        if safe_str:
                            pdf.multi_cell(0, 6.2, safe_str, new_x="LMARGIN", new_y="NEXT")
                else:
                    pdf.ln(2)

        pdf.ln(3)
        pdf.set_draw_color(226, 232, 240)
        if pdf.get_y() < 280:
            pdf.line(14, pdf.get_y(), 196, pdf.get_y())
        pdf.ln(3)

    out = pdf.output()
    return bytes(out) if isinstance(out, (bytes, bytearray)) else out.encode("latin-1")

BUILTIN_TALUKA_DATA = {
    "kadi": {
        "guj": "àª•àª¡à«€ àª¤àª¾àª²à«àª•à«‹", "en": "Kadi",
        "poly": [[(72.16, 23.38), (72.25, 23.43), (72.42, 23.41), (72.47, 23.31), (72.44, 23.18), (72.32, 23.15), (72.18, 23.20), (72.14, 23.29), (72.16, 23.38)]],
        "villages": [
            {"name": "àª•àª¡à«€ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.333, "lat": 23.299, "type": "town"},
            {"name": "àª¨àª‚àª¦àª¾àª¸àª£", "lon": 72.415, "lat": 23.372, "type": "village"},
            {"name": "àª›àª¤à«àª°àª¾àª²", "lon": 72.435, "lat": 23.275, "type": "village"},
            {"name": "àª¥à«‹àª³", "lon": 72.378, "lat": 23.218, "type": "village"},
            {"name": "àª•àª°àª¾àª¨à«àª¨àª—àª°", "lon": 72.385, "lat": 23.332, "type": "village"},
            {"name": "àª¬àª¾àªµàª²à«", "lon": 72.255, "lat": 23.245, "type": "village"},
            {"name": "àª²àª•à«àª·à«àª®à«€àªªà«àª°àª¾", "lon": 72.275, "lat": 23.355, "type": "village"},
            {"name": "àª…àª²àª¦à«‡àª¸àª£", "lon": 72.310, "lat": 23.375, "type": "village"},
            {"name": "àªµàª¡àª¾àªµàª²à«€", "lon": 72.220, "lat": 23.315, "type": "village"},
            {"name": "àª•à«àª‚àª¡àª¾àª³", "lon": 72.345, "lat": 23.255, "type": "village"},
            {"name": "àª¡àª¾àª‚àª—àª°àªµàª¾", "lon": 72.410, "lat": 23.310, "type": "village"},
            {"name": "àª®à«‡àª¡àª¾ àª†àª¦àª°àªœ", "lon": 72.435, "lat": 23.225, "type": "village"},
            {"name": "àª¬à«àª¡àª¾àª¸àª£", "lon": 72.425, "lat": 23.335, "type": "village"},
            {"name": "àª•àª²à«àª¯àª¾àª£àªªà«àª°àª¾", "lon": 72.295, "lat": 23.215, "type": "village"},
            {"name": "àªà«àª²àª¾àª¸àª£", "lon": 72.445, "lat": 23.315, "type": "village"},
            {"name": "àª°àª¾àªœàªªà«àª°", "lon": 72.415, "lat": 23.255, "type": "village"},
        ]
    },
    "jotana": {
        "guj": "àªœà«‹àªŸàª¾àª£àª¾ àª¤àª¾àª²à«àª•à«‹", "en": "Jotana",
        "poly": [[(72.18, 23.54), (72.29, 23.56), (72.41, 23.52), (72.40, 23.41), (72.27, 23.39), (72.18, 23.45), (72.18, 23.54)]],
        "villages": [
            {"name": "àªœà«‹àªŸàª¾àª£àª¾ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.305, "lat": 23.475, "type": "town"},
            {"name": "àª•àªŸà«‹àª¸àª£ àª°à«‹àª¡", "lon": 72.245, "lat": 23.515, "type": "village"},
            {"name": "àª¸àª¾àª£àª¥àª²", "lon": 72.345, "lat": 23.445, "type": "village"},
            {"name": "àª®à«àª¦àª¾àª°à«àª¡àª¾", "lon": 72.275, "lat": 23.435, "type": "village"},
            {"name": "àª•àª¸àª²àªªà«àª°àª¾", "lon": 72.335, "lat": 23.510, "type": "village"},
            {"name": "àª®à«‡àª®àª¦àªªà«àª°àª¾", "lon": 72.225, "lat": 23.465, "type": "village"},
            {"name": "àª­àªŸàª¾àª¸àª£àª¾", "lon": 72.365, "lat": 23.480, "type": "village"},
            {"name": "àª–àª¡àª²àªªà«àª°", "lon": 72.285, "lat": 23.525, "type": "village"},
            {"name": "àª¤à«‡àªœàªªà«àª°àª¾", "lon": 72.315, "lat": 23.420, "type": "village"},
            {"name": "àª§àª¨à«‹àª¦àª°à«àª¡àª¾", "lon": 72.255, "lat": 23.485, "type": "village"},
        ]
    },
    "mahesana": {
        "guj": "àª®àª¹à«‡àª¸àª¾àª£àª¾ àª¤àª¾àª²à«àª•à«‹", "en": "Mahesana",
        "poly": [[(72.28, 23.72), (72.43, 23.74), (72.55, 23.66), (72.53, 23.46), (72.36, 23.43), (72.27, 23.55), (72.28, 23.72)]],
        "villages": [
            {"name": "àª®àª¹à«‡àª¸àª¾àª£àª¾ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.392, "lat": 23.598, "type": "town"},
            {"name": "àªªàª¾àª²àªœ", "lon": 72.445, "lat": 23.565, "type": "village"},
            {"name": "àª²àª¾àª‚àª˜àª£àªœ", "lon": 72.495, "lat": 23.495, "type": "village"},
            {"name": "àª†àª‚àª¬àª²àª¿àª¯àª¾àª¸àª£", "lon": 72.435, "lat": 23.465, "type": "village"},
            {"name": "àª–à«‡àª°àªµàª¾", "lon": 72.455, "lat": 23.545, "type": "village"},
            {"name": "àªœàª—à«àª¦àª£", "lon": 72.415, "lat": 23.515, "type": "village"},
            {"name": "àª²à«€àª‚àªš", "lon": 72.325, "lat": 23.535, "type": "village"},
            {"name": "àª¦à«‡àª¦à«€àª¯àª¾àª¸àª£", "lon": 72.355, "lat": 23.585, "type": "village"},
            {"name": "àª¬à«‹àª°à«€àª¯àª¾àªµà«€", "lon": 72.435, "lat": 23.645, "type": "village"},
            {"name": "àª¨à«‚àª—àª°", "lon": 72.365, "lat": 23.645, "type": "village"},
            {"name": "àª—à«‹àªàª¾àª°à«€àª¯àª¾", "lon": 72.525, "lat": 23.555, "type": "village"},
            {"name": "àª®àª‰", "lon": 72.485, "lat": 23.585, "type": "village"},
            {"name": "àª•à«àª•àª°àªµàª¾àª¡àª¾", "lon": 72.515, "lat": 23.615, "type": "village"},
            {"name": "àª¹àª°àª¿àªªà«àª°àª¾", "lon": 72.345, "lat": 23.685, "type": "village"},
        ]
    },
    "visnagar": {
        "guj": "àªµàª¿àª¸àª¨àª—àª° àª¤àª¾àª²à«àª•à«‹", "en": "Visnagar",
        "poly": [[(72.44, 23.80), (72.62, 23.81), (72.68, 23.70), (72.63, 23.59), (72.46, 23.60), (72.44, 23.80)]],
        "villages": [
            {"name": "àªµàª¿àª¸àª¨àª—àª° (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.552, "lat": 23.698, "type": "town"},
            {"name": "àª•àª¾àª‚àª¸àª¾", "lon": 72.525, "lat": 23.715, "type": "village"},
            {"name": "àªµàª¾àª²àª®", "lon": 72.485, "lat": 23.735, "type": "village"},
            {"name": "àª•àª¡àª¾", "lon": 72.585, "lat": 23.655, "type": "village"},
            {"name": "àª¤àª°àª­", "lon": 72.515, "lat": 23.645, "type": "village"},
            {"name": "àªªà«àª¦àª—àª¾àª®", "lon": 72.615, "lat": 23.735, "type": "village"},
            {"name": "àª¸àªµàª¾àª²àª¾", "lon": 72.565, "lat": 23.765, "type": "village"},
            {"name": "àª‰àª®àª¤àª¾", "lon": 72.625, "lat": 23.775, "type": "village"},
        ]
    },
    "unjha": {
        "guj": "àªŠàª‚àªàª¾ àª¤àª¾àª²à«àª•à«‹", "en": "Unjha",
        "poly": [[(72.29, 23.89), (72.46, 23.90), (72.48, 23.74), (72.31, 23.73), (72.29, 23.89)]],
        "villages": [
            {"name": "àªŠàª‚àªàª¾ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.391, "lat": 23.803, "type": "town"},
            {"name": "àªàª à«‹àª°", "lon": 72.355, "lat": 23.785, "type": "village"},
            {"name": "àª‰àª¨àª¾àªµàª¾", "lon": 72.365, "lat": 23.755, "type": "village"},
            {"name": "àª¬à«àª°àª¾àª¹à«àª®àª£àªµàª¾àª¡àª¾", "lon": 72.425, "lat": 23.835, "type": "village"},
            {"name": "àª•àª¾àª®àª²à«€", "lon": 72.345, "lat": 23.845, "type": "village"},
            {"name": "àª®àª•à«àª¤à«àªªà«àª°", "lon": 72.435, "lat": 23.775, "type": "village"},
            {"name": "àª¦àª¾àª¸àªœ", "lon": 72.335, "lat": 23.815, "type": "village"},
        ]
    },
    "vijapur": {
        "guj": "àªµàª¿àªœàª¾àªªà«àª° àª¤àª¾àª²à«àª•à«‹", "en": "Vijapur",
        "poly": [[(72.56, 23.68), (72.82, 23.67), (72.84, 23.46), (72.57, 23.47), (72.56, 23.68)]],
        "villages": [
            {"name": "àªµàª¿àªœàª¾àªªà«àª° (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.752, "lat": 23.561, "type": "town"},
            {"name": "àª²àª¾àª¡à«‹àª²", "lon": 72.715, "lat": 23.615, "type": "village"},
            {"name": "àª—àªµàª¾àª¡àª¾", "lon": 72.775, "lat": 23.515, "type": "village"},
            {"name": "àª«àª²à«", "lon": 72.685, "lat": 23.525, "type": "village"},
            {"name": "àªªà«€àª²àªµàª¾àªˆ", "lon": 72.695, "lat": 23.575, "type": "village"},
        ]
    },
    "vadnagar": {
        "guj": "àªµàª¡àª¨àª—àª° àª¤àª¾àª²à«àª•à«‹", "en": "Vadnagar",
        "poly": [[(72.52, 23.88), (72.72, 23.87), (72.73, 23.71), (72.54, 23.72), (72.52, 23.88)]],
        "villages": [
            {"name": "àªµàª¡àª¨àª—àª° (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.633, "lat": 23.784, "type": "town"},
            {"name": "àª¸à«àª‚àª¢àª¿àª¯àª¾", "lon": 72.585, "lat": 23.815, "type": "village"},
            {"name": "àª¬àª¾àª¦àªªà«àª°", "lon": 72.675, "lat": 23.755, "type": "village"},
            {"name": "àª¶à«‡àª–àªªà«àª°", "lon": 72.615, "lat": 23.745, "type": "village"},
            {"name": "àª¸àª¿àªªà«‹àª°", "lon": 72.685, "lat": 23.825, "type": "village"},
        ]
    },
    "kheralu": {
        "guj": "àª–à«‡àª°àª¾àª²à« àª¤àª¾àª²à«àª•à«‹", "en": "Kheralu",
        "poly": [[(72.49, 23.98), (72.71, 23.97), (72.72, 23.84), (72.50, 23.85), (72.49, 23.98)]],
        "villages": [
            {"name": "àª–à«‡àª°àª¾àª²à« (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.618, "lat": 23.886, "type": "town"},
            {"name": "àª¡àª­à«‹àª¡àª¾", "lon": 72.575, "lat": 23.915, "type": "village"},
            {"name": "àª®àª‚àª¡àª¾àª²à«€", "lon": 72.655, "lat": 23.925, "type": "village"},
            {"name": "àªšàª¾àª£àª¸à«‹àª²", "lon": 72.555, "lat": 23.875, "type": "village"},
        ]
    },
    "satlasana": {
        "guj": "àª¸àª¤àª²àª¾àª¸àª£àª¾ àª¤àª¾àª²à«àª•à«‹", "en": "Satlasana",
        "poly": [[(72.66, 24.12), (72.89, 24.11), (72.88, 23.92), (72.67, 23.93), (72.66, 24.12)]],
        "villages": [
            {"name": "àª¸àª¤àª²àª¾àª¸àª£àª¾ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.785, "lat": 24.015, "type": "town"},
            {"name": "àª¤àª¾àª°àª‚àª—àª¾ àª¹àª¿àª²", "lon": 72.755, "lat": 23.975, "type": "village"},
            {"name": "àª¸à«àª¦àª¾àª¸àª£àª¾", "lon": 72.825, "lat": 24.045, "type": "village"},
            {"name": "àª‰àª®àª°à«€", "lon": 72.725, "lat": 24.055, "type": "village"},
        ]
    },
    "becharaji": {
        "guj": "àª¬à«‡àªšàª°àª¾àªœà«€ àª¤àª¾àª²à«àª•à«‹", "en": "Becharaji",
        "poly": [[(71.92, 23.60), (72.18, 23.59), (72.19, 23.40), (71.93, 23.41), (71.92, 23.60)]],
        "villages": [
            {"name": "àª¬à«‡àªšàª°àª¾àªœà«€ (àª®à«àª–à«àª¯ àª®àª¥àª•)", "lon": 72.045, "lat": 23.495, "type": "town"},
            {"name": "àª®à«‹àª¢à«‡àª°àª¾", "lon": 72.133, "lat": 23.583, "type": "village"},
            {"name": "àª¶àª‚àª–àª²àªªà«àª°", "lon": 72.065, "lat": 23.475, "type": "village"},
            {"name": "àª¦à«‡àª²àªµàª¾àª¡àª¾", "lon": 72.015, "lat": 23.535, "type": "village"},
            {"name": "àªšàª¾àª‚àª¦àª£àª•à«€", "lon": 72.115, "lat": 23.465, "type": "village"},
        ]
    },
}

TALUKA_ALIASES = {
    "àª•àª¡à«€": "kadi", "kadi": "kadi",
    "àªœà«‹àªŸàª¾àª£àª¾": "jotana", "jotana": "jotana",
    "àª®àª¹à«‡àª¸àª¾àª£àª¾": "mahesana", "àª®à«àª¹à«‡àª¸àª¾àª£àª¾": "mahesana", "mahesana": "mahesana", "mehsana": "mahesana", "mhesana": "mahesana", "mahesna": "mahesana",
    "àªµàª¿àª¸àª¨àª—àª°": "visnagar", "visnagar": "visnagar",
    "àªŠàª‚àªàª¾": "unjha", "àª‰àª‚àªàª¾": "unjha", "unjha": "unjha",
    "àªµàª¿àªœàª¾àªªà«àª°": "vijapur", "vijapur": "vijapur",
    "àªµàª¡àª¨àª—àª°": "vadnagar", "vadnagar": "vadnagar",
    "àª–à«‡àª°àª¾àª²à«": "kheralu", "kheralu": "kheralu",
    "àª¸àª¤àª²àª¾àª¸àª£àª¾": "satlasana", "satlasana": "satlasana",
    "àª¬à«‡àªšàª°àª¾àªœà«€": "becharaji", "àª¬àª¹à«àªšàª°àª¾àªœà«€": "becharaji", "becharaji": "becharaji", "bahucharaji": "becharaji",
}

DISTRICT_EN_TO_GUJ = {
    "kachchh": ("àª•àªšà«àª›", "kutch"), "kutch": ("àª•àªšà«àª›", "kutch"),
    "banaskantha": ("àª¬àª¨àª¾àª¸àª•àª¾àª‚àª àª¾", "north"), "banas kantha": ("àª¬àª¨àª¾àª¸àª•àª¾àª‚àª àª¾", "north"),
    "patan": ("àªªàª¾àªŸàª£", "north"),
    "mahesana": ("àª®àª¹à«‡àª¸àª¾àª£àª¾", "north"), "mehsana": ("àª®àª¹à«‡àª¸àª¾àª£àª¾", "north"), "mhesana": ("àª®àª¹à«‡àª¸àª¾àª£àª¾", "north"), "mahesna": ("àª®àª¹à«‡àª¸àª¾àª£àª¾", "north"),
    "sabarkantha": ("àª¸àª¾àª¬àª°àª•àª¾àª‚àª àª¾", "north"), "sabar kantha": ("àª¸àª¾àª¬àª°àª•àª¾àª‚àª àª¾", "north"),
    "aravalli": ("àª…àª°àªµàª²à«àª²à«€", "north"), "arvalli": ("àª…àª°àªµàª²à«àª²à«€", "north"),
    "gandhinagar": ("àª—àª¾àª‚àª§à«€àª¨àª—àª°", "central"),
    "ahmadabad": ("àª…àª®àª¦àª¾àªµàª¾àª¦", "central"), "ahmedabad": ("àª…àª®àª¦àª¾àªµàª¾àª¦", "central"),
    "kheda": ("àª–à«‡àª¡àª¾", "central"),
    "mahisagar": ("àª®àª¹à«€àª¸àª¾àª—àª°", "central"),
    "panchmahal": ("àªªàª‚àªšàª®àª¹àª¾àª²", "central"), "panch mahals": ("àªªàª‚àªšàª®àª¹àª¾àª²", "central"),
    "dohad": ("àª¦àª¾àª¹à«‹àª¦", "central"), "dahod": ("àª¦àª¾àª¹à«‹àª¦", "central"),
    "anand": ("àª†àª£àª‚àª¦", "central"),
    "vadodara": ("àªµàª¡à«‹àª¦àª°àª¾", "central"),
    "chhotaudepur": ("àª›à«‹àªŸàª¾ àª‰àª¦à«‡àªªà«àª°", "central"), "chhota udaipur": ("àª›à«‹àªŸàª¾ àª‰àª¦à«‡àªªà«àª°", "central"),
    "bharuch": ("àª­àª°à«‚àªš", "south"),
    "narmada": ("àª¨àª°à«àª®àª¦àª¾", "south"),
    "surat": ("àª¸à«àª°àª¤", "south"),
    "tapi": ("àª¤àª¾àªªà«€", "south"),
    "navsari": ("àª¨àªµàª¸àª¾àª°à«€", "south"),
    "the dangs": ("àª¡àª¾àª‚àª—", "south"), "dang": ("àª¡àª¾àª‚àª—", "south"), "dangs": ("àª¡àª¾àª‚àª—", "south"),
    "valsad": ("àªµàª²àª¸àª¾àª¡", "south"),
    "surendranagar": ("àª¸à«àª°à«‡àª¨à«àª¦à«àª°àª¨àª—àª°", "saurashtra"),
    "morbi": ("àª®à«‹àª°àª¬à«€", "saurashtra"),
    "jamnagar": ("àªœàª¾àª®àª¨àª—àª°", "saurashtra"),
    "devbhumi dwarka": ("àª¦à«‡àªµàª­à«‚àª®àª¿ àª¦à«àªµàª¾àª°àª•àª¾", "saurashtra"), "dwarka": ("àª¦à«‡àªµàª­à«‚àª®àª¿ àª¦à«àªµàª¾àª°àª•àª¾", "saurashtra"),
    "porbandar": ("àªªà«‹àª°àª¬àª‚àª¦àª°", "saurashtra"),
    "rajkot": ("àª°àª¾àªœàª•à«‹àªŸ", "saurashtra"),
    "botad": ("àª¬à«‹àªŸàª¾àª¦", "saurashtra"),
    "junagadh": ("àªœà«‚àª¨àª¾àª—àª¢", "saurashtra"),
    "amreli": ("àª…àª®àª°à«‡àª²à«€", "saurashtra"),
    "bhavnagar": ("àª­àª¾àªµàª¨àª—àª°", "saurashtra"),
    "gir somnath": ("àª—à«€àª° àª¸à«‹àª®àª¨àª¾àª¥", "saurashtra"),
}

GUJ_TO_EN_DISTRICT = {
    "àª®àª¹à«‡àª¸àª¾àª£àª¾": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "àª®à«àª¹à«‡àª¸àª¾àª£àª¾": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "mahesana": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "mehsana": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "mhesana": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "mahesna": ("Mahesana", "Mehsana", "àª®àª¹à«‡àª¸àª¾àª£àª¾"),
    "àª•àªšà«àª›": ("Kachchh", "Kutch", "àª•àªšà«àª›"), "kutch": ("Kachchh", "Kutch", "àª•àªšà«àª›"), "kachchh": ("Kachchh", "Kutch", "àª•àªšà«àª›"),
    "àª¬àª¨àª¾àª¸àª•àª¾àª‚àª àª¾": ("Banaskantha", "Banas Kantha", "àª¬àª¨àª¾àª¸àª•àª¾àª‚àª àª¾"), "banaskantha": ("Banaskantha", "Banas Kantha", "àª¬àª¨àª¾àª¸àª•àª¾àª‚àª àª¾"),
    "àªªàª¾àªŸàª£": ("Patan", "Patan", "àªªàª¾àªŸàª£"), "patan": ("Patan", "Patan", "àªªàª¾àªŸàª£"),
    "àª¸àª¾àª¬àª°àª•àª¾àª‚àª àª¾": ("Sabarkantha", "Sabar Kantha", "àª¸àª¾àª¬àª°àª•àª¾àª‚àª àª¾"), "sabarkantha": ("Sabarkantha", "Sabar Kantha", "àª¸àª¾àª¬àª°àª•àª¾àª‚àª àª¾"),
    "àª…àª°àªµàª²à«àª²à«€": ("Aravalli", "Arvalli", "àª…àª°àªµàª²à«àª²à«€"), "aravalli": ("Aravalli", "Arvalli", "àª…àª°àªµàª²à«àª²à«€"),
    "àª—àª¾àª‚àª§à«€àª¨àª—àª°": ("Gandhinagar", "Gandhinagar", "àª—àª¾àª‚àª§à«€àª¨àª—àª°"), "gandhinagar": ("Gandhinagar", "Gandhinagar", "àª—àª¾àª‚àª§à«€àª¨àª—àª°"),
    "àª…àª®àª¦àª¾àªµàª¾àª¦": ("Ahmadabad", "Ahmedabad", "àª…àª®àª¦àª¾àªµàª¾àª¦"), "ahmedabad": ("Ahmadabad", "Ahmedabad", "àª…àª®àª¦àª¾àªµàª¾àª¦"), "ahmadabad": ("Ahmadabad", "Ahmedabad", "àª…àª®àª¦àª¾àªµàª¾àª¦"),
    "àª–à«‡àª¡àª¾": ("Kheda", "Kheda", "àª–à«‡àª¡àª¾"), "kheda": ("Kheda", "Kheda", "àª–à«‡àª¡àª¾"),
    "àª®àª¹à«€àª¸àª¾àª—àª°": ("Mahisagar", "Mahisagar", "àª®àª¹à«€àª¸àª¾àª—àª°"), "mahisagar": ("Mahisagar", "Mahisagar", "àª®àª¹à«€àª¸àª¾àª—àª°"),
    "àªªàª‚àªšàª®àª¹àª¾àª²": ("Panchmahal", "Panch Mahals", "àªªàª‚àªšàª®àª¹àª¾àª²"), "panchmahal": ("Panchmahal", "Panch Mahals", "àªªàª‚àªšàª®àª¹àª¾àª²"),
    "àª¦àª¾àª¹à«‹àª¦": ("Dohad", "Dahod", "àª¦àª¾àª¹à«‹àª¦"), "dahod": ("Dohad", "Dahod", "àª¦àª¾àª¹à«‹àª¦"),
    "àª†àª£àª‚àª¦": ("Anand", "Anand", "àª†àª£àª‚àª¦"), "anand": ("Anand", "Anand", "àª†àª£àª‚àª¦"),
    "àªµàª¡à«‹àª¦àª°àª¾": ("Vadodara", "Vadodara", "àªµàª¡à«‹àª¦àª°àª¾"), "vadodara": ("Vadodara", "Vadodara", "àªµàª¡à«‹àª¦àª°àª¾"),
    "àª›à«‹àªŸàª¾ àª‰àª¦à«‡àªªà«àª°": ("Chhotaudepur", "Chhota Udaipur", "àª›à«‹àªŸàª¾ àª‰àª¦à«‡àªªà«àª°"), "chhota udaipur": ("Chhotaudepur", "Chhota Udaipur", "àª›à«‹àªŸàª¾ àª‰àª¦à«‡àªªà«àª°"),
    "àª­àª°à«‚àªš": ("Bharuch", "Bharuch", "àª­àª°à«‚àªš"), "bharuch": ("Bharuch", "Bharuch", "àª­àª°à«‚àªš"),
    "àª¨àª°à«àª®àª¦àª¾": ("Narmada", "Narmada", "àª¨àª°à«àª®àª¦àª¾"), "narmada": ("Narmada", "Narmada", "àª¨àª°à«àª®àª¦àª¾"),
    "àª¸à«àª°àª¤": ("Surat", "Surat", "àª¸à«àª°àª¤"), "surat": ("Surat", "Surat", "àª¸à«àª°àª¤"),
    "àª¤àª¾àªªà«€": ("Tapi", "Tapi", "àª¤àª¾àªªà«€"), "tapi": ("Tapi", "Tapi", "àª¤àª¾àªªà«€"),
    "àª¨àªµàª¸àª¾àª°à«€": ("Navsari", "Navsari", "àª¨àªµàª¸àª¾àª°à«€"), "navsari": ("Navsari", "Navsari", "àª¨àªµàª¸àª¾àª°à«€"),
    "àª¡àª¾àª‚àª—": ("The Dangs", "Dang", "àª¡àª¾àª‚àª—"), "dang": ("The Dangs", "Dang", "àª¡àª¾àª‚àª—"),
    "àªµàª²àª¸àª¾àª¡": ("Valsad", "Valsad", "àªµàª²àª¸àª¾àª¡"), "valsad": ("Valsad", "Valsad", "àªµàª²àª¸àª¾àª¡"),
    "àª¸à«àª°à«‡àª¨à«àª¦à«àª°àª¨àª—àª°": ("Surendranagar", "Surendranagar", "àª¸à«àª°à«‡àª¨à«àª¦à«àª°àª¨àª—àª°"), "surendranagar": ("Surendranagar", "Surendranagar", "àª¸à«àª°à«‡àª¨à«àª¦à«àª°àª¨àª—àª°"),
    "àª®à«‹àª°àª¬à«€": ("Morbi", "Morbi", "àª®à«‹àª°àª¬à«€"), "morbi": ("Morbi", "Morbi", "àª®à«‹àª°àª¬à«€"),
    "àªœàª¾àª®àª¨àª—àª°": ("Jamnagar", "Jamnagar", "àªœàª¾àª®àª¨àª—àª°"), "jamnagar": ("Jamnagar", "Jamnagar", "àªœàª¾àª®àª¨àª—àª°"),
    "àª¦à«àªµàª¾àª°àª•àª¾": ("Devbhumi Dwarka", "Dwarka", "àª¦à«‡àªµàª­à«‚àª®àª¿ àª¦à«àªµàª¾àª°àª•àª¾"), "dwarka": ("Devbhumi Dwarka", "Dwarka", "àª¦à«‡àªµàª­à«‚àª®àª¿ àª¦à«àªµàª¾àª°àª•àª¾"),
    "àªªà«‹àª°àª¬àª‚àª¦àª°": ("Porbandar", "Porbandar", "àªªà«‹àª°àª¬àª‚àª¦àª°"), "porbandar": ("Porbandar", "Porbandar", "àªªà«‹àª°àª¬àª‚àª¦àª°"),
    "àª°àª¾àªœàª•à«‹àªŸ": ("Rajkot", "Rajkot", "àª°àª¾àªœàª•à«‹àªŸ"), "rajkot": ("Rajkot", "Rajkot", "àª°àª¾àªœàª•à«‹àªŸ"),
    "àª¬à«‹àªŸàª¾àª¦": ("Botad", "Botad", "àª¬à«‹àªŸàª¾àª¦"), "botad": ("Botad", "Botad", "àª¬à«‹àªŸàª¾àª¦"),
    "àªœà«‚àª¨àª¾àª—àª¢": ("Junagadh", "Junagadh", "àªœà«‚àª¨àª¾àª—àª¢"), "junagadh": ("Junagadh", "Junagadh", "àªœà«‚àª¨àª¾àª—àª¢"),
    "àª…àª®àª°à«‡àª²à«€": ("Amreli", "Amreli", "àª…àª®àª°à«‡àª²à«€"), "amreli": ("Amreli", "Amreli", "àª…àª®àª°à«‡àª²à«€"),
    "àª­àª¾àªµàª¨àª—àª°": ("Bhavnagar", "Bhavnagar", "àª­àª¾àªµàª¨àª—àª°"), "bhavnagar": ("Bhavnagar", "Bhavnagar", "àª­àª¾àªµàª¨àª—àª°"),
    "àª—à«€àª° àª¸à«‹àª®àª¨àª¾àª¥": ("Gir Somnath", "Gir Somnath", "àª—à«€àª° àª¸à«‹àª®àª¨àª¾àª¥"), "gir somnath": ("Gir Somnath", "Gir Somnath", "àª—à«€àª° àª¸à«‹àª®àª¨àª¾àª¥"),
}
STATE_EN_TO_GUJ = {
    "jammu & kashmir": ("àªœàª®à«àª®à«-àª•àª¾àª¶à«àª®à«€àª°", "north"), "jammu and kashmir": ("àªœàª®à«àª®à«-àª•àª¾àª¶à«àª®à«€àª°", "north"),
    "ladakh": ("àª²àª¦à«àª¦àª¾àª–", "north"), "himachal pradesh": ("àª¹àª¿àª®àª¾àªšàª²", "north"),
    "punjab": ("àªªàª‚àªœàª¾àª¬", "north"), "uttarakhand": ("àª‰àª¤à«àª¤àª°àª¾àª–àª‚àª¡", "north"),
    "haryana": ("àª¹àª°àª¿àª¯àª¾àª£àª¾", "north"), "delhi": ("àª¦àª¿àª²à«àª¹à«€", "north"), "nct of delhi": ("àª¦àª¿àª²à«àª¹à«€", "north"),
    "rajasthan": ("àª°àª¾àªœàª¸à«àª¥àª¾àª¨", "west"), "uttar pradesh": ("àª‰àª¤à«àª¤àª° àªªà«àª°àª¦à«‡àª¶", "north"),
    "bihar": ("àª¬àª¿àª¹àª¾àª°", "east"), "gujarat": ("àª—à«àªœàª°àª¾àª¤", "west"),
    "madhya pradesh": ("àª®àª§à«àª¯ àªªà«àª°àª¦à«‡àª¶", "central"), "jharkhand": ("àªàª¾àª°àª–àª‚àª¡", "east"),
    "west bengal": ("àªªàª¶à«àªšàª¿àª® àª¬àª‚àª—àª¾àª³", "east"), "chhattisgarh": ("àª›àª¤à«àª¤à«€àª¸àª—àª¢", "central"),
    "odisha": ("àª“àª¡àª¿àª¶àª¾", "east"), "orissa": ("àª“àª¡àª¿àª¶àª¾", "east"),
    "maharashtra": ("àª®àª¹àª¾àª°àª¾àª·à«àªŸà«àª°", "west"), "telangana": ("àª¤à«‡àª²àª‚àª—àª¾àª£àª¾", "south"),
    "karnataka": ("àª•àª°à«àª£àª¾àªŸàª•", "south"), "goa": ("àª—à«‹àªµàª¾", "west"),
    "andhra pradesh": ("àª†àª‚àª§à«àª° àªªà«àª°àª¦à«‡àª¶", "south"), "kerala": ("àª•à«‡àª°àª³", "south"),
    "tamil nadu": ("àª¤àª®àª¿àª²àª¨àª¾àª¡à«", "south"), "assam": ("àª†àª¸àª¾àª®", "east"),
    "arunachal pradesh": ("àª…àª°à«àª£àª¾àªšàª²", "east"), "meghalaya": ("àª®à«‡àª˜àª¾àª²àª¯", "east"),
    "manipur": ("àª®àª£àª¿àªªà«àª°", "east"), "mizoram": ("àª®àª¿àªà«‹àª°àª®", "east"),
    "nagaland": ("àª¨àª¾àª—àª¾àª²à«‡àª¨à«àª¡", "east"), "tripura": ("àª¤à«àª°àª¿àªªà«àª°àª¾", "east"), "sikkim": ("àª¸àª¿àª•à«àª•àª¿àª®", "east"),
}

ZONE_COLORS = {
    "kutch": "#DCE775", "north": "#F8BBD0", "central": "#FFCC80",
    "saurashtra": "#CE93D8", "south": "#80DEEA", "west": "#DCE775", "east": "#80DEEA",
}
PASTEL_PALETTE = ["#FEF08A", "#BAE6FD", "#FBCFE8", "#BBF7D0", "#DDD6FE", "#FED7AA", "#99F6E4", "#FECACA", "#E9D5FF", "#BFDBFE", "#FDE68A", "#C7D2FE"]

GUJARAT_RIVERS_GEO = [
    ("àª¨àª°à«àª®àª¦àª¾ àª¨àª¦à«€", [(74.1, 21.85), (73.5, 21.88), (73.0, 21.72), (72.6, 21.68)]),
    ("àª¤àª¾àªªà«€ àª¨àª¦à«€", [(74.2, 21.25), (73.5, 21.28), (72.8, 21.12), (72.65, 21.05)]),
    ("àª¸àª¾àª¬àª°àª®àª¤à«€ àª¨àª¦à«€", [(72.9, 24.1), (72.65, 23.2), (72.55, 22.6), (72.35, 22.25)]),
    ("àª®àª¹à«€ àª¨àª¦à«€", [(73.8, 23.3), (73.3, 22.8), (72.95, 22.35), (72.7, 22.2)]),
    ("àª¬àª¨àª¾àª¸ àª¨àª¦à«€", [(72.6, 24.4), (72.0, 24.1), (71.5, 23.8)]),
]

INDIA_RIVERS_GEO = [
    ("àª—àª‚àª—àª¾ àª¨àª¦à«€", [(78.2, 30.1), (80.5, 26.5), (83.0, 25.3), (86.5, 25.2), (88.2, 23.0)]),
    ("àª¯àª®à«àª¨àª¾ àª¨àª¦à«€", [(77.2, 28.6), (78.0, 27.1), (81.8, 25.4)]),
    ("àª¨àª°à«àª®àª¦àª¾ àª¨àª¦à«€", [(81.5, 22.7), (77.0, 22.1), (73.0, 21.7)]),
    ("àª—à«‹àª¦àª¾àªµàª°à«€ àª¨àª¦à«€", [(73.8, 19.9), (78.0, 18.8), (82.1, 16.8)]),
    ("àª•à«ƒàª·à«àª£àª¾ àª¨àª¦à«€", [(74.0, 17.8), (77.5, 16.3), (80.9, 15.8)]),
]

def _stitch_overpass_ways_to_polygons(members):
    segments = []
    for m in members:
        if m.get("type") == "way" and m.get("role", "outer") in ("outer", "") and m.get("geometry"):
            pts = [(pt["lon"], pt["lat"]) for pt in m["geometry"]]
            if len(pts) >= 2:
                segments.append(pts)
    if not segments:
        return []

    rings = []
    while segments:
        ring = list(segments.pop(0))
        changed = True
        while changed:
            changed = False
            start_pt, end_pt = ring[0], ring[-1]
            if len(ring) > 3 and abs(start_pt[0] - end_pt[0]) < 1e-4 and abs(start_pt[1] - end_pt[1]) < 1e-4:
                break
            for idx, seg in enumerate(segments):
                if abs(seg[0][0] - end_pt[0]) < 1e-4 and abs(seg[0][1] - end_pt[1]) < 1e-4:
                    ring.extend(seg[1:])
                    segments.pop(idx)
                    changed = True
                    break
                elif abs(seg[-1][0] - end_pt[0]) < 1e-4 and abs(seg[-1][1] - end_pt[1]) < 1e-4:
                    ring.extend(list(reversed(seg[:-1])))
                    segments.pop(idx)
                    changed = True
                    break
                elif abs(seg[-1][0] - start_pt[0]) < 1e-4 and abs(seg[-1][1] - start_pt[1]) < 1e-4:
                    ring = seg[:-1] + ring
                    segments.pop(idx)
                    changed = True
                    break
                elif abs(seg[0][0] - start_pt[0]) < 1e-4 and abs(seg[0][1] - start_pt[1]) < 1e-4:
                    ring = list(reversed(seg[1:])) + ring
                    segments.pop(idx)
                    changed = True
                    break
        if len(ring) >= 4:
            rings.append(ring)
    return rings

def _fetch_nominatim_polygon(query_str):
    try:
        q_enc = urllib.parse.quote(query_str)
        url = f"[https://nominatim.openstreetmap.org/search?q=](https://nominatim.openstreetmap.org/search?q=){q_enc}&format=geojson&polygon_geojson=1&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "PalajSmartSchoolTeacherApp/7.0 (education)"})
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("features"):
                feat = data["features"][0]
                polys = _extract_polygons_from_geom(feat.get("geometry") or {})
                disp = (feat.get("properties") or {}).get("display_name", "")
                return polys, disp
    except Exception:
        pass
    return [], ""

def _parse_local_target_from_query(raw_query, spec=None):
    q = (raw_query or "").strip()
    ql = q.lower()

    is_taluka_req = any(w in ql for w in ("taluka", "taluko", "taluk", "àª¤àª¾àª²à«àª•àª¾", "àª¤àª¾àª²à«àª•à«‹"))
    is_district_req = any(w in ql for w in ("district", "jilla", "jillo", "àªœàª¿àª²à«àª²àª¾", "àªœàª¿àª²à«àª²à«‹"))

    if is_taluka_req:
        for alias_k, canonical_k in TALUKA_ALIASES.items():
            if alias_k in ql:
                td = BUILTIN_TALUKA_DATA[canonical_k]
                return {
                    "kind": "taluka",
                    "canonical": canonical_k,
                    "label_gu": td["guj"],
                    "en_1": td["en"],
                    "en_2": td["en"],
                    "search_queries": [f"{td['en']} taluka, Gujarat, India", f"{td['en']}, Gujarat, India"]
                }

    if not is_taluka_req:
        for key_k, (en_primary, en_alt, guj_label) in GUJ_TO_EN_DISTRICT.items():
            if key_k.lower() in ql:
                return {
                    "kind": "district",
                    "canonical": en_primary.lower(),
                    "label_gu": f"{guj_label} àªœàª¿àª²à«àª²à«‹",
                    "en_1": en_primary,
                    "en_2": en_alt,
                    "search_queries": [f"{en_primary} district, Gujarat, India", f"{en_alt} district, Gujarat, India"]
                }

    has_sub_kw = is_taluka_req or is_district_req or any(w in ql for w in ("village", "villages", "gam", "àª—àª¾àª®", "àª¨àª—àª°", "àª¶àª¹à«‡àª°"))
    if has_sub_kw:
        cleaned = re.sub(
            r"\b(taluka|taluko|taluk|district|jilla|jillo|village|villages|gam|all|sathe|sath|no|na|ni|nu|naksho|map|banavi|apo|batavo|with|of|in|the|and|ane|ana|badhaj|badha|had|sarahdi|k|ke)\b",
            " ",
            ql,
            flags=re.IGNORECASE
        )
        cleaned = re.sub(r"(àª¤àª¾àª²à«àª•àª¾àª¨à«‹|àª¤àª¾àª²à«àª•àª¾àª¨àª¾|àª¤àª¾àª²à«àª•àª¾àª¨à«€|àª¤àª¾àª²à«àª•à«‹|àª¤àª¾àª²à«àª•àª¾|àª—àª¾àª®àª¨à«‹|àª—àª¾àª®àª¨àª¾|àª—àª¾àª®|àª¨àª•àª¶à«‹|àª¬àª¨àª¾àªµà«€|àª†àªªà«‹|àª¬àª¤àª¾àªµà«‹|àª¸àª¾àª¥à«‡|àª¬àª§àª¾àªœ|àª¬àª§àª¾|àª…àª¨à«‡|àª¨à«‹|àª¨àª¾|àª¨à«€)", " ", cleaned)
        place_name = re.sub(r"\s+", " ", cleaned).strip(" ,.-?!")
        if not place_name and spec:
            leg = spec.get("legend") or []
            if leg:
                place_name = str(leg[0].get("label", "")).replace("àª¤àª¾àª²à«àª•à«‹", "").replace("àª¨àª¾ àª—àª¾àª®à«‹", "").strip()
        if place_name:
            for alias_k, canonical_k in TALUKA_ALIASES.items():
                if alias_k in place_name.lower():
                    td = BUILTIN_TALUKA_DATA[canonical_k]
                    return {
                        "kind": "taluka",
                        "canonical": canonical_k,
                        "label_gu": td["guj"],
                        "en_1": td["en"],
                        "en_2": td["en"],
                        "search_queries": [f"{td['en']} taluka, Gujarat, India", f"{td['en']}, Gujarat, India"]
                    }
            kind_str = "taluka" if is_taluka_req else "place"
            lbl = f"{place_name.title()} {'àª¤àª¾àª²à«àª•à«‹' if is_taluka_req else ''}".strip()
            return {
                "kind": kind_str,
                "canonical": place_name.lower(),
                "label_gu": lbl,
                "en_1": place_name.title(),
                "en_2": place_name.title(),
                "search_queries": [f"{place_name} taluka, Gujarat, India", f"{place_name}, Gujarat, India"]
            }

    return None

@st.cache_data(show_spinner=False)
def fetch_any_local_geodata(kind, canonical, en_1, en_2, search_queries_tuple):
    os.makedirs("geo_cache", exist_ok=True)
    safe_tag = re.sub(r"[^a-zA-Z0-9_]", "_", f"{kind}_{canonical}".lower())[:40]
    cache_file = f"geo_cache/local_geo_{safe_tag}_v2.json"
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                cached = json.load(f)
                if cached.get("main_polys"):
                    return cached
        except Exception:
            pass

    main_polys = []
    sub_polys = []
    villages = []

    if kind == "district":
        names_regex = f"({en_1}|{en_2})"
        overpass_ql = f"""
        [out:json][timeout:12];
        area["name"="Gujarat"]["admin_level"="4"]->.guj;
        relation(area.guj)["boundary"="administrative"]["admin_level"="5"]["name"~"{names_regex}",i]->.dist;
        .dist out geom;
        .dist map_to_area->.distArea;
        relation(area.distArea)["boundary"="administrative"]["admin_level"="6"];
        out geom;
        node(area.distArea)["place"~"^(city|town|village)$"];
        out body;
        """
        for ep in ("[https://overpass-api.de/api/interpreter](https://overpass-api.de/api/interpreter)", "[https://overpass.kumi.systems/api/interpreter](https://overpass.kumi.systems/api/interpreter)"):
            try:
                req = urllib.request.Request(ep, data=f"data={urllib.parse.quote(overpass_ql)}".encode("utf-8"), headers={"User-Agent": "PalajSmartSchoolTeacherApp/7.0"})
                with urllib.request.urlopen(req, timeout=13) as resp:
                    data = json.loads(resp.read().decode("utf-8"))
                    for el in data.get("elements", []):
                        etype = el.get("type")
                        tags = el.get("tags") or {}
                        if etype == "relation" and tags.get("boundary") == "administrative":
                            lvl = str(tags.get("admin_level", ""))
                            rings = _stitch_overpass_ways_to_polygons(el.get("members", []))
                            if lvl == "5" and rings:
                                main_polys.extend(rings)
                            elif lvl == "6" and rings:
                                t_gu = tags.get("name:gu") or tags.get("name") or ""
                                t_gu = re.sub(r"\s*(Taluka|Sub-District|àª¤àª¾àª²à«àª•à«‹)\s*$", "", t_gu, flags=re.IGNORECASE).strip()
                                sub_polys.append({"name": t_gu, "polys": rings})
                        elif etype == "node" and "place" in tags:
                            v_gu = tags.get("name:gu") or tags.get("name") or ""
                            if v_gu:
                                villages.append({"lon": float(el["lon"]), "lat": float(el["lat"]), "name": v_gu, "type": tags.get("place", "village")})
                    if main_polys:
                        break
            except Exception:
                continue

    if not main_polys:
        for sq in search_queries_tuple:
            polys, _ = _fetch_nominatim_polygon(sq)
            if polys:
                main_polys = polys
                break

    if not main_polys:
        if kind == "taluka" and canonical in BUILTIN_TALUKA_DATA:
            td = BUILTIN_TALUKA_DATA[canonical]
            main_polys = td["poly"]
            villages = td["villages"]
        elif kind == "district" and canonical in ("mahesana", "mehsana"):
            for tk, td in BUILTIN_TALUKA_DATA.items():
                sub_polys.append({"name": td["guj"].replace(" àª¤àª¾àª²à«àª•à«‹", ""), "polys": td["poly"]})
                villages.extend(td["villages"])
            main_polys = [[(71.92, 23.60), (72.18, 23.89), (72.49, 23.98), (72.66, 24.12), (72.89, 24.11), (72.84, 23.46), (72.53, 23.46), (72.44, 23.18), (72.18, 23.20), (71.93, 23.41), (71.92, 23.60)]]

    if main_polys:
        result = {"main_polys": main_polys, "sub_polys": sub_polys, "villages": villages}
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(result, f)
        return result
    return None

@st.cache_data(show_spinner=False)
def load_real_geojson(kind="gujarat"):
    os.makedirs("geo_cache", exist_ok=True)
    if kind == "gujarat":
        local_path = "geo_cache/gujarat_real_districts.geojson"
        urls = [
            "[https://raw.githubusercontent.com/geohacker/india/master/district/india_district.geojson](https://raw.githubusercontent.com/geohacker/india/master/district/india_district.geojson)",
            "[https://raw.githubusercontent.com/datameet/maps/master/Districts/Census_2011/2011_Dist.geojson](https://raw.githubusercontent.com/datameet/maps/master/Districts/Census_2011/2011_Dist.geojson)",
        ]
    elif kind == "world":
        local_path = "geo_cache/world_countries.geojson"
        urls = ["[https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json](https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json)"]
    else:
        local_path = "geo_cache/india_real_states.geojson"
        urls = [
            "[https://raw.githubusercontent.com/geohacker/india/master/state/india_state.geojson](https://raw.githubusercontent.com/geohacker/india/master/state/india_state.geojson)",
            "[https://raw.githubusercontent.com/Subhash9325/GeoJson-Data-of-Indian-States/master/Indian_States](https://raw.githubusercontent.com/Subhash9325/GeoJson-Data-of-Indian-States/master/Indian_States)",
        ]

    if os.path.exists(local_path):
        try:
            with open(local_path, "r", encoding="utf-8") as f:
                cached = json.load(f)
                if cached.get("features"):
                    return cached
        except Exception:
            pass

    for u in urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = json.loads(resp.read().decode("utf-8"))
                if kind == "gujarat":
                    guj_feats = []
                    for feat in raw.get("features", []):
                        props = feat.get("properties") or {}
                        st_val = str(props.get("NAME_1") or props.get("ST_NM") or props.get("state") or "").lower()
                        if "gujarat" in st_val:
                            guj_feats.append(feat)
                    if len(guj_feats) >= 20:
                        data = {"type": "FeatureCollection", "features": guj_feats}
                        with open(local_path, "w", encoding="utf-8") as f:
                            json.dump(data, f)
                        return data
                else:
                    if raw.get("features"):
                        with open(local_path, "w", encoding="utf-8") as f:
                            json.dump(raw, f)
                        return raw
        except Exception:
            continue
    return None

def _extract_polygons_from_geom(geom):
    gtype = geom.get("type")
    coords = geom.get("coordinates", [])
    polys = []
    if gtype == "Polygon":
        if coords:
            polys.append(coords[0])
    elif gtype == "MultiPolygon":
        for poly in coords:
            if poly:
                polys.append(poly[0])
    return polys

def _polygon_centroid(pts):
    if not pts:
        return (0, 0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (sum(xs) / len(xs), sum(ys) / len(ys))

def _query_asks_only_subset(raw_query):
    q = (raw_query or "").lower()
    return any(w in q for w in ("àª«àª•à«àª¤", "àª®àª¾àª¤à«àª°", "fakt", "matra", "only", "àªœàª¿àª²à«àª²àª¾àª¨à«‹", "àªœàª¿àª²à«àª²àª¾àª“àª¨à«‹", "àª°àª¾àªœà«àª¯à«‹àª¨à«‹"))

def build_interactive_local_html(place_label_gu, live_geo):
    if not HAS_FOLIUM or not live_geo or not live_geo.get("main_polys"):
        return None
    all_pts = [pt for ring in live_geo["main_polys"] for pt in ring]
    if not all_pts:
        return None
    c_lon = sum(p[0] for p in all_pts) / len(all_pts)
    c_lat = sum(p[1] for p in all_pts) / len(all_pts)

    m = folium.Map(location=[c_lat, c_lon], zoom_start=11, tiles="OpenStreetMap")

    for idx_t, t in enumerate(live_geo.get("sub_polys", [])):
        fc = PASTEL_PALETTE[idx_t % len(PASTEL_PALETTE)]
        for ring in t["polys"]:
            latlngs = [[p[1], p[0]] for p in ring]
            folium.Polygon(
                locations=latlngs,
                color="#334155",
                weight=1.6,
                dash_array="5, 5",
                fill=True,
                fill_color=fc,
                fill_opacity=0.35,
                tooltip=f"àª¤àª¾àª²à«àª•à«‹: {t['name']}"
            ).add_to(m)

    for ring in live_geo["main_polys"]:
        latlngs = [[p[1], p[0]] for p in ring]
        folium.Polygon(
            locations=latlngs,
            color="#B91C1C",
            weight=3.5,
            fill=(len(live_geo.get("sub_polys", [])) == 0),
            fill_color="#FEF08A",
            fill_opacity=0.22,
            tooltip=f"{place_label_gu} (àª®à«àª–à«àª¯ àª¸àª°àª¹àª¦)"
        ).add_to(m)

    for v in live_geo.get("villages", []):
        is_town = v.get("type") in ("city", "town")
        folium.CircleMarker(
            location=[v["lat"], v["lon"]],
            radius=7 if is_town else 4.5,
            color="#DC2626" if is_town else "#0F766E",
            fill=True,
            fill_color="#DC2626" if is_town else "#14B8A6",
            fill_opacity=0.92,
            tooltip=f"{'àª¶àª¹à«‡àª°/àª®à«àª–à«àª¯ àª®àª¥àª•' if is_town else 'àª—àª¾àª®'}: {v['name']}"
        ).add_to(m)

    return m._repr_html_()

def render_textbook_map_png(spec, raw_query=""):
    if not HAS_MPL:
        return None
    font_path = get_pdf_font()
    fp_title = font_manager.FontProperties(fname=font_path, size=14, weight="bold") if font_path else None
    fp_sub = font_manager.FontProperties(fname=font_path, size=10.5, weight="bold") if font_path else None
    fp_lbl = font_manager.FontProperties(fname=font_path, size=8.5, weight="bold") if font_path else None
    fp_leg = font_manager.FontProperties(fname=font_path, size=8.5) if font_path else None
    fp_small = font_manager.FontProperties(fname=font_path, size=8.0, weight="bold") if font_path else None
    fp_village = font_manager.FontProperties(fname=font_path, size=7.2, weight="bold") if font_path else None

    fig = plt.figure(figsize=(13.6, 8.8), dpi=220)
    fig.patch.set_facecolor("#F5F5F4")

    bg_ax = fig.add_axes([0, 0, 1, 1])
    bg_ax.set_xlim(0, 100)
    bg_ax.set_ylim(0, 100)
    bg_ax.axis("off")
    bg_ax.add_patch(patches.FancyBboxPatch((1.5, 2), 97, 96, boxstyle="round,pad=0.4", facecolor="#FAF8F5", edgecolor="#78716C", linewidth=1.8))

    local_target = _parse_local_target_from_query(raw_query, spec)
    region = str(spec.get("region", "gujarat")).lower()
    if local_target:
        region = "local"
        spec["title"] = f"{local_target['label_gu']} àª¨à«‹ àª¨àª•àª¶à«‹ (àª¸àª°àª¹àª¦ àª…àª¨à«‡ àª—àª¾àª®à«‹ àª¸àª¹àª¿àª¤)"

    bg_ax.text(50, 94.8, spec.get("header_top", "àª¸àª¾àª®àª¾àªœàª¿àª• àªµàª¿àªœà«àªžàª¾àª¨ - àª¨àª•àª¶àª¾ àªªà«‚àª°à«àª¤àª¿"), ha="center", va="center", color="#1E293B", fontproperties=fp_title)
    bg_ax.text(50, 91.2, spec.get("title", "àª­à«Œàª—à«‹àª²àª¿àª• / àª°àª¾àªœàª•à«€àª¯ àª¨àª•àª¶à«‹"), ha="center", va="center", color="#B91C1C", fontproperties=fp_sub)

    map_ax = fig.add_axes([0.035, 0.055, 0.72, 0.82])
    map_ax.set_facecolor("#E0F2FE")
    for spine in map_ax.spines.values():
        spine.set_edgecolor("#475569")
        spine.set_linewidth(1.4)
    map_ax.set_xticks([])
    map_ax.set_yticks([])

    highlights = spec.get("highlights", [])
    hl_map = {str(h.get("place", "")).strip(): h for h in highlights if h.get("place")}
    only_selected = bool(spec.get("only_selected", False)) or (_query_asks_only_subset(raw_query) and len(hl_map) >= 1)

    if region == "local":
        lt = local_target or {"kind": "district", "canonical": "mahesana", "label_gu": "àª®àª¹à«‡àª¸àª¾àª£àª¾ àªœàª¿àª²à«àª²à«‹", "en_1": "Mahesana", "en_2": "Mehsana", "search_queries": ["Mahesana district, Gujarat, India"]}
        live_geo = fetch_any_local_geodata(lt["kind"], lt["canonical"], lt["en_1"], lt["en_2"], tuple(lt["search_queries"]))

        if live_geo and live_geo.get("main_polys"):
            all_x, all_y = [], []
            sub_polys = live_geo.get("sub_polys", [])
            villages = live_geo.get("villages", [])

            for idx_t, t in enumerate(sub_polys):
                fc_t = PASTEL_PALETTE[idx_t % len(PASTEL_PALETTE)]
                for poly in t["polys"]:
                    map_ax.add_patch(patches.Polygon(
                        poly, closed=True, facecolor=fc_t,
                        edgecolor="#334155", linestyle="--", linewidth=1.4, alpha=0.92, joinstyle="round", zorder=2
                    ))
                    for px, py in poly:
                        all_x.append(px)
                        all_y.append(py)
                if t["polys"] and t.get("name"):
                    cx_t, cy_t = _polygon_centroid(max(t["polys"], key=len))
                    map_ax.text(
                        cx_t, cy_t, f"àª¤àª¾. {t['name']}", ha="center", va="center",
                        color="#1E1B4B", fontproperties=fp_small,
                        bbox=dict(boxstyle="round,pad=0.20", facecolor="#FFFFFF", edgecolor="#6366F1", linewidth=1.0, alpha=0.92),
                        zorder=6
                    )

            for poly in live_geo["main_polys"]:
                map_ax.add_patch(patches.Polygon(
                    poly, closed=True,
                    facecolor=("none" if sub_polys else "#FEF9C3"),
                    edgecolor="#B91C1C", linewidth=3.0, alpha=1.0, joinstyle="round", zorder=4
                ))
                for px, py in poly:
                    all_x.append(px)
                    all_y.append(py)

            v_lons = [v["lon"] for v in villages if v["type"] == "village"]
            v_lats = [v["lat"] for v in villages if v["type"] == "village"]
            if v_lons:
                map_ax.scatter(v_lons, v_lats, s=26, color="#0F766E", edgecolors="#FFFFFF", linewidths=0.7, alpha=0.95, zorder=5)

            for tw in [v for v in villages if v["type"] in ("city", "town")]:
                map_ax.plot(tw["lon"], tw["lat"], marker="^", markersize=10, color="#DC2626", markeredgecolor="#FFFFFF", markeredgewidth=1.1, zorder=7)
                map_ax.text(
                    tw["lon"], tw["lat"] + 0.006, tw["name"],
                    ha="center", va="bottom", color="#991B1B", fontproperties=fp_small,
                    bbox=dict(boxstyle="round,pad=0.15", facecolor="#FEF2F2", edgecolor="#DC2626", linewidth=0.8),
                    zorder=8
                )

            if all_x and all_y:
                min_lon, max_lon = min(all_x), max(all_x)
                min_lat, max_lat = min(all_y), max(all_y)
                labeled_cells = set()
                grid_cols = 18 if lt["kind"] == "taluka" else 14
                grid_rows = 20 if lt["kind"] == "taluka" else 16
                cell_w = max((max_lon - min_lon) / grid_cols, 0.006)
                cell_h = max((max_lat - min_lat) / grid_rows, 0.005)
                for v in villages:
                    if v["type"] in ("city", "town"):
                        continue
                    gx = int((v["lon"] - min_lon) / cell_w)
                    gy = int((v["lat"] - min_lat) / cell_h)
                    if (gx, gy) not in labeled_cells:
                        labeled_cells.add((gx, gy))
                        map_ax.text(
                            v["lon"], v["lat"] - 0.003, v["name"][:18],
                            ha="center", va="top", color="#0F172A", fontproperties=fp_village, zorder=6
                        )

                dx = max((max_lon - min_lon) * 0.14, 0.025)
                dy = max((max_lat - min_lat) * 0.14, 0.025)
                map_ax.set_xlim(min_lon - dx, max_lon + dx)
                map_ax.set_ylim(min_lat - dy, max_lat + dy)
                map_ax.set_aspect("equal", adjustable="datalim")

            leg_list = [{"color": "#B91C1C", "label": f"{lt['label_gu']} àª¸àª°àª¹àª¦"}]
            if sub_polys:
                leg_list.append({"color": "#FEF08A", "label": f"àª¤àª¾àª²à«àª•àª¾ àª¸àª°àª¹àª¦ ({len(sub_polys)} àª¤àª¾àª²à«àª•àª¾)"})
            leg_list.append({"color": "#DC2626", "label": "àª®à«àª–à«àª¯ àª®àª¥àª• / àª¶àª¹à«‡àª°"})
            leg_list.append({"color": "#0F766E", "label": f"àª—àª¾àª®àª¡àª¾àª“ ({len(villages)} àª—àª¾àª®)"})
            spec["legend"] = leg_list
        else:
            map_ax.text(0.5, 0.5, f"âš ï¸ {lt['label_gu']} àª¨à«‹ àª¨àª•àª¶à«‹ àª²à«‹àª¡ àª¥àªˆ àª¶àª•à«àª¯à«‹ àª¨àª¥à«€.", transform=map_ax.transAxes, ha="center", va="center", color="#991B1B", fontproperties=fp_sub)

    elif region == "world":
        geo = load_real_geojson("world")
        if geo and geo.get("features"):
            all_x, all_y = [], []
            for idx_w, feat in enumerate(geo["features"]):
                props = feat.get("properties") or {}
                raw_name = str(props.get("name") or "").strip()
                is_india = "india" in raw_name.lower()
                matched_hl = next((v for k, v in hl_map.items() if k.lower() in raw_name.lower()), None)
                if only_selected and not matched_hl:
                    continue
                fc = "#EF4444" if is_india else (matched_hl.get("color", "#FDE047") if matched_hl else PASTEL_PALETTE[idx_w % len(PASTEL_PALETTE)])
                polys = _extract_polygons_from_geom(feat.get("geometry") or {})
                for poly in polys:
                    map_ax.add_patch(patches.Polygon(poly, closed=True, facecolor=fc, edgecolor="#334155", linewidth=0.8, alpha=0.95))
                    for px, py in poly:
                        all_x.append(px)
                        all_y.append(py)
                if (is_india or matched_hl) and polys:
                    cx, cy = _polygon_centroid(max(polys, key=len))
                    lbl = matched_hl.get("label") if matched_hl else "àª­àª¾àª°àª¤"
                    map_ax.text(cx, cy, lbl, ha="center", va="center", color="#0F172A", fontproperties=fp_lbl)
            if all_x and all_y:
                if only_selected:
                    dx, dy = max((max(all_x)-min(all_x))*0.15, 2.0), max((max(all_y)-min(all_y))*0.15, 2.0)
                    map_ax.set_xlim(min(all_x) - dx, max(all_x) + dx)
                    map_ax.set_ylim(min(all_y) - dy, max(all_y) + dy)
                else:
                    map_ax.set_xlim(-175, 180)
                    map_ax.set_ylim(-58, 84)
                map_ax.set_aspect("equal", adjustable="datalim")

    elif region == "india":
        geo = load_real_geojson("india")
        if geo and geo.get("features"):
            all_x, all_y = [], []
            for idx_st, feat in enumerate(geo["features"]):
                props = feat.get("properties") or {}
                raw_name = str(props.get("NAME_1") or props.get("ST_NM") or props.get("state") or "").strip()
                guj_name, zone = STATE_EN_TO_GUJ.get(raw_name.lower(), (raw_name, "central"))
                matched_hl = next((v for k, v in hl_map.items() if k in guj_name or guj_name in k or k.lower() in raw_name.lower()), None)
                if only_selected and not matched_hl:
                    continue
                fc = matched_hl.get("color", PASTEL_PALETTE[idx_st % len(PASTEL_PALETTE)]) if matched_hl else ZONE_COLORS.get(zone, "#E2E8F0")
                ec = "#B91C1C" if matched_hl else "#1E293B"
                lw = 2.0 if matched_hl else 0.9

                polys = _extract_polygons_from_geom(feat.get("geometry") or {})
                biggest = max(polys, key=len) if polys else []
                for poly in polys:
                    map_ax.add_patch(patches.Polygon(poly, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, alpha=0.96, joinstyle="round"))
                    for px, py in poly:
                        all_x.append(px)
                        all_y.append(py)
                if biggest:
                    cx, cy = _polygon_centroid(biggest)
                    map_ax.text(cx, cy, guj_name, ha="center", va="center", color="#0F172A", fontproperties=fp_small)
                    if matched_hl and matched_hl.get("label") and matched_hl.get("label") != guj_name:
                        map_ax.text(cx, cy - 0.9, f"â–² {matched_hl.get('label')[:16]}", ha="center", va="center", color="#991B1B", fontproperties=fp_lbl)
            if spec.get("show_rivers", False) and not only_selected:
                for r_name, pts in INDIA_RIVERS_GEO:
                    xs, ys = zip(*pts)
                    map_ax.plot(xs, ys, color="#0284C7", linewidth=2.4)
                    map_ax.text(xs[1], ys[1] + 0.5, r_name, ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)
            if all_x and all_y:
                dx = max((max(all_x) - min(all_x)) * 0.14, 1.0)
                dy = max((max(all_y) - min(all_y)) * 0.14, 1.0)
                map_ax.set_xlim(min(all_x) - dx, max(all_x) + dx)
                map_ax.set_ylim(min(all_y) - dy, max(all_y) + dy)
                map_ax.set_aspect("equal", adjustable="datalim")
                if not only_selected:
                    map_ax.text(min(all_x) + 3.5, min(all_y) + 6.0, "àª…àª°àª¬ àª¸àª¾àª—àª°", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)
                    map_ax.text(max(all_x) - 8.5, min(all_y) + 6.0, "àª¬àª‚àª—àª¾àª³àª¨à«€ àª–àª¾àª¡à«€", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)

    elif region == "gujarat":
        geo = load_real_geojson("gujarat")
        if geo and geo.get("features"):
            all_x, all_y = [], []
            for idx_d, feat in enumerate(geo["features"]):
                props = feat.get("properties") or {}
                raw_dist = str(props.get("NAME_2") or props.get("DISTRICT") or props.get("dtname") or props.get("district") or "").strip()
                guj_name, zone = DISTRICT_EN_TO_GUJ.get(raw_dist.lower(), (raw_dist, "central"))
                matched_hl = next((v for k, v in hl_map.items() if k in guj_name or guj_name in k or k.lower() in raw_dist.lower()), None)

                if only_selected and not matched_hl:
                    continue

                fc = matched_hl.get("color", PASTEL_PALETTE[idx_d % len(PASTEL_PALETTE)]) if matched_hl else ZONE_COLORS.get(zone, "#E2E8F0")
                ec = "#B91C1C" if matched_hl else "#1E293B"
                lw = 2.2 if matched_hl else 0.95

                polys = _extract_polygons_from_geom(feat.get("geometry") or {})
                biggest = max(polys, key=len) if polys else []
                for poly in polys:
                    map_ax.add_patch(patches.Polygon(poly, closed=True, facecolor=fc, edgecolor=ec, linewidth=lw, alpha=0.96, joinstyle="round"))
                    for px, py in poly:
                        all_x.append(px)
                        all_y.append(py)
                if biggest:
                    cx, cy = _polygon_centroid(biggest)
                    map_ax.text(cx, cy, guj_name, ha="center", va="center", color="#0F172A", fontproperties=fp_lbl if only_selected else fp_small)
                    if matched_hl and matched_hl.get("label") and matched_hl.get("label") != guj_name:
                        map_ax.text(cx, cy - 0.18, f"â–² {matched_hl.get('label')[:16]}", ha="center", va="center", color="#991B1B", fontproperties=fp_small)

            if spec.get("show_rivers", False):
                for r_name, pts in GUJARAT_RIVERS_GEO:
                    xs, ys = zip(*pts)
                    if only_selected and all_x and all_y:
                        if not any((min(all_x) <= x <= max(all_x) and min(all_y) <= y <= max(all_y)) for x, y in pts):
                            continue
                    map_ax.plot(xs, ys, color="#0284C7", linewidth=2.6)
                    map_ax.text(xs[1], ys[1] + 0.10, r_name, ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)

            if all_x and all_y:
                dx = max((max(all_x) - min(all_x)) * 0.14, 0.25)
                dy = max((max(all_y) - min(all_y)) * 0.14, 0.25)
                map_ax.set_xlim(min(all_x) - dx, max(all_x) + dx)
                map_ax.set_ylim(min(all_y) - dy, max(all_y) + dy)
                map_ax.set_aspect("equal", adjustable="datalim")
                if not only_selected:
                    map_ax.text(69.5, 22.65, "àª•àªšà«àª›àª¨à«‹ àª…àª–àª¾àª¤", ha="center", va="center", color="#0369A1", fontproperties=fp_small)
                    map_ax.text(72.35, 21.45, "àª–àª‚àª­àª¾àª¤àª¨à«‹ àª…àª–àª¾àª¤", ha="center", va="center", color="#0369A1", fontproperties=fp_small)
                    map_ax.text(70.2, 20.45, "àª…àª°àª¬ àª¸àª¾àª—àª°", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)

    map_ax.text(0.95, 0.94, "àª‰àª¤à«àª¤àª°", transform=map_ax.transAxes, ha="center", va="center", color="#0F172A", fontproperties=fp_lbl)
    map_ax.annotate("", xy=(0.95, 0.91), xytext=(0.95, 0.80), xycoords="axes fraction", textcoords="axes fraction", arrowprops=dict(arrowstyle="->", lw=2.2, color="#0F172A"))

    bg_ax.add_patch(patches.FancyBboxPatch((77.2, 5.5), 20.0, 82.0, boxstyle="round,pad=0.35", facecolor="#FFFFFF", edgecolor="#94A3B8", linewidth=1.3))
    bg_ax.text(87.2, 84.8, "ðŸ“Œ àª¸àª‚àªœà«àªžàª¾ àª¸à«‚àªšàª¿", ha="center", va="center", color="#3730A3", fontproperties=fp_sub)
    bg_ax.plot([78.8, 95.6], [82.4, 82.4], color="#CBD5E1", linewidth=1)

    default_legends = {
        "gujarat": [{"color": "#DCE775", "label": "àª•àªšà«àª› àªªà«àª°àª¦à«‡àª¶"}, {"color": "#F8BBD0", "label": "àª‰àª¤à«àª¤àª° àª—à«àªœàª°àª¾àª¤"}, {"color": "#FFCC80", "label": "àª®àª§à«àª¯ àª—à«àªœàª°àª¾àª¤"}, {"color": "#CE93D8", "label": "àª¸à«Œàª°àª¾àª·à«àªŸà«àª°"}, {"color": "#80DEEA", "label": "àª¦àª•à«àª·àª¿àª£ àª—à«àªœàª°àª¾àª¤"}],
        "india": [{"color": "#F8BBD0", "label": "àª‰àª¤à«àª¤àª° àª­àª¾àª°àª¤"}, {"color": "#FFCC80", "label": "àª®àª§à«àª¯ àª­àª¾àª°àª¤"}, {"color": "#DCE775", "label": "àªªàª¶à«àªšàª¿àª® àª­àª¾àª°àª¤"}, {"color": "#80DEEA", "label": "àªªà«‚àª°à«àªµ àª­àª¾àª°àª¤"}, {"color": "#CE93D8", "label": "àª¦àª•à«àª·àª¿àª£ àª­àª¾àª°àª¤"}],
        "world": [{"color": "#EF4444", "label": "àª­àª¾àª°àª¤ àª¦à«‡àª¶"}, {"color": "#FDE68A", "label": "àªµàª¿àª¶à«àªµàª¨àª¾ àª¦à«‡àª¶à«‹"}],
        "local": [{"color": "#B91C1C", "label": "àª®à«àª–à«àª¯ àª¸àª°àª¹àª¦"}, {"color": "#0F766E", "label": "àª—àª¾àª®àª¡àª¾àª“ (Villages)"}],
    }
    legend_items = spec.get("legend") or default_legends.get(region, default_legends["gujarat"])
    for idx_l, li in enumerate(legend_items[:9]):
        ly = 78.0 - idx_l * 7.8
        bg_ax.add_patch(patches.Rectangle((78.8, ly - 1.6), 3.4, 3.2, facecolor=li.get("color", "#FDE047"), edgecolor="#334155", linewidth=1))
        bg_ax.text(83.3, ly, str(li.get("label", ""))[:22], ha="left", va="center", color="#0F172A", fontproperties=fp_leg)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=220)
    plt.close(fig)
    return buf.getvalue()

def build_math_fraction_svg(query_text):
    q = (query_text or "").translate(str.maketrans("à«¦à«§à«¨à«©à«ªà««à«¬à«­à«®à«¯", "0123456789")).lower()
    if "àª¤à«àª°àª¿àª•à«‹àª£" in q or "triangle" in q or "trikon" in q:
        return '<svg width="100%" viewBox="0 0 520 290" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">ðŸ“ àª¤à«àª°àª¿àª•à«‹àª£àª¨à«€ àª†àª•à«ƒàª¤àª¿ àª…àª¨à«‡ àª¤à«‡àª¨àª¾ àª…àª‚àª—à«‹</text><polygon points="260,60 130,235 390,235" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="48" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">àª¶àª¿àª°à«‹àª¬àª¿àª‚àª¦à« A</text><text x="105" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">àª¶àª¿àª°à«‹àª¬àª¿àª‚àª¦à« B</text><text x="415" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">àª¶àª¿àª°à«‹àª¬àª¿àª‚àª¦à« C</text><text x="260" y="258" text-anchor="middle" font-size="13" font-weight="bold" fill="#0F172A">àªªàª¾àª¯à«‹ BC (à«© àª¬àª¾àªœà«, à«© àª–à«‚àª£àª¾)</text></svg>'
    if "àªšà«‹àª°àª¸" in q or "àª²àª‚àª¬àªšà«‹àª°àª¸" in q or "square" in q or "rectangle" in q or "choras" in q:
        is_rect = "àª²àª‚àª¬àªšà«‹àª°àª¸" in q or "rectangle" in q
        w = 240 if is_rect else 160
        x0 = 260 - w // 2
        return f'<svg width="100%" viewBox="0 0 520 290" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">ðŸ“ {"àª²àª‚àª¬àªšà«‹àª°àª¸" if is_rect else "àªšà«‹àª°àª¸"} àª¨à«€ àª†àª•à«ƒàª¤àª¿</text><rect x="{x0}" y="68" width="{w}" height="155" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="255" text-anchor="middle" font-size="13" font-weight="bold" fill="#3730A3">àª¦àª°à«‡àª• àª–à«‚àª£à«‹ à«¯à«¦Â° (àª•àª¾àªŸàª–à«‚àª£à«‹)</text></svg>'

    word_to_num = {"àª¬à«‡": 2, "2": 2, "àª¤à«àª°àª£": 3, "3": 3, "àªšàª¾àª°": 4, "4": 4, "àªªàª¾àª‚àªš": 5, "5": 5, "àª›": 6, "6": 6, "àª¸àª¾àª¤": 7, "7": 7, "àª†àª ": 8, "8": 8}
    total_parts = 3
    for w, n in word_to_num.items():
        if re.search(rf"{w}\s*(?:àª­àª¾àª—|àª¸àª®àª¾àª¨ àª­àª¾àª—|àªŸà«àª•àª¡àª¾|parts|bhag)", q):
            total_parts = n
            break
    frac_match = re.search(r"(\d+)\s*/\s*(\d+)", q)
    num, den = (int(frac_match.group(1)), int(frac_match.group(2))) if frac_match else (1, total_parts)
    if den == 0:
        den = total_parts

    cx, cy, r = 160, 165, 105
    palette = ["#93C5FD", "#86EFAC", "#FDE047", "#FDBA74", "#F9A8D4", "#C4B5FD", "#5EEAD4", "#FCA5A5"]
    left_slices, right_slices = [], []
    for i in range(total_parts):
        a1, a2 = -90 + (360.0 / total_parts) * i, -90 + (360.0 / total_parts) * (i + 1)
        x1, y1, x2, y2 = cx + r * math.cos(math.radians(a1)), cy + r * math.sin(math.radians(a1)), cx + r * math.cos(math.radians(a2)), cy + r * math.sin(math.radians(a2))
        left_slices.append(f'<path d="M {cx},{cy} L {x1:.1f},{y1:.1f} A {r},{r} 0 {1 if (a2-a1)>180 else 0},1 {x2:.1f},{y2:.1f} Z" fill="{palette[i % len(palette)]}" stroke="#1E293B" stroke-width="2.2"/>')
        mid_a = math.radians((a1 + a2) / 2)
        left_slices.append(f'<text x="{cx + (r * 0.58) * math.cos(mid_a):.1f}" y="{cy + (r * 0.58) * math.sin(mid_a):.1f}" text-anchor="middle" dominant-baseline="middle" font-size="14" font-weight="bold" fill="#0F172A">àª­àª¾àª— {i+1}</text>')

    cx2, cy2, disp_den, disp_num = 430, 165, max(den, 1), min(num, max(den, 1))
    for i in range(disp_den):
        a1, a2 = -90 + (360.0 / disp_den) * i, -90 + (360.0 / disp_den) * (i + 1)
        x1, y1, x2, y2 = cx2 + r * math.cos(math.radians(a1)), cy2 + r * math.sin(math.radians(a1)), cx2 + r * math.cos(math.radians(a2)), cy2 + r * math.sin(math.radians(a2))
        fill_c, txt_c = ("#4338CA", "#FFFFFF") if i < disp_num else ("#F1F5F9", "#334155")
        right_slices.append(f'<path d="M {cx2},{cy2} L {x1:.1f},{y1:.1f} A {r},{r} 0 {1 if (a2-a1)>180 else 0},1 {x2:.1f},{y2:.1f} Z" fill="{fill_c}" stroke="#1E293B" stroke-width="2.2"/>' if disp_den > 1 else f'<circle cx="{cx2}" cy="{cy2}" r="{r}" fill="{fill_c}" stroke="#1E293B" stroke-width="2.2"/>')
        mid_a = math.radians((a1 + a2) / 2)
        right_slices.append(f'<text x="{cx2 + (r * 0.55) * math.cos(mid_a):.1f}" y="{cy2 + (r * 0.55) * math.sin(mid_a):.1f}" text-anchor="middle" dominant-baseline="middle" font-size="14" font-weight="bold" fill="{txt_c}">1/{disp_den}</text>')

    return f'<svg width="100%" viewBox="0 0 600 330" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="600" height="330" rx="12" fill="#FFFFFF"/><text x="300" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">ðŸ“ àª—àª£àª¿àª¤ àª†àª•à«ƒàª¤àª¿: àªµàª°à«àª¤à«àª³àª¨àª¾ {total_parts} àª­àª¾àª— àª…àª¨à«‡ {num}/{den} àª…àªªà«‚àª°à«àª£àª¾àª‚àª•</text>{"".join(left_slices)}<text x="{cx}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#0F172A">à«§. àªµàª°à«àª¤à«àª³àª¨àª¾ {total_parts} àª¸àª®àª¾àª¨ àª­àª¾àª—</text>{"".join(right_slices)}<text x="{cx2}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#4338CA">à«¨. àª°àª‚àª—à«€àª¨ àª­àª¾àª— = {num}/{den}</text></svg>'

def detect_default_map_spec(query_text):
    q = (query_text or "").lower()
    lt = _parse_local_target_from_query(query_text)
    if lt:
        return {
            "region": "local",
            "header_top": "àª¸àª¾àª®àª¾àªœàª¿àª• àªµàª¿àªœà«àªžàª¾àª¨ - àª¨àª•àª¶àª¾ àªªà«‚àª°à«àª¤àª¿",
            "title": f"{lt['label_gu']} àª¨à«‹ àª¨àª•àª¶à«‹ (àª¸àª°àª¹àª¦ àª…àª¨à«‡ àª—àª¾àª®à«‹ àª¸àª¹àª¿àª¤)",
        }

    if any(w in q for w in ("àªµàª¿àª¶à«àªµ", "world", "àª¦à«àª¨àª¿àª¯àª¾", "àª–àª‚àª¡à«‹", "àª®àª¹àª¾àª¸àª¾àª—àª°")):
        return {"region": "world", "header_top": "àª¸àª¾àª®àª¾àªœàª¿àª• àªµàª¿àªœà«àªžàª¾àª¨ - àªµàª¿àª¶à«àªµ àª¨àª•àª¶àª¾ àªªà«‚àª°à«àª¤àª¿", "title": "àªµàª¿àª¶à«àªµàª¨à«‹ àª­à«Œàª—à«‹àª²àª¿àª• àª…àª¨à«‡ àª°àª¾àªœàª•à«€àª¯ àª¨àª•àª¶à«‹"}
    if any(w in q for w in ("àª­àª¾àª°àª¤", "india", "àª®àª—àª§", "àª¦àª¿àª²à«àª¹à«€", "àª®àª¹àª¾àª°àª¾àª·à«àªŸà«àª°", "àª°àª¾àªœàª¸à«àª¥àª¾àª¨", "àªªàª‚àªœàª¾àª¬", "àª¬àª¿àª¹àª¾àª°", "àª—àª‚àª—àª¾", "àª¹àª¿àª®àª¾àª²àª¯")):
        show_riv = any(w in q for w in ("àª¨àª¦à«€", "nadi", "river", "àª—àª‚àª—àª¾", "àª¯àª®à«àª¨àª¾", "àª—à«‹àª¦àª¾àªµàª°à«€"))
        return {"region": "india", "header_top": "àª¸àª¾àª®àª¾àªœàª¿àª• àªµàª¿àªœà«àªžàª¾àª¨ - àª­àª¾àª°àª¤ àª¨àª•àª¶àª¾ àªªà«‚àª°à«àª¤àª¿", "title": "àª­àª¾àª°àª¤àª¨à«‹ àª°àª¾àªœàª•à«€àª¯ àª…àª¨à«‡ àª­à«Œàª—à«‹àª²àª¿àª• àª¨àª•àª¶à«‹", "show_rivers": show_riv}
    show_riv = any(w in q for w in ("àª¨àª¦à«€", "nadi", "river", "àª¨àª°à«àª®àª¦àª¾", "àª¤àª¾àªªà«€", "àª¸àª¾àª¬àª°àª®àª¤à«€"))
    return {"region": "gujarat", "header_top": "àª¸àª¾àª®àª¾àªœàª¿àª• àªµàª¿àªœà«àªžàª¾àª¨ - àª¨àª•àª¶àª¾ àªªà«‚àª°à«àª¤àª¿", "title": "àª—à«àªœàª°àª¾àª¤àª¨à«‹ àª°àª¾àªœàª•à«€àª¯ àª¨àª•àª¶à«‹", "show_rivers": show_riv}

def extract_or_build_map_bytes(content, is_map_query=False, raw_query=""):
    map_img_bytes = None
    clean_text = content
    if "```map_json" in clean_text:
        m = re.search(r"```map_json\s*([\s\S]*?)```", clean_text)
        if m:
            try:
                spec = json.loads(m.group(1).strip())
                if spec.get("region") in ("village", "blo_village"):
                    spec["region"] = "local"
                map_img_bytes = render_textbook_map_png(spec, raw_query=raw_query)
            except Exception:
                map_img_bytes = render_textbook_map_png(detect_default_map_spec(raw_query), raw_query=raw_query)
        clean_text = re.sub(r"```map_json[\s\S]*?```", "", clean_text)
    if is_map_query and not map_img_bytes:
        map_img_bytes = render_textbook_map_png(detect_default_map_spec(raw_query), raw_query=raw_query)
    clean_text = re.sub(r"```(?!svg|xml|html)[a-zA-Z]*\n[\s\S]*?```", "", clean_text)
    return map_img_bytes, clean_text

def render_message_with_visuals(content, image_bytes=None, msg_idx=0, math_svg=None, is_map_query=False, raw_query="", cached_map_bytes=None):
    map_img_bytes = cached_map_bytes
    clean_text = content
    if map_img_bytes is None and ("```map_json" in content or is_map_query):
        map_img_bytes, clean_text = extract_or_build_map_bytes(content, is_map_query=is_map_query, raw_query=raw_query)
    else:
        clean_text = re.sub(r"```map_json[\s\S]*?```", "", clean_text)
        clean_text = re.sub(r"```(?!svg|xml|html)[a-zA-Z]*\n[\s\S]*?```", "", clean_text)

    final_img = map_img_bytes or (image_bytes if not is_map_query else None)
    if final_img:
        cap = "ðŸ—ºï¸ àªªàª¾àª à«àª¯àªªà«àª¸à«àª¤àª• àª¶à«ˆàª²à«€àª¨à«‹ àª…àª¸àª²à«€ àª­à«Œàª—à«‹àª²àª¿àª• àª¸àª°àª¹àª¦à«‹ àª¸àª¾àª¥à«‡àª¨à«‹ àª¨àª•àª¶à«‹" if map_img_bytes else "ðŸŽ¨ AI àª¦à«àªµàª¾àª°àª¾ àª¤à«ˆàª¯àª¾àª° àª•àª°à«‡àª² àªšàª¿àª¤à«àª° / àª†àª•à«ƒàª¤àª¿"
        st.image(final_img, caption=cap, use_container_width=True)
        _ = st.download_button(
            "â¬‡ï¸ àª¨àª•àª¶à«‹ / àªšàª¿àª¤à«àª° àª¡àª¾àª‰àª¨àª²à«‹àª¡ àª•àª°à«‹ (PNG)",
            data=final_img,
            file_name=f"palaj_{'map' if map_img_bytes else 'art'}_{msg_idx}.png",
            mime="image/png",
            key=f"dl_img_{msg_idx}"
        )

    if is_map_query and HAS_FOLIUM:
        lt = _parse_local_target_from_query(raw_query)
        if lt:
            live_geo = fetch_any_local_geodata(lt["kind"], lt["canonical"], lt["en_1"], lt["en_2"], tuple(lt["search_queries"]))
            html_map = build_interactive_local_html(lt["label_gu"], live_geo)
            if html_map:
                with st.expander(f"ðŸŒ {lt['label_gu']} àª¨à«‹ àª²àª¾àªˆàªµ àªà«‚àª® àª¨àª•àª¶à«‹ (àª¦àª°à«‡àª• àª—àª¾àª® àªœà«‹àªµàª¾ àªà«‚àª® àª•àª°à«‹)", expanded=True):
                    components.html(html_map, height=430, scrolling=False)

    if math_svg and not final_img:
        resp_math = make_svg_responsive(math_svg)
        components.html(f'<div style="background:#FFFFFF; border-radius:12px; padding:8px; text-align:center; border:2px solid #C7D2FE; width:100%; box-sizing:border-box;">{resp_math}</div>', height=340, scrolling=False)

    clean = re.sub(r"```(?:svg|xml|html)?\s*(<svg[\s\S]*?</svg>)\s*```", r"\1", clean_text, flags=re.IGNORECASE)
    if "<svg" in clean.lower() and "</svg>" in clean.lower():
        for part in re.split(r"(<svg[\s\S]*?</svg>)", clean, flags=re.IGNORECASE):
            if part.strip().lower().startswith("<svg"):
                if not final_img and not math_svg:
                    resp_svg = make_svg_responsive(part)
                    components.html(f'<div style="background:#FFFFFF; border-radius:12px; padding:8px; text-align:center; border:2px solid #C7D2FE; width:100%; box-sizing:border-box;">{resp_svg}</div>', height=360, scrolling=False)
            elif part.strip():
                st.markdown(part)
    else:
        st.markdown(clean)