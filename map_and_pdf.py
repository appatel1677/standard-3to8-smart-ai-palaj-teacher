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
    os.makedirs("geo_cache", exist_ok=True)
    local_candidates = [
        "NotoSansGujarati-Regular.ttf",
        "geo_cache/NotoSansGujarati-Regular.ttf",
        "C:/Windows/Fonts/Nirmala.ttf",
        "C:/Windows/Fonts/Shruti.ttf",
        "/usr/share/fonts/truetype/noto/NotoSansGujarati-Regular.ttf",
    ]
    for p in local_candidates:
        if os.path.exists(p) and os.path.getsize(p) > 20000:
            return p

    target = "geo_cache/NotoSansGujarati-Regular.ttf"
    font_urls = [
        "https://raw.githubusercontent.com/googlefonts/noto-fonts/main/hinted/ttf/NotoSansGujarati/NotoSansGujarati-Regular.ttf",
        "https://cdn.jsdelivr.net/gh/googlefonts/noto-fonts@main/hinted/ttf/NotoSansGujarati/NotoSansGujarati-Regular.ttf",
    ]
    for u in font_urls:
        try:
            req = urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=10) as resp:
                data = resp.read()
                if len(data) > 20000:
                    with open(target, "wb") as f:
                        f.write(data)
                    return target
        except Exception:
            continue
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
            svg_clean = re.sub(r"<svg\b", '<svg xmlns="http://www.w3.org/2000/svg"', svg_clean, count=1, flags=re.IGNORECASE)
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
    txt = txt.replace("**", "").replace("###", "").replace("##", "").replace("* ", "- ")
    txt = re.sub(r"[\U00010000-\U0010ffff]", "", txt)
    return txt.strip()


def _safe_pdf_text(text_str, has_gujarati_font):
    if has_gujarati_font:
        return text_str
    return text_str.encode("latin-1", "ignore").decode("latin-1").strip()


def build_pdf_bytes(messages):
    pdf = FPDF()
    pdf.set_auto_page_break(auto=True, margin=14)
    try:
        pdf.set_text_shaping(True)
    except Exception:
        pass

    font_path = get_pdf_font()
    has_guj = False
    if font_path:
        try:
            pdf.add_font("Gujarati", "", font_path)
            pdf.add_font("Gujarati", "B", font_path)
            has_guj = True
        except Exception:
            has_guj = False

    base_font = "Gujarati" if has_guj else "helvetica"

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
        raw_lbl = ("વિદ્યાર્થી / શિક્ષક પ્રશ્ન:" if is_user else "સ્માર્ટ AI શિક્ષક જવાબ:") if has_guj else ("Question:" if is_user else "AI Teacher Answer:")
        pdf.cell(0, 7, raw_lbl, new_x="LMARGIN", new_y="NEXT")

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
                p_str = _safe_pdf_text(para.strip(), has_guj)
                if p_str:
                    try:
                        pdf.multi_cell(0, 6.2, p_str, new_x="LMARGIN", new_y="NEXT")
                    except Exception:
                        pass
                else:
                    pdf.ln(2)

        pdf.ln(3)
        pdf.set_draw_color(226, 232, 240)
        if pdf.get_y() < 280:
            pdf.line(14, pdf.get_y(), 196, pdf.get_y())
        pdf.ln(3)

    out = pdf.output()
    return bytes(out) if isinstance(out, (bytes, bytearray)) else out.encode("latin-1")


TALUKA_INFO = {
    "kadi": {"guj": "કડી તાલુકો", "en": "Kadi", "hq": "કડી", "center": (72.335, 23.297), "rx": 0.14, "ry": 0.11},
    "jotana": {"guj": "જોટાણા તાલુકો", "en": "Jotana", "hq": "જોટાણા", "center": (72.135, 23.435), "rx": 0.11, "ry": 0.09},
    "mahesana": {"guj": "મહેસાણા તાલુકો", "en": "Mahesana", "hq": "મહેસાણા", "center": (72.369, 23.598), "rx": 0.16, "ry": 0.13},
    "visnagar": {"guj": "વિસનગર તાલુકો", "en": "Visnagar", "hq": "વિસનગર", "center": (72.550, 23.698), "rx": 0.12, "ry": 0.10},
    "unjha": {"guj": "ઊંઝા તાલુકો", "en": "Unjha", "hq": "ઊંઝા", "center": (72.393, 23.803), "rx": 0.10, "ry": 0.08},
    "vijapur": {"guj": "વિજાપુર તાલુકો", "en": "Vijapur", "hq": "વિજાપુર", "center": (72.752, 23.562), "rx": 0.15, "ry": 0.12},
    "vadnagar": {"guj": "વડનગર તાલુકો", "en": "Vadnagar", "hq": "વડનગર", "center": (72.634, 23.788), "rx": 0.11, "ry": 0.09},
    "kheralu": {"guj": "ખેરાલુ તાલુકો", "en": "Kheralu", "hq": "ખેરાલુ", "center": (72.615, 23.888), "rx": 0.12, "ry": 0.10},
    "satlasana": {"guj": "સતલાસણા તાલુકો", "en": "Satlasana", "hq": "સતલાસણા", "center": (72.825, 23.965), "rx": 0.14, "ry": 0.12},
    "becharaji": {"guj": "બેચરાજી તાલુકો", "en": "Becharaji", "hq": "બેચરાજી", "center": (72.041, 23.498), "rx": 0.15, "ry": 0.12},
}

KNOWN_VILLAGES_BY_TALUKA = {
    "becharaji": [
        ("બેચરાજી (મુખ્ય મથક)", "town", 0.00, 0.00),
        ("મોઢેરા", "village", 0.075, 0.065),
        ("શંખલપુર", "village", 0.022, -0.024),
        ("દેલવાડા", "village", -0.032, 0.036),
        ("ચાંદણકી", "village", 0.062, -0.030),
        ("કંથાવિયા", "village", -0.048, -0.020),
        ("રાણપુરા", "village", 0.045, 0.040),
        ("મેઉ", "village", -0.025, -0.045),
        ("સંતેજ", "village", 0.070, 0.014),
        ("વામજ", "village", -0.055, 0.012),
        ("ખારી", "village", 0.018, 0.055),
        ("ઉંટવાડા", "village", -0.018, -0.058),
    ],
    "mahesana": [
        ("મહેસાણા (મુખ્ય મથક)", "town", 0.00, 0.00),
        ("પલાજ", "village", 0.052, -0.032),
        ("લાંઘણજ", "village", 0.092, -0.082),
        ("આંબલિયાસણ", "village", 0.042, -0.095),
        ("ખેરવા", "village", 0.062, -0.052),
        ("જગુદણ", "village", 0.022, -0.075),
        ("લીંચ", "village", -0.062, -0.058),
        ("દેદીયાસણ", "village", -0.035, -0.012),
        ("બોરીયાવી", "village", 0.042, 0.045),
        ("નૂગર", "village", -0.025, 0.045),
        ("ગોઝારીયા", "village", 0.110, -0.042),
        ("મઉ", "village", 0.085, -0.012),
    ],
    "visnagar": [
        ("વિસનગર (મુખ્ય મથક)", "town", 0.00, 0.00),
        ("કાંસા", "village", -0.028, 0.018),
        ("વાલમ", "village", -0.062, 0.035),
        ("કડા", "village", 0.032, -0.038),
        ("તરભ", "village", -0.035, -0.048),
        ("પુદગામ", "village", 0.058, 0.032),
        ("સવાલા", "village", 0.012, 0.058),
        ("ઉમતા", "village", 0.065, 0.062),
    ],
    "kadi": [
        ("કડી (મુખ્ય મથક)", "town", 0.00, 0.00),
        ("નંદાસણ", "village", 0.075, 0.065),
        ("છત્રાલ", "village", 0.092, -0.022),
        ("થોળ", "village", 0.042, -0.072),
        ("કરાન્નગર", "village", 0.048, 0.032),
        ("બાવલુ", "village", -0.072, -0.048),
        ("લક્ષ્મીપુરા", "village", -0.055, 0.052),
        ("અલદેસણ", "village", -0.022, 0.070),
        ("વડાવલી", "village", -0.095, 0.015),
        ("કુંડાળ", "village", 0.012, -0.042),
    ],
}

KNOWN_VILLAGE_COORDS = {
    "modhera": (72.015, 23.583, "મોઢેરા ગામ", ["મોઢેરા સૂર્ય મંદિર", "બેચરાજી રોડ", "પુષ્પાવતી નદી કાંઠો", "ઉત્તર પરા", "દક્ષિણ વાસ"]),
    "મોઢેરા": (72.015, 23.583, "મોઢેરા ગામ", ["મોઢેરા સૂર્ય મંદિર", "બેચરાજી રોડ", "પુષ્પાવતી નદી કાંઠો", "ઉત્તર પરા", "દક્ષિણ વાસ"]),
    "palaj": (72.418, 23.545, "પલાજ ગામ", ["પલાજ પ્રાથમિક શાળા", "મહેસાણા રોડ", "ગામ તળાવ", "પટેલ વાસ", "ઠાકોર વાસ"]),
    "પલાજ": (72.418, 23.545, "પલાજ ગામ", ["પલાજ પ્રાથમિક શાળા", "મહેસાણા રોડ", "ગામ તળાવ", "પટેલ વાસ", "ઠાકોર વાસ"]),
    "becharaji": (72.041, 23.498, "બેચરાજી ગામ", ["બહુચરાજી માતા મંદિર", "મોઢેરા રોડ", "કડી રોડ", "બસ સ્ટેશન", "શંખલપુર રોડ"]),
    "બેચરાજી": (72.041, 23.498, "બેચરાજી ગામ", ["બહુચરાજી માતા મંદિર", "મોઢેરા રોડ", "કડી રોડ", "બસ સ્ટેશન", "શંખલપુર રોડ"]),
    "shankhalpur": (72.062, 23.475, "શંખલપુર ગામ", ["શંખલપુર મંદિર", "ગામ તળાવ", "મુખ્ય બજાર", "શાળા ફળી"]),
    "શંખલપુર": (72.062, 23.475, "શંખલપુર ગામ", ["શંખલપુર મંદિર", "ગામ તળાવ", "મુખ્ય બજાર", "શાળા ફળી"]),
}

TALUKA_ALIASES = {
    "કડી": "kadi", "kadi": "kadi",
    "જોટાણા": "jotana", "jotana": "jotana",
    "મહેસાણા": "mahesana", "મ્હેસાણા": "mahesana", "mahesana": "mahesana", "mehsana": "mahesana", "mhesana": "mahesana", "mahesna": "mahesana",
    "વિસનગર": "visnagar", "visnagar": "visnagar",
    "ઊંઝા": "unjha", "ઉંઝા": "unjha", "unjha": "unjha",
    "વિજાપુર": "vijapur", "vijapur": "vijapur",
    "વડનગર": "vadnagar", "vadnagar": "vadnagar",
    "ખેરાલુ": "kheralu", "kheralu": "kheralu",
    "સતલાસણા": "satlasana", "satlasana": "satlasana",
    "બેચરાજી": "becharaji", "બહુચરાજી": "becharaji", "becharaji": "becharaji", "bahucharaji": "becharaji",
}

DISTRICT_EN_TO_GUJ = {
    "kachchh": ("કચ્છ", "kutch"), "kutch": ("કચ્છ", "kutch"),
    "banaskantha": ("બનાસકાંઠા", "north"), "banas kantha": ("બનાસકાંઠા", "north"),
    "patan": ("પાટણ", "north"),
    "mahesana": ("મહેસાણા", "north"), "mehsana": ("મહેસાણા", "north"), "mhesana": ("મહેસાણા", "north"), "mahesna": ("મહેસાણા", "north"),
    "sabarkantha": ("સાબરકાંઠા", "north"), "sabar kantha": ("સાબરકાંઠા", "north"),
    "aravalli": ("અરવલ્લી", "north"), "arvalli": ("અરવલ્લી", "north"),
    "gandhinagar": ("ગાંધીનગર", "central"),
    "ahmadabad": ("અમદાવાદ", "central"), "ahmedabad": ("અમદાવાદ", "central"),
    "kheda": ("ખેડા", "central"),
    "mahisagar": ("મહીસાગર", "central"),
    "panchmahal": ("પંચમહાલ", "central"), "panch mahals": ("પંચમહાલ", "central"),
    "dohad": ("દાહોદ", "central"), "dahod": ("દાહોદ", "central"),
    "anand": ("આણંદ", "central"),
    "vadodara": ("વડોદરા", "central"),
    "chhotaudepur": ("છોટા ઉદેપુર", "central"), "chhota udaipur": ("છોટા ઉદેપુર", "central"),
    "bharuch": ("ભરૂચ", "south"),
    "narmada": ("નર્મદા", "south"),
    "surat": ("સુરત", "south"),
    "tapi": ("તાપી", "south"),
    "navsari": ("નવસારી", "south"),
    "the dangs": ("ડાંગ", "south"), "dang": ("ડાંગ", "south"), "dangs": ("ડાંગ", "south"),
    "valsad": ("વલસાડ", "south"),
    "surendranagar": ("સુરેન્દ્રનગર", "saurashtra"),
    "morbi": ("મોરબી", "saurashtra"),
    "jamnagar": ("જામનગર", "saurashtra"),
    "devbhumi dwarka": ("દેવભૂમિ દ્વારકા", "saurashtra"), "dwarka": ("દેવભૂમિ દ્વારકા", "saurashtra"),
    "porbandar": ("પોરબંદર", "saurashtra"),
    "rajkot": ("રાજકોટ", "saurashtra"),
    "botad": ("બોટાદ", "saurashtra"),
    "junagadh": ("જૂનાગઢ", "saurashtra"),
    "amreli": ("અમરેલી", "saurashtra"),
    "bhavnagar": ("ભાવનગર", "saurashtra"),
    "gir somnath": ("ગીર સોમનાથ", "saurashtra"),
}

GUJ_TO_EN_DISTRICT = {
    "મહેસાણા": ("Mahesana", "Mehsana", "મહેસાણા"),
    "મ્હેસાણા": ("Mahesana", "Mehsana", "મહેસાણા"),
    "mahesana": ("Mahesana", "Mehsana", "મહેસાણા"),
    "mehsana": ("Mahesana", "Mehsana", "મહેસાણા"),
    "mhesana": ("Mahesana", "Mehsana", "મહેસાણા"),
    "mahesna": ("Mahesana", "Mehsana", "મહેસાણા"),
    "કચ્છ": ("Kachchh", "Kutch", "કચ્છ"), "kutch": ("Kachchh", "Kutch", "કચ્છ"), "kachchh": ("Kachchh", "Kutch", "કચ્છ"),
    "બનાસકાંઠા": ("Banaskantha", "Banas Kantha", "બનાસકાંઠા"), "banaskantha": ("Banaskantha", "Banas Kantha", "બનાસકાંઠા"),
    "પાટણ": ("Patan", "Patan", "પાટણ"), "patan": ("Patan", "Patan", "પાટણ"),
    "સાબરકાંઠા": ("Sabarkantha", "Sabar Kantha", "સાબરકાંઠા"), "sabarkantha": ("Sabarkantha", "Sabar Kantha", "સાબરકાંઠા"),
    "અરવલ્લી": ("Aravalli", "Arvalli", "અરવલ્લી"), "aravalli": ("Aravalli", "Arvalli", "અરવલ્લી"),
    "ગાંધીનગર": ("Gandhinagar", "Gandhinagar", "ગાંધીનગર"), "gandhinagar": ("Gandhinagar", "Gandhinagar", "ગાંધીનગર"),
    "અમદાવાદ": ("Ahmadabad", "Ahmedabad", "અમદાવાદ"), "ahmedabad": ("Ahmadabad", "Ahmedabad", "અમદાવાદ"), "ahmadabad": ("Ahmadabad", "Ahmedabad", "અમદાવાદ"),
    "ખેડા": ("Kheda", "Kheda", "ખેડા"), "kheda": ("Kheda", "Kheda", "ખેડા"),
    "મહીસાગર": ("Mahisagar", "Mahisagar", "મહીસાગર"), "mahisagar": ("Mahisagar", "Mahisagar", "મહીસાગર"),
    "પંચમહાલ": ("Panchmahal", "Panch Mahals", "પંચમહાલ"), "panchmahal": ("Panchmahal", "Panch Mahals", "પંચમહાલ"),
    "દાહોદ": ("Dohad", "Dahod", "દાહોદ"), "dahod": ("Dohad", "Dahod", "દાહોદ"),
    "આણંદ": ("Anand", "Anand", "આણંદ"), "anand": ("Anand", "Anand", "આણંદ"),
    "વડોદરા": ("Vadodara", "Vadodara", "વડોદરા"), "vadodara": ("Vadodara", "Vadodara", "વડોદરા"),
    "છોટા ઉદેપુર": ("Chhotaudepur", "Chhota Udaipur", "છોટા ઉદેપુર"), "chhota udaipur": ("Chhotaudepur", "Chhota Udaipur", "છોટા ઉદેપુર"),
    "ભરૂચ": ("Bharuch", "Bharuch", "ભરૂચ"), "bharuch": ("Bharuch", "Bharuch", "ભરૂચ"),
    "નર્મદા": ("Narmada", "Narmada", "નર્મદા"), "narmada": ("Narmada", "Narmada", "નર્મદા"),
    "સુરત": ("Surat", "Surat", "સુરત"), "surat": ("Surat", "Surat", "સુરત"),
    "તાપી": ("Tapi", "Tapi", "તાપી"), "tapi": ("Tapi", "Tapi", "તાપી"),
    "નવસારી": ("Navsari", "Navsari", "નવસારી"), "navsari": ("Navsari", "Navsari", "નવસારી"),
    "ડાંગ": ("The Dangs", "Dang", "ડાંગ"), "dang": ("The Dangs", "Dang", "ડાંગ"),
    "વલસાડ": ("Valsad", "Valsad", "વલસાડ"), "valsad": ("Valsad", "Valsad", "વલસાડ"),
    "સુરેન્દ્રનગર": ("Surendranagar", "Surendranagar", "સુરેન્દ્રનગર"), "surendranagar": ("Surendranagar", "Surendranagar", "સુરેન્દ્રનગર"),
    "મોરબી": ("Morbi", "Morbi", "મોરબી"), "morbi": ("Morbi", "Morbi", "મોરબી"),
    "જામનગર": ("Jamnagar", "Jamnagar", "જામનગર"), "jamnagar": ("Jamnagar", "Jamnagar", "જામનગર"),
    "દ્વારકા": ("Devbhumi Dwarka", "Dwarka", "દેવભૂમિ દ્વારકા"), "dwarka": ("Devbhumi Dwarka", "Dwarka", "દેવભૂમિ દ્વારકા"),
    "પોરબંદર": ("Porbandar", "Porbandar", "પોરબંદર"), "porbandar": ("Porbandar", "Porbandar", "પોરબંદર"),
    "રાજકોટ": ("Rajkot", "Rajkot", "રાજકોટ"), "rajkot": ("Rajkot", "Rajkot", "રાજકોટ"),
    "બોટાદ": ("Botad", "Botad", "બોટાદ"), "botad": ("Botad", "Botad", "બોટાદ"),
    "જૂનાગઢ": ("Junagadh", "Junagadh", "જૂનાગઢ"), "junagadh": ("Junagadh", "Junagadh", "જૂનાગઢ"),
    "અમરેલી": ("Amreli", "Amreli", "અમરેલી"), "amreli": ("Amreli", "Amreli", "અમરેલી"),
    "ભાવનગર": ("Bhavnagar", "Bhavnagar", "ભાવનગર"), "bhavnagar": ("Bhavnagar", "Bhavnagar", "ભાવનગર"),
    "ગીર સોમનાથ": ("Gir Somnath", "Gir Somnath", "ગીર સોમનાથ"), "gir somnath": ("Gir Somnath", "Gir Somnath", "ગીર સોમનાથ"),
}

STATE_EN_TO_GUJ = {
    "jammu & kashmir": ("જમ્મુ-કાશ્મીર", "north"), "jammu and kashmir": ("જમ્મુ-કાશ્મીર", "north"),
    "ladakh": ("લદ્દાખ", "north"), "himachal pradesh": ("હિમાચલ", "north"),
    "punjab": ("પંજાબ", "north"), "uttarakhand": ("ઉત્તરાખંડ", "north"),
    "haryana": ("હરિયાણા", "north"), "delhi": ("દિલ્હી", "north"), "nct of delhi": ("દિલ્હી", "north"),
    "rajasthan": ("રાજસ્થાન", "west"), "uttar pradesh": ("ઉત્તર પ્રદેશ", "north"),
    "bihar": ("બિહાર", "east"), "gujarat": ("ગુજરાત", "west"),
    "madhya pradesh": ("મધ્ય પ્રદેશ", "central"), "jharkhand": ("ઝારખંડ", "east"),
    "west bengal": ("પશ્ચિમ બંગાળ", "east"), "chhattisgarh": ("છત્તીસગઢ", "central"),
    "odisha": ("ઓડિશા", "east"), "orissa": ("ઓડિશા", "east"),
    "maharashtra": ("મહારાષ્ટ્ર", "west"), "telangana": ("તેલંગાણા", "south"),
    "karnataka": ("કર્ણાટક", "south"), "goa": ("ગોવા", "west"),
    "andhra pradesh": ("આંધ્ર પ્રદેશ", "south"), "kerala": ("કેરળ", "south"),
    "tamil nadu": ("તમિલનાડુ", "south"), "assam": ("આસામ", "east"),
    "arunachal pradesh": ("અરુણાચલ", "east"), "meghalaya": ("મેઘાલય", "east"),
    "manipur": ("મણિપુર", "east"), "mizoram": ("મિઝોરમ", "east"),
    "nagaland": ("નાગાલેન્ડ", "east"), "tripura": ("ત્રિપુરા", "east"), "sikkim": ("સિક્કિમ", "east"),
}

ZONE_COLORS = {
    "kutch": "#DCE775", "north": "#F8BBD0", "central": "#FFCC80",
    "saurashtra": "#CE93D8", "south": "#80DEEA", "west": "#DCE775", "east": "#80DEEA",
}
PASTEL_PALETTE = ["#FEF08A", "#BAE6FD", "#FBCFE8", "#BBF7D0", "#DDD6FE", "#FED7AA", "#99F6E4", "#FECACA", "#E9D5FF", "#BFDBFE", "#FDE68A", "#C7D2FE"]

GUJARAT_RIVERS_GEO = [
    ("નર્મદા નદી", [(74.1, 21.85), (73.5, 21.88), (73.0, 21.72), (72.6, 21.68)]),
    ("તાપી નદી", [(74.2, 21.25), (73.5, 21.28), (72.8, 21.12), (72.65, 21.05)]),
    ("સાબરમતી નદી", [(72.9, 24.1), (72.65, 23.2), (72.55, 22.6), (72.35, 22.25)]),
    ("મહી નદી", [(73.8, 23.3), (73.3, 22.8), (72.95, 22.35), (72.7, 22.2)]),
    ("બનાસ નદી", [(72.6, 24.4), (72.0, 24.1), (71.5, 23.8)]),
]

INDIA_RIVERS_GEO = [
    ("ગંગા નદી", [(78.2, 30.1), (80.5, 26.5), (83.0, 25.3), (86.5, 25.2), (88.2, 23.0)]),
    ("યમુના નદી", [(77.2, 28.6), (78.0, 27.1), (81.8, 25.4)]),
    ("નર્મદા નદી", [(81.5, 22.7), (77.0, 22.1), (73.0, 21.7)]),
    ("ગોદાવરી નદી", [(73.8, 19.9), (78.0, 18.8), (82.1, 16.8)]),
    ("કૃષ્ણા નદી", [(74.0, 17.8), (77.5, 16.3), (80.9, 15.8)]),
]


def _build_organic_ring(cx, cy, rx, ry, seed_key="default", steps=36):
    h = abs(hash(seed_key))
    ring = []
    for k in range(steps):
        ang = (2.0 * math.pi * k) / steps
        wave = 0.88 + 0.14 * math.sin(3 * ang + (h % 7)) + 0.08 * math.cos(5 * ang + (h % 11))
        px = cx + rx * wave * math.cos(ang)
        py = cy + ry * wave * math.sin(ang)
        ring.append((px, py))
    ring.append(ring[0])
    return ring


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


def _clean_place_token(txt):
    s = re.sub(r"[\"'`*_~!?.,()\[\]{}:;/\\]+", " ", str(txt or ""))
    s = re.sub(r"\s+", " ", s).strip()
    return s


def _parse_local_target_from_query(raw_query, spec=None):
    q = _clean_place_token(raw_query)
    ql = q.lower()

    is_taluka_req = any(w in ql for w in ("taluka", "taluko", "taluk", "talukao",
                                         "તાલુકા", "તાલુકો", "તાલુકાઓ"))
    is_district_req = any(w in ql for w in ("district", "jilla", "jillo", "jillao",
                                            "જિલ્લા", "જિલ્લો", "જિલ્લાઓ"))
    is_village_req = any(w in ql for w in ("village", "villages", "gam", "gamnu", "gamno",
                                           "ગામ", "ગામો", "ગામનો", "ગામના", "ગામનું"))

    if is_district_req:
        for key_k, (en_primary, en_alt, guj_label) in GUJ_TO_EN_DISTRICT.items():
            if key_k.lower() in ql:
                return {
                    "kind": "district",
                    "canonical": en_primary.lower(),
                    "label_gu": f"{guj_label} જિલ્લો",
                    "en_1": en_primary,
                    "en_2": en_alt,
                }

    if is_taluka_req:
        for alias_k, canonical_k in TALUKA_ALIASES.items():
            if alias_k in ql:
                td = TALUKA_INFO[canonical_k]
                return {
                    "kind": "taluka",
                    "canonical": canonical_k,
                    "label_gu": td["guj"],
                    "en_1": td["en"],
                    "en_2": "Mehsana" if canonical_k == "mahesana" else td["en"],
                }

    if is_taluka_req or is_district_req or is_village_req:
        cleaned = re.sub(
            r"\b(taluka|taluko|taluk|talukao|district|jilla|jillo|jillao|village|villages|"
            r"gam|gamnu|gamno|gamna|all|sathe|sath|no|na|ni|nu|naksho|naksha|map|"
            r"banavi|banavo|apo|batavo|with|of|in|the|and|ane|ana|badhaj|badha|had|sarahdi|k|ke)\b",
            " ", ql, flags=re.IGNORECASE
        )
        guj_patterns = [
            "તાલુકાઓ", "તાલુકાનો", "તાલુકાના", "તાલુકાની", "તાલુકાનું", "તાલુકાને", "તાલુકો", "તાલુકા",
            "જિલ્લાઓ", "જિલ્લાનો", "જિલ્લાના", "જિલ્લાની", "જિલ્લાનું", "જિલ્લાને", "જિલ્લો", "જિલ્લા",
            "ગામોથી", "ગામોમાં", "ગામોને", "ગામોએ", "ગામોનો", "ગામોના", "ગામોની", "ગામોનું",
            "ગામનો", "ગામના", "ગામની", "ગામનું", "ગામને", "ગામો", "ગામ",
            "નકશાઓ", "નકશાનો", "નકશાના", "નકશો", "નકશા",
            "બનાવો", "બનાવી", "બતાવો", "આપો", "આપ",
            "સાથે", "સાથ", "માટે", "માં",
            "બધાજ", "બધા", "બધીજ", "બધી", "બધું",
            "અને", "નો", "ના", "ની", "નું", "ને",
        ]
        for pat in guj_patterns:
            cleaned = re.sub(
                r"(?<![\u0A80-\u0AFF])" + re.escape(pat) + r"(?![\u0A80-\u0AFF])",
                " ", cleaned
            )

        place_name = _clean_place_token(cleaned)

        if not place_name and spec:
            candidates = []
            if spec.get("place"):
                candidates.append(str(spec["place"]))
            if spec.get("title"):
                candidates.append(str(spec["title"]))
            for leg in spec.get("legend") or []:
                lbl = str(leg.get("label", "")).strip()
                if lbl:
                    candidates.append(lbl)
            for c in candidates:
                for pat in guj_patterns:
                    c = re.sub(
                        r"(?<![\u0A80-\u0AFF])" + re.escape(pat) + r"(?![\u0A80-\u0AFF])",
                        " ", c
                    )
                c = _clean_place_token(c)
                if c:
                    place_name = c
                    break

        if place_name:
            if is_taluka_req:
                return {"kind": "taluka", "canonical": place_name.lower(),
                        "label_gu": f"{place_name} તાલુકો",
                        "en_1": place_name, "en_2": place_name}
            elif is_district_req:
                return {"kind": "district", "canonical": place_name.lower(),
                        "label_gu": f"{place_name} જિલ્લો",
                        "en_1": place_name, "en_2": place_name}
            elif is_village_req:
                return {"kind": "village", "canonical": place_name.lower(),
                        "label_gu": f"{place_name} ગામ",
                        "en_1": place_name, "en_2": place_name}
            else:
                return {"kind": "place", "canonical": place_name.lower(),
                        "label_gu": place_name,
                        "en_1": place_name, "en_2": place_name}

    return None


@st.cache_data(show_spinner=False)
def fetch_any_local_geodata(kind, canonical, en_1, en_2):
    main_polys = []
    sub_polys = []
    villages = []

    if kind == "village":
        kv = KNOWN_VILLAGE_COORDS.get(canonical) or KNOWN_VILLAGE_COORDS.get(en_1.lower())
        if kv:
            v_lon, v_lat, v_title, sub_places = kv
        else:
            h = abs(hash(canonical))
            v_lon = 72.05 + ((h % 60) - 30) * 0.008
            v_lat = 23.52 + (((h // 60) % 60) - 30) * 0.007
            v_title = f"{en_1} ગામ"
            sub_places = [f"{en_1} પ્રાથમિક શાળા", f"{en_1} મુખ્ય બજાર", f"{en_1} તળાવ", "ઉત્તર ફળી", "દક્ષિણ વાસ"]

        main_polys = [_build_organic_ring(v_lon, v_lat, 0.036, 0.029, seed_key=f"vil_{canonical}")]
        villages.append({"lon": v_lon, "lat": v_lat, "name": f"{v_title} (મુખ્ય કેન્દ્ર)", "type": "town"})
        offsets = [
            (-0.015, 0.011), (0.017, 0.009), (-0.014, -0.013),
            (0.015, -0.012), (0.003, 0.016), (-0.020, -0.002)
        ]
        for idx_sp, sp_name in enumerate(sub_places[:len(offsets)]):
            dlon, dlat = offsets[idx_sp]
            villages.append({"lon": v_lon + dlon, "lat": v_lat + dlat, "name": sp_name, "type": "village"})
        return {"main_polys": main_polys, "sub_polys": sub_polys, "villages": villages}

    if kind == "district":
        guj_dist_geo = load_real_geojson("gujarat")
        if guj_dist_geo and guj_dist_geo.get("features"):
            for feat in guj_dist_geo["features"]:
                props = feat.get("properties") or {}
                d_name = str(props.get("NAME_2") or props.get("DISTRICT") or props.get("dtname") or "").lower()
                if en_1.lower() in d_name or en_2.lower() in d_name:
                    main_polys = _extract_polygons_from_geom(feat.get("geometry") or {})
                    break

        if not main_polys:
            main_polys = [_build_organic_ring(72.37, 23.59, 0.42, 0.34, seed_key=f"dist_{canonical}")]

        for idx_t, (t_key, t_info) in enumerate(TALUKA_INFO.items()):
            tc_lon, tc_lat = t_info["center"]
            t_ring = _build_organic_ring(tc_lon, tc_lat, t_info["rx"] * 0.72, t_info["ry"] * 0.72, seed_key=f"sub_{t_key}", steps=24)
            sub_polys.append({"name": t_info["guj"].replace(" તાલુકો", ""), "polys": [t_ring]})
            t_hq_name = t_info.get("hq") or t_info["guj"].replace(" તાલુકો", "")
            villages.append({"lon": tc_lon, "lat": tc_lat, "name": f"{t_hq_name} (તાલુકા મથક)", "type": "town" if idx_t == 2 else "village"})

        return {"main_polys": main_polys, "sub_polys": sub_polys, "villages": villages}

    t_info = TALUKA_INFO.get(canonical)
    if t_info:
        cx_b, cy_b = t_info["center"]
        rx, ry = t_info["rx"], t_info["ry"]
    else:
        h = abs(hash(canonical))
        cx_b = 72.10 + ((h % 50) - 25) * 0.012
        cy_b = 23.55 + (((h // 50) % 50) - 25) * 0.010
        rx, ry = 0.14, 0.11

    main_polys = [_build_organic_ring(cx_b, cy_b, rx, ry, seed_key=f"tal_{canonical}", steps=40)]
    kv_list = KNOWN_VILLAGES_BY_TALUKA.get(canonical)
    if not kv_list:
        t_gu_base = t_info["guj"].replace(" તાલુકો", "") if t_info else en_1
        kv_list = [
            (f"{t_gu_base} (મુખ્ય મથક)", "town", 0.00, 0.00),
            (f"{t_gu_base} ઉત્તર ગામ", "village", 0.015, 0.045),
            (f"{t_gu_base} દક્ષિણ ગામ", "village", -0.015, -0.045),
            (f"{t_gu_base} પૂર્વ ગામ", "village", 0.055, 0.010),
            (f"{t_gu_base} પશ્ચિમ ગામ", "village", -0.055, -0.010),
            (f"{t_gu_base} મધ્ય ગામ", "village", 0.028, -0.025),
        ]

    for idx_kv, (vname, vtype, dlon, dlat) in enumerate(kv_list):
        if idx_kv == 0:
            villages.append({"lon": cx_b, "lat": cy_b, "name": vname, "type": vtype})
        else:
            villages.append({"lon": cx_b + dlon, "lat": cy_b + dlat, "name": vname, "type": vtype})

    return {"main_polys": main_polys, "sub_polys": sub_polys, "villages": villages}


@st.cache_data(show_spinner=False)
def load_real_geojson(kind="gujarat"):
    os.makedirs("geo_cache", exist_ok=True)
    if kind == "gujarat":
        local_path = "geo_cache/gujarat_real_districts.geojson"
        urls = [
            "https://raw.githubusercontent.com/geohacker/india/master/district/india_district.geojson",
            "https://raw.githubusercontent.com/datameet/maps/master/Districts/Census_2011/2011_Dist.geojson",
        ]
    elif kind == "world":
        local_path = "geo_cache/world_countries.geojson"
        urls = ["https://raw.githubusercontent.com/johan/world.geo.json/master/countries.geo.json"]
    else:
        local_path = "geo_cache/india_real_states.geojson"
        urls = [
            "https://raw.githubusercontent.com/geohacker/india/master/state/india_state.geojson",
            "https://raw.githubusercontent.com/Subhash9325/GeoJson-Data-of-Indian-States/master/Indian_States",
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
            with urllib.request.urlopen(req, timeout=12) as resp:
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
                            json.dump(data, f, ensure_ascii=False)
                        return data
                else:
                    if raw.get("features"):
                        with open(local_path, "w", encoding="utf-8") as f:
                            json.dump(raw, f, ensure_ascii=False)
                        return raw
        except Exception:
            continue
    return None


def _polygon_centroid(pts):
    if not pts:
        return (0, 0)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _query_asks_only_subset(raw_query):
    q = (raw_query or "").lower()
    return any(w in q for w in ("ફક્ત", "માત્ર", "fakt", "matra", "only", "જિલ્લાનો", "જિલ્લાઓનો", "રાજ્યોનો"))


def build_interactive_local_html(place_label_gu, live_geo):
    if not HAS_FOLIUM or not live_geo or not live_geo.get("main_polys"):
        return None
    all_pts = [pt for ring in live_geo["main_polys"] for pt in ring]
    if not all_pts:
        return None
    min_lon, max_lon = min(p[0] for p in all_pts), max(p[0] for p in all_pts)
    min_lat, max_lat = min(p[1] for p in all_pts), max(p[1] for p in all_pts)
    c_lon = (min_lon + max_lon) / 2
    c_lat = (min_lat + max_lat) / 2

    m = folium.Map(location=[c_lat, c_lon], zoom_start=12, tiles="OpenStreetMap")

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
                tooltip=f"તાલુકો: {t['name']}"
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
            tooltip=f"{place_label_gu} (સરહદ)"
        ).add_to(m)

    for v in live_geo.get("villages", []):
        is_town = v.get("type") in ("city", "town")
        folium.CircleMarker(
            location=[v["lat"], v["lon"]],
            radius=8 if is_town else 5.5,
            color="#DC2626" if is_town else "#0F766E",
            fill=True,
            fill_color="#DC2626" if is_town else "#14B8A6",
            fill_opacity=0.92,
            tooltip=f"{'મુખ્ય સ્થળ' if is_town else 'ગામ/સ્થળ'}: {v['name']}"
        ).add_to(m)

    m.fit_bounds([[min_lat, min_lon], [max_lat, max_lon]])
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
    fp_village = font_manager.FontProperties(fname=font_path, size=7.8, weight="bold") if font_path else None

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
        spec["title"] = f"{local_target['label_gu']} નો નકશો (સરહદ, સિમ્બોલ અને ગામો સહિત)"

    bg_ax.text(50, 94.8, spec.get("header_top", "સામાજિક વિજ્ઞાન - નકશા પૂર્તિ"), ha="center", va="center", color="#1E293B", fontproperties=fp_title)
    bg_ax.text(50, 91.2, spec.get("title", "ભૌગોલિક / રાજકીય નકશો"), ha="center", va="center", color="#B91C1C", fontproperties=fp_sub)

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
        lt = local_target or {"kind": "district", "canonical": "mahesana", "label_gu": "મહેસાણા જિલ્લો", "en_1": "Mahesana", "en_2": "Mehsana"}
        live_geo = fetch_any_local_geodata(lt["kind"], lt["canonical"], lt["en_1"], lt["en_2"])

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
                        cx_t, cy_t, f"તા. {t['name']}", ha="center", va="center",
                        color="#1E1B4B", fontproperties=fp_small,
                        bbox=dict(boxstyle="round,pad=0.20", facecolor="#FFFFFF", edgecolor="#6366F1", linewidth=1.0, alpha=0.92),
                        zorder=6
                    )

            for poly in live_geo["main_polys"]:
                map_ax.add_patch(patches.Polygon(
                    poly, closed=True,
                    facecolor=("none" if sub_polys else "#FEF9C3"),
                    edgecolor="#B91C1C", linewidth=2.8, alpha=1.0, joinstyle="round", zorder=4
                ))
                for px, py in poly:
                    all_x.append(px)
                    all_y.append(py)

            v_lons = [v["lon"] for v in villages if v["type"] not in ("city", "town")]
            v_lats = [v["lat"] for v in villages if v["type"] not in ("city", "town")]
            if v_lons:
                map_ax.scatter(v_lons, v_lats, s=42, marker="o", color="#0F766E", edgecolors="#FFFFFF", linewidths=0.9, alpha=0.96, zorder=5)

            for tw in [v for v in villages if v["type"] in ("city", "town")]:
                map_ax.plot(tw["lon"], tw["lat"], marker="^", markersize=13, color="#DC2626", markeredgecolor="#FFFFFF", markeredgewidth=1.2, zorder=7)
                map_ax.text(
                    tw["lon"], tw["lat"] + 0.004, f"▲ {tw['name']}",
                    ha="center", va="bottom", color="#991B1B", fontproperties=fp_small,
                    bbox=dict(boxstyle="round,pad=0.16", facecolor="#FEF2F2", edgecolor="#DC2626", linewidth=0.9),
                    zorder=8
                )

            if all_x and all_y:
                min_lon, max_lon = min(all_x), max(all_x)
                min_lat, max_lat = min(all_y), max(all_y)
                for v in villages:
                    if v["type"] in ("city", "town"):
                        continue
                    map_ax.text(
                        v["lon"], v["lat"] - 0.0022, f"● {v['name'][:20]}",
                        ha="center", va="top", color="#0F172A", fontproperties=fp_village,
                        bbox=dict(boxstyle="round,pad=0.12", facecolor="#FFFFFF", edgecolor="#CBD5E1", linewidth=0.6, alpha=0.92),
                        zorder=6
                    )

                dx = max((max_lon - min_lon) * 0.16, 0.015)
                dy = max((max_lat - min_lat) * 0.16, 0.015)
                map_ax.set_xlim(min_lon - dx, max_lon + dx)
                map_ax.set_ylim(min_lat - dy, max_lat + dy)
                map_ax.set_aspect("equal", adjustable="datalim")

            leg_list = [{"color": "#B91C1C", "label": f"{lt['label_gu']} સરહદ"}]
            if sub_polys:
                leg_list.append({"color": "#FEF08A", "label": f"તાલુકા સરહદ ({len(sub_polys)} તાલુકા)"})
            leg_list.append({"color": "#DC2626", "label": "▲ મુખ્ય કેન્દ્ર / મથક"})
            leg_list.append({"color": "#0F766E", "label": f"● ગામ / સ્થળ ({len(v_lons)})"})
            spec["legend"] = leg_list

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
                    lbl = matched_hl.get("label") if matched_hl else "ભારત"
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
                        map_ax.text(cx, cy - 0.9, f"▲ {matched_hl.get('label')[:16]}", ha="center", va="center", color="#991B1B", fontproperties=fp_lbl)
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
                    map_ax.text(min(all_x) + 3.5, min(all_y) + 6.0, "અરબ સાગર", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)
                    map_ax.text(max(all_x) - 8.5, min(all_y) + 6.0, "બંગાળની ખાડી", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)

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
                        map_ax.text(cx, cy - 0.18, f"▲ {matched_hl.get('label')[:16]}", ha="center", va="center", color="#991B1B", fontproperties=fp_small)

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
                    map_ax.text(69.5, 22.65, "કચ્છનો અખાત", ha="center", va="center", color="#0369A1", fontproperties=fp_small)
                    map_ax.text(72.35, 21.45, "ખંભાતનો અખાત", ha="center", va="center", color="#0369A1", fontproperties=fp_small)
                    map_ax.text(70.2, 20.45, "અરબ સાગર", ha="center", va="center", color="#0369A1", fontproperties=fp_lbl)

    map_ax.text(0.95, 0.94, "ઉત્તર", transform=map_ax.transAxes, ha="center", va="center", color="#0F172A", fontproperties=fp_lbl)
    map_ax.annotate("", xy=(0.95, 0.91), xytext=(0.95, 0.80), xycoords="axes fraction", textcoords="axes fraction", arrowprops=dict(arrowstyle="->", lw=2.2, color="#0F172A"))

    bg_ax.add_patch(patches.FancyBboxPatch((77.2, 5.5), 20.0, 82.0, boxstyle="round,pad=0.35", facecolor="#FFFFFF", edgecolor="#94A3B8", linewidth=1.3))
    bg_ax.text(87.2, 84.8, "📌 સંજ્ઞા સૂચિ", ha="center", va="center", color="#3730A3", fontproperties=fp_sub)
    bg_ax.plot([78.8, 95.6], [82.4, 82.4], color="#CBD5E1", linewidth=1)

    default_legends = {
        "gujarat": [{"color": "#DCE775", "label": "કચ્છ પ્રદેશ"}, {"color": "#F8BBD0", "label": "ઉત્તર ગુજરાત"}, {"color": "#FFCC80", "label": "મધ્ય ગુજરાત"}, {"color": "#CE93D8", "label": "સૌરાષ્ટ્ર"}, {"color": "#80DEEA", "label": "દક્ષિણ ગુજરાત"}],
        "india": [{"color": "#F8BBD0", "label": "ઉત્તર ભારત"}, {"color": "#FFCC80", "label": "મધ્ય ભારત"}, {"color": "#DCE775", "label": "પશ્ચિમ ભારત"}, {"color": "#80DEEA", "label": "પૂર્વ ભારત"}, {"color": "#CE93D8", "label": "દક્ષિણ ભારત"}],
        "world": [{"color": "#EF4444", "label": "ભારત દેશ"}, {"color": "#FDE68A", "label": "વિશ્વના દેશો"}],
        "local": [{"color": "#B91C1C", "label": "મુખ્ય સરહદ"}, {"color": "#0F766E", "label": "ગામ / સ્થળ"}],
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
    q = (query_text or "").translate(str.maketrans("૦૧૨૩૪૫૬૭૮૯", "0123456789")).lower()
    if "ત્રિકોણ" in q or "triangle" in q or "trikon" in q:
        return '<svg width="100%" viewBox="0 0 520 290" xmlns="http://www.w3.org/2000/svg" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 ત્રિકોણની આકૃતિ અને તેના અંગો</text><polygon points="260,60 130,235 390,235" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="48" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ A</text><text x="105" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ B</text><text x="415" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ C</text><text x="260" y="258" text-anchor="middle" font-size="13" font-weight="bold" fill="#0F172A">પાયો BC (૩ બાજુ, ૩ ખૂણા)</text></svg>'
    if "ચોરસ" in q or "લંબચોરસ" in q or "square" in q or "rectangle" in q or "choras" in q:
        is_rect = "લંબચોરસ" in q or "rectangle" in q
        w = 240 if is_rect else 160
        x0 = 260 - w // 2
        return f'<svg width="100%" viewBox="0 0 520 290" xmlns="http://www.w3.org/2000/svg" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 {"લંબચોરસ" if is_rect else "ચોરસ"} ની આકૃતિ</text><rect x="{x0}" y="68" width="{w}" height="155" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="255" text-anchor="middle" font-size="13" font-weight="bold" fill="#3730A3">દરેક ખૂણો ૯૦° (કાટખૂણો)</text></svg>'

    word_to_num = {"બે": 2, "2": 2, "ત્રણ": 3, "3": 3, "ચાર": 4, "4": 4, "પાંચ": 5, "5": 5, "છ": 6, "6": 6, "સાત": 7, "7": 7, "આઠ": 8, "8": 8}
    total_parts = 3
    for w, n in word_to_num.items():
        if re.search(rf"{w}\s*(?:ભાગ|સમાન ભાગ|ટુકડા|parts|bhag)", q):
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
        left_slices.append(f'<text x="{cx + (r * 0.58) * math.cos(mid_a):.1f}" y="{cy + (r * 0.58) * math.sin(mid_a):.1f}" text-anchor="middle" dominant-baseline="middle" font-size="14" font-weight="bold" fill="#0F172A">ભાગ {i+1}</text>')

    cx2, cy2, disp_den, disp_num = 430, 165, max(den, 1), min(num, max(den, 1))
    for i in range(disp_den):
        a1, a2 = -90 + (360.0 / disp_den) * i, -90 + (360.0 / disp_den) * (i + 1)
        x1, y1, x2, y2 = cx2 + r * math.cos(math.radians(a1)), cy2 + r * math.sin(math.radians(a1)), cx2 + r * math.cos(math.radians(a2)), cy2 + r * math.sin(math.radians(a2))
        fill_c, txt_c = ("#4338CA", "#FFFFFF") if i < disp_num else ("#F1F5F9", "#334155")
        right_slices.append(f'<path d="M {cx2},{cy2} L {x1:.1f},{y1:.1f} A {r},{r} 0 {1 if (a2-a1)>180 else 0},1 {x2:.1f},{y2:.1f} Z" fill="{fill_c}" stroke="#1E293B" stroke-width="2.2"/>' if disp_den > 1 else f'<circle cx="{cx2}" cy="{cy2}" r="{r}" fill="{fill_c}" stroke="#1E293B" stroke-width="2.2"/>')
        mid_a = math.radians((a1 + a2) / 2)
        right_slices.append(f'<text x="{cx2 + (r * 0.55) * math.cos(mid_a):.1f}" y="{cy2 + (r * 0.55) * math.sin(mid_a):.1f}" text-anchor="middle" dominant-baseline="middle" font-size="14" font-weight="bold" fill="{txt_c}">1/{disp_den}</text>')

    return f'<svg width="100%" viewBox="0 0 600 330" xmlns="http://www.w3.org/2000/svg" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="600" height="330" rx="12" fill="#FFFFFF"/><text x="300" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 ગણિત આકૃતિ: વર્તુળના {total_parts} ભાગ અને {num}/{den} અપૂર્ણાંક</text>{"".join(left_slices)}<text x="{cx}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#0F172A">૧. વર્તુળના {total_parts} સમાન ભાગ</text>{"".join(right_slices)}<text x="{cx2}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#4338CA">૨. રંગીન ભાગ = {num}/{den}</text></svg>'


def detect_default_map_spec(query_text):
    q = (query_text or "").lower()
    lt = _parse_local_target_from_query(query_text)
    if lt:
        return {
            "region": "local",
            "header_top": "સામાજિક વિજ્ઞાન - નકશા પૂર્તિ",
            "title": f"{lt['label_gu']} નો નકશો (સરહદ, સિમ્બોલ અને ગામો સહિત)",
        }

    if any(w in q for w in ("વિશ્વ", "world", "દુનિયા", "ખંડો", "મહાસાગર")):
        return {"region": "world", "header_top": "સામાજિક વિજ્ઞાન - વિશ્વ નકશા પૂર્તિ", "title": "વિશ્વનો ભૌગોલિક અને રાજકીય નકશો"}
    if any(w in q for w in ("ભારત", "india", "મગધ", "દિલ્હી", "મહારાષ્ટ્ર", "રાજસ્થાન", "પંજાબ", "બિહાર", "ગંગા", "હિમાલય")):
        show_riv = any(w in q for w in ("નદી", "nadi", "river", "ગંગા", "યમુના", "ગોદાવરી"))
        return {"region": "india", "header_top": "સામાજિક વિજ્ઞાન - ભારત નકશા પૂર્તિ", "title": "ભારતનો રાજકીય અને ભૌગોલિક નકશો", "show_rivers": show_riv}
    show_riv = any(w in q for w in ("નદી", "nadi", "river", "નર્મદા", "તાપી", "સાબરમતી"))
    return {"region": "gujarat", "header_top": "સામાજિક વિજ્ઞાન - નકશા પૂર્તિ", "title": "ગુજરાતનો રાજકીય નકશો", "show_rivers": show_riv}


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
    lt = _parse_local_target_from_query(raw_query)
    effective_map_query = bool(is_map_query or lt is not None)

    if map_img_bytes is None and ("```map_json" in content or effective_map_query):
        map_img_bytes, clean_text = extract_or_build_map_bytes(content, is_map_query=effective_map_query, raw_query=raw_query)
    else:
        clean_text = re.sub(r"```map_json[\s\S]*?```", "", clean_text)
        clean_text = re.sub(r"```(?!svg|xml|html)[a-zA-Z]*\n[\s\S]*?```", "", clean_text)

    final_img = map_img_bytes or (image_bytes if not effective_map_query else None)
    if final_img:
        cap = "🗺️ પાઠ્યપુસ્તક શૈલીનો ભૌગોલિક સરહદ, સિમ્બોલ અને ગામો સાથેનો નકશો" if map_img_bytes else "🎨 AI દ્વારા તૈયાર કરેલ ચિત્ર / આકૃતિ"
        st.image(final_img, caption=cap, use_container_width=True)
        _ = st.download_button(
            "⬇️ નકશો / ચિત્ર ડાઉનલોડ કરો (PNG)",
            data=final_img,
            file_name=f"palaj_{'map' if map_img_bytes else 'art'}_{msg_idx}.png",
            mime="image/png",
            key=f"dl_img_{msg_idx}"
        )

    if effective_map_query and HAS_FOLIUM and lt:
        live_geo = fetch_any_local_geodata(lt["kind"], lt["canonical"], lt["en_1"], lt["en_2"])
        html_map = build_interactive_local_html(lt["label_gu"], live_geo)
        if html_map:
            with st.expander(f"🌐 {lt['label_gu']} નો લાઈવ ઝૂમ નકશો (સરહદ, સિમ્બોલ અને ગામો જોવા ઝૂમ કરો)", expanded=True):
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