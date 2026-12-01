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
    txt = txt.replace("**", "").replace("###", "").replace("##", "").replace("* ", "• ")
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
        if is_user:
            pdf.set_text_color(185, 28, 28)
        else:
            pdf.set_text_color(30, 27, 75)
        header_lbl = "વિદ્યાર્થી / શિક્ષક પ્રશ્ન:" if is_user else "સ્માર્ટ AI શિક્ષક જવાબ:"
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

DISTRICT_EN_TO_GUJ = {
    "kachchh": ("કચ્છ", "kutch"), "kutch": ("કચ્છ", "kutch"),
    "banaskantha": ("બનાસકાંઠા", "north"), "banas kantha": ("બનાસકાંઠા", "north"),
    "patan": ("પાટણ", "north"),
    "mahesana": ("મહેસાણા", "north"), "mehsana": ("મહેસાણા", "north"),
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
PASTEL_PALETTE = ["#FDE68A", "#BAE6FD", "#FBCFE8", "#BBF7D0", "#DDD6FE", "#FED7AA", "#99F6E4", "#FECACA", "#E9D5FF", "#BFDBFE"]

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

@st.cache_data(show_spinner=False)
def fetch_osm_real_boundary(place_query):
    os.makedirs("geo_cache", exist_ok=True)
    safe_key = re.sub(r"[^a-zA-Z0-9_]", "_", place_query.lower())[:50]
    cache_file = f"geo_cache/osm_{safe_key}.json"
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    try:
        q_enc = urllib.parse.quote(place_query)
        url = f"[https://nominatim.openstreetmap.org/search?q=](https://nominatim.openstreetmap.org/search?q=){q_enc}&format=geojson&polygon_geojson=1&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "PalajSmartSchoolTeacherApp/2.8 (education)"})
        with urllib.request.urlopen(req, timeout=12) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("features"):
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(data, f)
                return data
    except Exception:
        pass
    return None

@st.cache_data(show_spinner=False)
def fetch_osm_point(place_query):
    os.makedirs("geo_cache", exist_ok=True)
    safe_key = re.sub(r"[^a-zA-Z0-9_]", "_", place_query.lower())[:50]
    cache_file = f"geo_cache/pt_{safe_key}.json"
    if os.path.exists(cache_file):
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    try:
        q_enc = urllib.parse.quote(place_query)
        url = f"[https://nominatim.openstreetmap.org/search?q=](https://nominatim.openstreetmap.org/search?q=){q_enc}&format=json&limit=1"
        req = urllib.request.Request(url, headers={"User-Agent": "PalajSmartSchoolTeacherApp/2.8 (education)"})
        with urllib.request.urlopen(req, timeout=8) as resp:
            arr = json.loads(resp.read().decode("utf-8"))
            if arr:
                pt = {"lon": float(arr[0]["lon"]), "lat": float(arr[0]["lat"])}
                with open(cache_file, "w", encoding="utf-8") as f:
                    json.dump(pt, f)
                return pt
    except Exception:
        pass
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
            with urllib.request.urlopen(req, timeout=20) as resp:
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
    return any(w in q for w in ("ફક્ત", "માત્ર", "fakt", "matra", "only", "જિલ્લાનો", "જિલ્લાઓનો", "રાજ્યોનો"))

def render_textbook_map_png(spec, raw_query=""):
    if not HAS_MPL:
        return None
    font_path = get_pdf_font()
    fp_title = font_manager.FontProperties(fname=font_path, size=14, weight="bold") if font_path else None
    fp_sub = font_manager.FontProperties(fname=font_path, size=10.5, weight="bold") if font_path else None
    fp_lbl = font_manager.FontProperties(fname=font_path, size=8.5, weight="bold") if font_path else None
    fp_leg = font_manager.FontProperties(fname=font_path, size=8.8) if font_path else None
    fp_small = font_manager.FontProperties(fname=font_path, size=7.8, weight="bold") if font_path else None

    fig = plt.figure(figsize=(13.0, 8.4), dpi=200)
    fig.patch.set_facecolor("#F5F5F4")

    bg_ax = fig.add_axes([0, 0, 1, 1])
    bg_ax.set_xlim(0, 100)
    bg_ax.set_ylim(0, 100)
    bg_ax.axis("off")
    bg_ax.add_patch(patches.FancyBboxPatch((1.5, 2), 97, 96, boxstyle="round,pad=0.4", facecolor="#FAF8F5", edgecolor="#78716C", linewidth=1.8))
    bg_ax.text(50, 94.8, spec.get("header_top", "સામાજિક વિજ્ઞાન - નકશા પૂર્તિ"), ha="center", va="center", color="#1E293B", fontproperties=fp_title)
    bg_ax.text(50, 91.2, spec.get("title", "ભૌગોલિક / રાજકીય નકશો"), ha="center", va="center", color="#B91C1C", fontproperties=fp_sub)

    map_ax = fig.add_axes([0.035, 0.055, 0.72, 0.82])
    map_ax.set_facecolor("#E0F2FE")
    for spine in map_ax.spines.values():
        spine.set_edgecolor("#475569")
        spine.set_linewidth(1.4)
    map_ax.set_xticks([])
    map_ax.set_yticks([])

    region = str(spec.get("region", "gujarat")).lower()
    highlights = spec.get("highlights", [])
    hl_map = {str(h.get("place", "")).strip(): h for h in highlights if h.get("place")}
    only_selected = bool(spec.get("only_selected", False)) or (_query_asks_only_subset(raw_query) and len(hl_map) >= 1)

    if region == "local":
        search_en = str(spec.get("osm_query_en") or "Mehsana, Gujarat, India").strip()
        osm_geo = fetch_osm_real_boundary(search_en)
        sub_places = spec.get("sub_places_en") or []
        all_x, all_y = [], []

        if osm_geo and osm_geo.get("features"):
            feat = osm_geo["features"][0]
            polys = _extract_polygons_from_geom(feat.get("geometry") or {})
            for poly in polys:
                map_ax.add_patch(patches.Polygon(poly, closed=True, facecolor="#FEF9C3", edgecolor="#B91C1C", linewidth=2.2, alpha=0.95, joinstyle="round"))
                for px, py in poly:
                    all_x.append(px)
                    all_y.append(py)

        for idx_s, sp in enumerate(sub_places[:10]):
            en_q = str(sp.get("en", "")).strip()
            guj_lbl = str(sp.get("guj", "")).strip()
            if not en_q or not guj_lbl:
                continue
            sub_geo = fetch_osm_real_boundary(en_q)
            sub_polys = _extract_polygons_from_geom((sub_geo["features"][0].get("geometry") or {})) if (sub_geo and sub_geo.get("features")) else []
            if sub_polys:
                fc = PASTEL_PALETTE[idx_s % len(PASTEL_PALETTE)]
                biggest = max(sub_polys, key=len)
                for spoly in sub_polys:
                    map_ax.add_patch(patches.Polygon(spoly, closed=True, facecolor=fc, edgecolor="#1E293B", linewidth=1.1, alpha=0.92, joinstyle="round"))
                    for px, py in spoly:
                        all_x.append(px)
                        all_y.append(py)
                cx, cy = _polygon_centroid(biggest)
                map_ax.text(cx, cy, guj_lbl, ha="center", va="center", color="#0F172A", fontproperties=fp_small)
            else:
                pt = fetch_osm_point(en_q)
                if pt:
                    map_ax.plot(pt["lon"], pt["lat"], marker="^", markersize=8.5, color="#DC2626", markeredgecolor="#FFFFFF", markeredgewidth=1.2, zorder=6)
                    map_ax.text(pt["lon"], pt["lat"] + 0.015, guj_lbl, ha="center", va="bottom", color="#0F172A", fontproperties=fp_small, bbox=dict(boxstyle="round,pad=0.15", facecolor="#FFFFFF", edgecolor="#94A3B8", alpha=0.9), zorder=7)
                    all_x.append(pt["lon"])
                    all_y.append(pt["lat"])

        if all_x and all_y:
            dx = max((max(all_x) - min(all_x)) * 0.14, 0.06)
            dy = max((max(all_y) - min(all_y)) * 0.14, 0.06)
            map_ax.set_xlim(min(all_x) - dx, max(all_x) + dx)
            map_ax.set_ylim(min(all_y) - dy, max(all_y) + dy)
            map_ax.set_aspect("equal", adjustable="datalim")
        else:
            region = "gujarat"

    if region == "world":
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
        "local": [{"color": "#FEF9C3", "label": "વિસ્તારની સરહદ"}, {"color": "#BAE6FD", "label": "તાલુકા / ગામો"}, {"color": "#DC2626", "label": "કિલ્લા / સ્થળો"}],
    }
    legend_items = spec.get("legend") or default_legends.get(region, default_legends["gujarat"])
    for idx_l, li in enumerate(legend_items[:9]):
        ly = 78.0 - idx_l * 7.8
        bg_ax.add_patch(patches.Rectangle((78.8, ly - 1.6), 3.4, 3.2, facecolor=li.get("color", "#FDE047"), edgecolor="#334155", linewidth=1))
        bg_ax.text(83.3, ly, str(li.get("label", ""))[:16], ha="left", va="center", color="#0F172A", fontproperties=fp_leg)

    buf = io.BytesIO()
    fig.savefig(buf, format="png", dpi=200)
    plt.close(fig)
    return buf.getvalue()

def build_math_fraction_svg(query_text):
    q = (query_text or "").translate(str.maketrans("૦૧૨૩૪૫૬૭૮૯", "0123456789")).lower()
    if "ત્રિકોણ" in q or "triangle" in q or "trikon" in q:
        return '<svg width="100%" viewBox="0 0 520 290" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 ત્રિકોણની આકૃતિ અને તેના અંગો</text><polygon points="260,60 130,235 390,235" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="48" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ A</text><text x="105" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ B</text><text x="415" y="258" text-anchor="middle" font-size="14" font-weight="bold" fill="#DC2626">શિરોબિંદુ C</text><text x="260" y="258" text-anchor="middle" font-size="13" font-weight="bold" fill="#0F172A">પાયો BC (૩ બાજુ, ૩ ખૂણા)</text></svg>'
    if "ચોરસ" in q or "લંબચોરસ" in q or "square" in q or "rectangle" in q or "choras" in q:
        is_rect = "લંબચોરસ" in q or "rectangle" in q
        w = 240 if is_rect else 160
        x0 = 260 - w // 2
        return f'<svg width="100%" viewBox="0 0 520 290" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="520" height="290" rx="12" fill="#FFFFFF"/><text x="260" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 {"લંબચોરસ" if is_rect else "ચોરસ"} ની આકૃતિ</text><rect x="{x0}" y="68" width="{w}" height="155" fill="#EEF2FF" stroke="#4338CA" stroke-width="3"/><text x="260" y="255" text-anchor="middle" font-size="13" font-weight="bold" fill="#3730A3">દરેક ખૂણો ૯૦° (કાટખૂણો)</text></svg>'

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

    return f'<svg width="100%" viewBox="0 0 600 330" xmlns="[http://www.w3.org/2000/svg](http://www.w3.org/2000/svg)" style="max-width:100%; height:auto; display:block; margin:auto;"><rect width="600" height="330" rx="12" fill="#FFFFFF"/><text x="300" y="28" text-anchor="middle" font-size="17" font-weight="bold" fill="#3730A3">📐 ગણિત આકૃતિ: વર્તુળના {total_parts} ભાગ અને {num}/{den} અપૂર્ણાંક</text>{"".join(left_slices)}<text x="{cx}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#0F172A">૧. વર્તુળના {total_parts} સમાન ભાગ</text>{"".join(right_slices)}<text x="{cx2}" y="295" text-anchor="middle" font-size="14" font-weight="bold" fill="#4338CA">૨. રંગીન ભાગ = {num}/{den}</text></svg>'

def detect_default_map_spec(query_text):
    q = (query_text or "").lower()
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
    if map_img_bytes is None and ("```map_json" in content or is_map_query):
        map_img_bytes, clean_text = extract_or_build_map_bytes(content, is_map_query=is_map_query, raw_query=raw_query)
    else:
        clean_text = re.sub(r"```map_json[\s\S]*?```", "", clean_text)
        clean_text = re.sub(r"```(?!svg|xml|html)[a-zA-Z]*\n[\s\S]*?```", "", clean_text)

    final_img = map_img_bytes or (image_bytes if not is_map_query else None)
    if final_img:
        cap = "🗺️ પાઠ્યપુસ્તક શૈલીનો અસલી ભૌગોલિક સરહદો સાથેનો નકશો" if map_img_bytes else "🎨 AI દ્વારા તૈયાર કરેલ ચિત્ર / આકૃતિ"
        st.image(final_img, caption=cap, use_container_width=True)
        _ = st.download_button(
            "⬇️ નકશો / ચિત્ર ડાઉનલોડ કરો (PNG)",
            data=final_img,
            file_name=f"palaj_{'map' if map_img_bytes else 'art'}_{msg_idx}.png",
            mime="image/png",
            key=f"dl_img_{msg_idx}"
        )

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