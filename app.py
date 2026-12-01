import streamlit as st
import json, os, io, re
from PIL import Image


from map_and_pdf import (
    build_pdf_bytes,
    build_math_fraction_svg,
    extract_or_build_map_bytes,
    render_message_with_visuals,
)


try:
    from google import genai
    from google.genai import types
    HAS_GENAI = True
except ImportError:
    HAS_GENAI = False


st.set_page_config(
    page_title="Standard 3 to 8 Smart AI Palaj Teacher",
    page_icon="📚",
    layout="wide",
    initial_sidebar_state="collapsed"
)


if os.path.exists("style.css"):
    with open("style.css", "r", encoding="utf-8") as f:
        st.markdown(f"<style>{f.read()}</style>", unsafe_allow_html=True)


# ===================== Chainlit-style UI Theme (v3 - mobile optimized) =====================
CHAINLIT_LIGHT_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700;800&display=swap');

html, body, [class*="css"], .stApp {
    font-family: 'Inter', 'Noto Sans Gujarati', sans-serif !important;
}

/* Centered chat column like Chainlit */
.block-container {
    max-width: 820px !important;
    margin: 0 auto !important;
    padding-top: 1rem !important;
    padding-bottom: 11rem !important;
}
.stApp { background: linear-gradient(180deg, #F8FAFC 0%, #EEF2FF 100%) !important; }

/* Gradient header */
.slim-header {
    font-weight: 800 !important;
    font-size: 1.25rem !important;
    text-align: center !important;
    padding: 10px 0 6px 0 !important;
    background: linear-gradient(90deg, #7C3AED, #0EA5E9);
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    background-clip: text !important;
    letter-spacing: 0.01em;
}

/* Message bubbles */
[data-testid="stChatMessage"] {
    background: #FFFFFF !important;
    border: 1px solid #E2E8F0 !important;
    border-radius: 18px !important;
    padding: 14px 18px !important;
    margin-bottom: 16px !important;
    box-shadow: 0 2px 8px rgba(15, 23, 42, 0.07) !important;
    max-width: 820px !important;
    margin-left: auto !important;
    margin-right: auto !important;
    animation: palajFadeIn 0.25s ease;
}
@keyframes palajFadeIn {
    from { opacity: 0; transform: translateY(6px); }
    to   { opacity: 1; transform: translateY(0); }
}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li {
    line-height: 1.7 !important;
    color: #0F172A !important;
}
[data-testid="chatAvatarIcon-user"] { background: linear-gradient(135deg,#7C3AED,#A78BFA) !important; border-radius: 50% !important; }
[data-testid="chatAvatarIcon-assistant"] { background: linear-gradient(135deg,#0EA5E9,#38BDF8) !important; border-radius: 50% !important; }

/* ============ INPUT BAR: full-width, centered, attractive ============ */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
    background: #FFFFFF !important;
    border: 1.5px solid #DDD6FE !important;
    border-radius: 22px !important;
    box-shadow: 0 6px 24px rgba(124, 58, 237, 0.13), 0 1px 4px rgba(15,23,42,0.06) !important;
    padding: 12px 16px !important;
    max-width: 820px !important;
    width: 100% !important;
    margin-left: auto !important;
    margin-right: auto !important;
    transition: box-shadow 0.2s ease, border-color 0.2s ease;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor):focus-within {
    border-color: #7C3AED !important;
    box-shadow: 0 0 0 4px rgba(124, 58, 237, 0.14), 0 6px 24px rgba(124, 58, 237, 0.15) !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea {
    color: #0F172A !important;
    caret-color: #7C3AED !important;
    font-size: 1.02rem !important;
    font-weight: 500 !important;
    background: transparent !important;
    line-height: 1.5 !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea::placeholder {
    color: #94A3B8 !important;
    font-weight: 600;
    letter-spacing: 0.03em;
}

/* Circular beautiful icon buttons inside input bar */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button {
    width: 44px !important;
    height: 44px !important;
    min-height: 44px !important;
    border-radius: 50% !important;
    font-size: 1.15rem !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 !important;
    border: 1.5px solid #E9E5F8 !important;
    background: #F7F5FE !important;
    color: #6D28D9 !important;
    box-shadow: 0 2px 6px rgba(124, 58, 237, 0.10) !important;
    transition: transform 0.15s ease, background 0.15s ease !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button:hover {
    background: #EDE9FE !important;
    transform: scale(1.08) !important;
}
/* Send button: solid violet circle */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button[kind="primary"],
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) button[kind="primary"] {
    background: linear-gradient(135deg, #7C3AED, #6D28D9) !important;
    color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 4px 14px rgba(124, 58, 237, 0.4) !important;
    font-size: 1.25rem !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) button[kind="primary"]:hover {
    background: linear-gradient(135deg, #6D28D9, #5B21B6) !important;
    transform: scale(1.08) !important;
}

/* Other buttons */
.stButton > button, .stDownloadButton > button {
    border-radius: 12px !important;
    border: 1px solid #DDD6FE !important;
    color: #6D28D9 !important;
    background: #F5F3FF !important;
    font-weight: 600 !important;
}
.stButton > button:hover, .stDownloadButton > button:hover {
    background: #EDE9FE !important;
    border-color: #A78BFA !important;
}

/* Popover */
[data-testid="stPopover"] button {
    border-radius: 50% !important;
    width: 44px !important;
    height: 44px !important;
    background: #F7F5FE !important;
    border: 1.5px solid #E9E5F8 !important;
    font-size: 1.1rem !important;
}
[data-testid="stPopoverBody"] {
    border-radius: 14px !important;
    border: 1px solid #E2E8F0 !important;
    box-shadow: 0 8px 30px rgba(15,23,42,0.12) !important;
}

/* Sidebar */
[data-testid="stSidebar"] {
    background: #FFFFFF !important;
    border-right: 1px solid #E2E8F0 !important;
}
[data-testid="stSidebar"] .stButton > button {
    border-radius: 12px !important;
}

/* Expanders */
[data-testid="stExpander"] {
    border: 1px solid #E2E8F0 !important;
    border-radius: 14px !important;
    background: #FFFFFF !important;
}

/* Scrollbar */
::-webkit-scrollbar { width: 8px; }
::-webkit-scrollbar-thumb { background: #C4B5FD; border-radius: 8px; }
</style>
"""

# ===================== MOBILE OPTIMIZATION (max-width 640px) =====================
CHAINLIT_MOBILE_CSS = """
<style>
@media (max-width: 640px) {
    /* Full-width layout on phones */
    .block-container {
        max-width: 100% !important;
        padding: 0.6rem 0.7rem 9rem 0.7rem !important;
    }
    .stApp { background: #F8FAFC !important; }

    /* Header: smaller but bold */
    .slim-header {
        font-size: 1.02rem !important;
        padding: 6px 0 4px 0 !important;
    }

    /* Chat bubbles: compact, full width */
    [data-testid="stChatMessage"] {
        padding: 11px 13px !important;
        border-radius: 15px !important;
        margin-bottom: 11px !important;
        max-width: 100% !important;
    }
    [data-testid="stChatMessage"] p { font-size: 0.95rem !important; }

    /* Input bar: full width, comfortable thumb-reach padding */
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
        padding: 10px 10px !important;
        border-radius: 18px !important;
        max-width: 100% !important;
        margin-bottom: 4px !important;
    }
    /* 16px font => iOS Safari auto-zoom off while typing */
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea {
        font-size: 16px !important;
        min-height: 44px !important;
    }

    /* Bigger touch targets (thumb friendly) */
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button,
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stPopover"] button {
        width: 48px !important;
        height: 48px !important;
        min-height: 48px !important;
        font-size: 1.25rem !important;
    }

    /* Input row columns: give text more room */
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stHorizontalBlock"] {
        gap: 0.4rem !important;
    }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stHorizontalBlock"] > div[data-testid="stColumn"] {
        min-width: 48px !important;
    }

    /* Sidebar overlays full width nicely */
    [data-testid="stSidebar"] { width: 86vw !important; }

    /* Expander / images */
    [data-testid="stExpander"] { border-radius: 12px !important; }
    .stImage img, [data-testid="stImage"] img { border-radius: 12px !important; }

    /* MCQ radio options: bigger touch area */
    [data-testid="stRadio"] label {
        padding: 8px 6px !important;
        font-size: 0.98rem !important;
    }
}
/* Very small phones (<=380px) */
@media (max-width: 380px) {
    .slim-header { font-size: 0.92rem !important; }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button,
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stPopover"] button {
        width: 42px !important;
        height: 42px !important;
        font-size: 1.1rem !important;
    }
}
</style>
"""

CHAINLIT_DARK_CSS = """
<style>
/* ===== Chainlit-style DARK theme (fixed: typing text clearly visible) ===== */
.stApp { background: linear-gradient(180deg, #0B1120 0%, #101A33 100%) !important; }
.block-container {
    max-width: 820px !important;
    margin: 0 auto !important;
    padding-top: 1rem !important;
    padding-bottom: 11rem !important;
}
.slim-header {
    background: linear-gradient(90deg, #A78BFA, #38BDF8) !important;
    -webkit-background-clip: text !important;
    -webkit-text-fill-color: transparent !important;
    background-clip: text !important;
    text-align: center !important;
    font-weight: 800 !important;
}

[data-testid="stChatMessage"] {
    background: #131C31 !important;
    border: 1px solid #24304B !important;
    border-radius: 18px !important;
    padding: 14px 18px !important;
    margin-bottom: 16px !important;
    box-shadow: 0 2px 8px rgba(0, 0, 0, 0.45) !important;
    max-width: 820px !important;
    margin-left: auto !important;
    margin-right: auto !important;
}
[data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li, [data-testid="stChatMessage"] span {
    color: #F1F5F9 !important;
}
[data-testid="chatAvatarIcon-user"] { background: linear-gradient(135deg,#7C3AED,#A78BFA) !important; border-radius: 50% !important; }
[data-testid="chatAvatarIcon-assistant"] { background: linear-gradient(135deg,#0EA5E9,#38BDF8) !important; border-radius: 50% !important; }

/* Input bar: full width, centered */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
    background: #16203A !important;
    border: 1.5px solid #3B4A6B !important;
    border-radius: 22px !important;
    box-shadow: 0 6px 24px rgba(0, 0, 0, 0.55) !important;
    padding: 12px 16px !important;
    max-width: 820px !important;
    width: 100% !important;
    margin-left: auto !important;
    margin-right: auto !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor):focus-within {
    border-color: #8B5CF6 !important;
    box-shadow: 0 0 0 4px rgba(139, 92, 246, 0.22) !important;
}
/* FIX: typing text clearly visible in dark mode */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea,
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea * {
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    caret-color: #A78BFA !important;
    font-size: 1.02rem !important;
    font-weight: 500 !important;
    background: transparent !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea::placeholder {
    color: #8FA3C4 !important;
    -webkit-text-fill-color: #8FA3C4 !important;
    opacity: 1 !important;
}

/* Circular icon buttons */
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button {
    width: 44px !important;
    height: 44px !important;
    min-height: 44px !important;
    border-radius: 50% !important;
    font-size: 1.15rem !important;
    display: flex !important;
    align-items: center !important;
    justify-content: center !important;
    padding: 0 !important;
    background: #1E2A47 !important;
    border: 1.5px solid #33436B !important;
    color: #C7D2FE !important;
    transition: transform 0.15s ease, background 0.15s ease !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button:hover {
    background: #27345A !important;
    transform: scale(1.08) !important;
}
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button[kind="primary"],
div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) button[kind="primary"] {
    background: linear-gradient(135deg, #8B5CF6, #7C3AED) !important;
    color: #FFFFFF !important;
    -webkit-text-fill-color: #FFFFFF !important;
    border: none !important;
    box-shadow: 0 4px 14px rgba(139, 92, 246, 0.45) !important;
    font-size: 1.25rem !important;
}

.stButton > button, .stDownloadButton > button {
    border-radius: 12px !important;
    background: #1E2A47 !important;
    border: 1px solid #33436B !important;
    color: #E2E8F0 !important;
}
[data-testid="stPopover"] button {
    border-radius: 50% !important;
    width: 44px !important;
    height: 44px !important;
    background: #1E2A47 !important;
    border: 1.5px solid #33436B !important;
}
[data-testid="stPopoverBody"] {
    background: #16203A !important;
    border: 1px solid #3B4A6B !important;
    border-radius: 14px !important;
    color: #F1F5F9 !important;
}
[data-testid="stPopoverBody"] button {
    background: #27345A !important;
    color: #F8FAFC !important;
    border: 1px solid #3B4A6B !important;
}
[data-testid="stExpander"] { background: #131C31 !important; border: 1px solid #24304B !important; border-radius: 14px !important; }
::-webkit-scrollbar-thumb { background: #33436B; }

/* Mobile dark tweaks */
@media (max-width: 640px) {
    .block-container { max-width: 100% !important; padding: 0.6rem 0.7rem 9rem 0.7rem !important; }
    .slim-header { font-size: 1.02rem !important; }
    [data-testid="stChatMessage"] { padding: 11px 13px !important; border-radius: 15px !important; max-width: 100% !important; }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
        padding: 10px 10px !important; border-radius: 18px !important; max-width: 100% !important;
    }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea { font-size: 16px !important; min-height: 44px !important; }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) .stButton > button,
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stPopover"] button {
        width: 48px !important; height: 48px !important; font-size: 1.25rem !important;
    }
    [data-testid="stSidebar"] { width: 86vw !important; }
}
</style>
"""

# System-dark (OS dark mode) fix: typing text must stay visible
CHAINLIT_SYSTEM_DARK_FIX = """
<style>
@media (prefers-color-scheme: dark) {
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea,
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea * {
        color: #FFFFFF !important;
        -webkit-text-fill-color: #FFFFFF !important;
        caret-color: #A78BFA !important;
    }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea::placeholder {
        color: #8FA3C4 !important;
        -webkit-text-fill-color: #8FA3C4 !important;
        opacity: 1 !important;
    }
    div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
        background: #16203A !important;
        border-color: #3B4A6B !important;
    }
    [data-testid="stChatMessage"] { background: #131C31 !important; border-color: #24304B !important; }
    [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li, [data-testid="stChatMessage"] span { color: #F1F5F9 !important; }
    .slim-header {
        background: linear-gradient(90deg, #A78BFA, #38BDF8) !important;
        -webkit-background-clip: text !important;
        -webkit-text-fill-color: transparent !important;
        background-clip: text !important;
    }
}
</style>
"""

st.markdown(CHAINLIT_LIGHT_CSS, unsafe_allow_html=True)
st.markdown(CHAINLIT_MOBILE_CSS, unsafe_allow_html=True)
# ===================== End Chainlit-style Theme =====================


ACTIVE_MODELS = ["gemini-2.5-flash", "gemini-2.5-flash-lite", "gemini-3-flash-preview"]
DEFAULT_IMAGE_MODELS = ["gemini-2.5-flash-image", "gemini-2.0-flash-exp-image-generation"]


@st.cache_resource
def get_cached_client(api_key):
    return genai.Client(api_key=api_key)


@st.cache_data(ttl=3600, show_spinner=False)
def get_available_models_cached(api_key, preferred_model):
    candidates = list(dict.fromkeys([preferred_model] + ACTIVE_MODELS))
    try:
        client = get_cached_client(api_key)
        for m in client.models.list():
            name = (getattr(m, "name", "") or "").replace("models/", "")
            if "gemini" in name.lower() and "flash" in name.lower() and not any(x in name.lower() for x in ("embedding", "imagen", "veo", "aqa", "tts", "audio", "robotics", "image")):
                if name not in candidates:
                    candidates.append(name)
    except Exception:
        pass
    return candidates[:5]


@st.cache_data(ttl=3600, show_spinner=False)
def get_available_image_models_cached(api_key):
    img_candidates = list(DEFAULT_IMAGE_MODELS)
    try:
        client = get_cached_client(api_key)
        for m in client.models.list():
            name = (getattr(m, "name", "") or "").replace("models/", "")
            if "image" in name.lower() and "imagen" not in name.lower() and name not in img_candidates:
                img_candidates.insert(0, name)
    except Exception:
        pass
    return img_candidates[:2]


def parse_mcq(text):
    questions = []
    for part in re.split(r'\n?પ્રશ્ન\s*\d+\s*[:.]', text)[1:]:
        lines = [l.strip() for l in part.strip().splitlines() if l.strip()]
        if not lines:
            continue
        q_text, options, answer, explanation = lines[0], {}, None, ""
        for l in lines[1:]:
            if m := re.match(r'([ABCD])[\).]\s*(.*)', l):
                options[m.group(1)] = m.group(2)
            elif re.search(r'સાચો જવાબ|જવાબ|Answer', l) and (ma := re.search(r'([ABCD])', l)):
                answer = ma.group(1)
            elif re.search(r'સમજૂતી|Explanation', l):
                explanation = re.sub(r'^(સમજૂતી|Explanation)[:.]?\s*', '', l)
        if q_text and options and answer:
            questions.append({"question": q_text, "options": options, "answer": answer, "explanation": explanation})
    return questions


def format_friendly_error(err_str):
    e = str(err_str)
    if "429" in e or "RESOURCE_EXHAUSTED" in e:
        return "API Key નો ફ્રી ક્વોટા પૂરો થઈ ગયો છે. થોડીવાર પછી પ્રયાસ કરો અથવા નવી Key ઉમેરો."
    if "400" in e and ("API_KEY_INVALID" in e or "API key not valid" in e):
        return "તમારી GEMINI_API_KEY ખોટી છે. Secrets માં તપાસો."
    return f"કનેક્શન સમસ્યા: {e[:150]}"


def transcribe_gujarati(audio_file, api_keys, preferred_model="gemini-2.5-flash"):
    if not HAS_GENAI or not api_keys or not audio_file:
        return "", "API Key અથવા ઓડિયો ઉપલબ્ધ નથી."
    audio_bytes = audio_file.getvalue()
    if len(audio_bytes) < 100:
        return "", "ઓડિયો રેકોર્ડ થયો નથી."
    detected_mime = getattr(audio_file, "type", None) or "audio/wav"
    prompt = "Transcribe ONLY the exact spoken words in Gujarati script (ગુજરાતી લિપિ). No extra text."
    last_err = ""
    for key in api_keys:
        client = get_cached_client(key)
        for mod in get_available_models_cached(key, preferred_model):
            try:
                resp = client.models.generate_content(model=mod, contents=[types.Part.from_bytes(data=audio_bytes, mime_type=detected_mime), prompt])
                if resp and resp.text and resp.text.strip():
                    return resp.text.strip(), ""
            except Exception as e:
                last_err = str(e)
    return "", format_friendly_error(last_err)


def generate_clean_drawing(query_text, api_keys):
    if HAS_GENAI and api_keys:
        for key in api_keys:
            client = get_cached_client(key)
            for nb_model in get_available_image_models_cached(key):
                try:
                    res = client.models.generate_content(
                        model=nb_model,
                        contents=[f"Colorful, child-friendly Indian school textbook illustration of {query_text}, pure white background, clean outlines"],
                        config=types.GenerateContentConfig(response_modalities=["IMAGE"])
                    )
                    for cand in getattr(res, "candidates", []) or []:
                        for part in getattr(cand.content, "parts", []) or []:
                            if getattr(part, "inline_data", None) and getattr(part.inline_data, "data", None):
                                return part.inline_data.data
                except Exception:
                    pass
    return None


@st.cache_data
def load_syllabus():
    if os.path.exists("diksha_syllabus.json"):
        with open("diksha_syllabus.json", "r", encoding="utf-8") as f:
            return json.load(f)
    return {}


_GUJ_DIGIT_MAP = str.maketrans("૦૧૨૩૪૫૬૭૮૯", "0123456789")
_SUBJECT_LABELS = {"gujarati": "ગુજરાતી", "sanskrit": "સંસ્કૃત", "math": "ગણિત", "science": "વિજ્ઞાન", "social_science": "સામાજિક વિજ્ઞાન", "environment": "પર્યાવરણ", "english": "અંગ્રેજી", "hindi": "હિન્દી"}
_EXPLICIT_SUBJECTS = {
    "social_science": ["સામાજિક વિજ્ઞાન", "સામાજિક", "social", "ઇતિહાસ", "ભૂગોળ", "નકશો", "નક્શો", "નકશા", "નકશાપૂર્તિ", "naksho", "naksha", "જિલ્લા", "તાલુકા", "ગુજરાત", "મગધ", "કિલ્લો", "કિલ્લા", "પ્રદેશ", "ઉદ્યોગ", "ખેત ઉત્પાદન", "પાક"],
    "math": ["ગણિત", "math", "ભૂમિતિ", "અપૂર્ણાંક", "વર્તુળ", "ત્રિકોણ", "ચોરસ"],
    "science": ["વિજ્ઞાન", "science", "પ્રકાશસંશ્લેષણ", "કોષ", "વિદ્યુત", "ચુંબક"],
    "environment": ["પર્યાવરણ", "આસપાસ", "evs"],
    "gujarati": ["ગુજરાતી", "gujarati", "કલશોર", "કેકારવ", "કુહૂ", "પલાશ"],
    "sanskrit": ["સંસ્કૃત", "sanskrit"],
    "english": ["અંગ્રેજી", "english"],
    "hindi": ["હિન્દી", "hindi"],
}


def wants_map(text):
    t = (text or "").lower()
    return any(kw in t for kw in ("નકશો", "નક્શો", "નકશા", "નક્શા", "નકશાપૂર્તિ", "naksho", "naksha", "map", "સંજ્ઞા વડે", "નકશામાં દર્શાવો", "કિલ્લા", "મગધ", "પ્રદેશો", "રાજકીય", "ભૌગોલિક", "ગામનો", "gamno", "gamda", "ખેત ઉત્પાદન", "ઉદ્યોગો", "નદીઓ", "મતદાર", "વસ્તી ગણતરી", "blo"))


def wants_math_geometry_visual(text):
    t = (text or "").lower()
    return any(k in t for k in ("વર્તુળ", "circle", "અપૂર્ણાંક", "ત્રિકોણ", "triangle", "ચોરસ", "લંબચોરસ", "square", "rectangle")) and any(w in t for w in ("ભાગ", "આકૃતિ", "દોરો", "બતાવો", "દર્શાવો", "1/", "2/", "3/", "ચિત્ર", "chitra", "chira", "akruti"))


def wants_any_drawing_or_diagram(text):
    t = (text or "").lower()
    return any(kw in t for kw in ("આકૃતિ", "akruti", "aakruti", "નામનિર્દેશ", "ચિત્ર", "chitra", "chira", "chitran", "દોરો", "દોરી", "doro", "dori", "બનાવો", "banavo", "banavi", "diagram", "draw", "drawing", "sketch", "image", "picture", "photo", "painting", "બાળક", "balak", "ગાય", "gay", "cow", "ફૂલ", "ful", "પ્રાણી", "પક્ષી", "કોષ", "પ્રકાશસંશ્લેષણ", "સફરજન", "કેળું", "દ્રાક્ષ"))


def needs_textbook_vision(text):
    t = (text or "").lower()
    return any(k in t for k in ("પાઠ", "પ્રકરણ", "સ્વાધ્યાય", "સારાંશ", "કવિતા", "વાર્તા", "પુસ્તક", "chapter", "lesson", "exercise", "mcq"))


def extract_grade(text):
    t = (text or "").translate(_GUJ_DIGIT_MAP).lower()
    for p in [r"ધોરણ\s*[-:.]?\s*([3-8])", r"ધો\.?\s*[-:.]?\s*([3-8])", r"std\.?\s*[-:.]?\s*([3-8])", r"grade\s*[-:.]?\s*([3-8])"]:
        if m := re.search(p, t):
            return int(m.group(1))
    return None


def extract_subject(text):
    t = (text or "").lower()
    for code, keywords in _EXPLICIT_SUBJECTS.items():
        if any(kw.lower() in t for kw in keywords):
            return code
    return None


def resolve_grade_subject_and_pdfs(current_query, syllabus):
    grade, subject = extract_grade(current_query), extract_subject(current_query)
    if not grade or not subject:
        return grade, subject, []
    matched = []
    for _label, info in ((syllabus.get(f"ધોરણ {grade}") or {}).get("subjects", {})).items():
        if info.get("code") == subject:
            for p in info.get("local_pdfs") or []:
                path = p.replace("\\", "/")
                if os.path.exists(path) and path not in matched:
                    matched.append(path)
            break
    return grade, subject, matched[:1]


@st.cache_data(show_spinner=False)
def render_pdf_pages_as_jpeg_bytes(abspath, mtime, page_indices):
    images = []
    try:
        import fitz
        with fitz.open(abspath) as doc:
            for idx in page_indices:
                if 0 <= idx < len(doc):
                    images.append(doc[idx].get_pixmap(dpi=100, alpha=False).tobytes("jpeg", jpg_quality=70))
    except Exception:
        pass
    return images


def build_vision_pdf_parts(pdf_path):
    try:
        abspath = os.path.abspath(pdf_path)
        mtime = os.path.getmtime(abspath)
        import fitz
        with fitz.open(abspath) as doc:
            total = len(doc)
        return [types.Part.from_bytes(data=b, mime_type="image/jpeg") for b in render_pdf_pages_as_jpeg_bytes(abspath, mtime, tuple(range(min(6, total))))]
    except Exception:
        return []


syllabus_data = load_syllabus()


defaults = {
    "messages": [], "chat_sessions": [], "active_session_idx": None,
    "mcq_questions": None, "mcq_user_answers": {}, "mcq_checked": False,
    "draft_text": "", "mic_open": False, "audio_counter": 0, "input_version": 0,
    "active_tool": None,
    "uploader_ver": 0,
    "ui_theme": "system", # 'system' or 'dark'
}
for k, v in defaults.items():
    if k not in st.session_state:
        st.session_state[k] = v


def sync_current_session():
    if not st.session_state.messages:
        return
    first_q = next((m["content"].strip() for m in st.session_state.messages if m["role"] == "user" and m["content"].strip()), "નવી ચર્ચા")
    title = (first_q[:38] + "...") if len(first_q) > 38 else first_q
    idx = st.session_state.active_session_idx
    if idx is not None and 0 <= idx < len(st.session_state.chat_sessions):
        st.session_state.chat_sessions[idx] = {"title": title, "messages": list(st.session_state.messages)}
    else:
        st.session_state.chat_sessions.insert(0, {"title": title, "messages": list(st.session_state.messages)})
        st.session_state.active_session_idx = 0


# Apply Theme Class Marker & Dynamic Theme CSS
if st.session_state.ui_theme == "dark":
    st.markdown("""
    <style>
        html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"], .main {
            background-color: #0B1120 !important;
            color: #F1F5F9 !important;
        }
        [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
            background-color: #111827 !important;
            color: #F1F5F9 !important;
            border-right: 1px solid #1E293B !important;
        }
        [data-testid="stSidebar"] * {
            color: #E2E8F0 !important;
        }
        [data-testid="stSidebar"] button {
            background-color: #1E293B !important;
            border: 1px solid #334155 !important;
        }
        [data-testid="stChatMessage"] {
            background-color: #131C31 !important;
            border: 1px solid #1E293B !important;
            border-radius: 14px !important;
            padding: 10px 14px !important;
            color: #F8FAFC !important;
        }
        [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li, [data-testid="stChatMessage"] span, [data-testid="stChatMessage"] h1, [data-testid="stChatMessage"] h2, [data-testid="stChatMessage"] h3 {
            color: #F1F5F9 !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
            background: #1E293B !important;
            border: 1.5px solid #334155 !important;
            box-shadow: 0 4px 20px rgba(0, 0, 0, 0.5) !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea {
            color: #F8FAFC !important;
            caret-color: #818CF8 !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea::placeholder {
            color: #94A3B8 !important;
        }
        div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) [data-testid="stPopover"] button {
            background: #334155 !important;
            color: #F8FAFC !important;
        }
        div[data-testid="stPopoverBody"] {
            background: #1E293B !important;
            border: 1px solid #475569 !important;
            color: #F8FAFC !important;
        }
        div[data-testid="stPopoverBody"] button {
            background: #334155 !important;
            color: #F8FAFC !important;
            border: 1px solid #475569 !important;
        }
    </style>
    """, unsafe_allow_html=True)
    st.markdown(CHAINLIT_DARK_CSS, unsafe_allow_html=True)
else:
    # System Theme: Automatically adapts to Device/OS Dark or Light Mode!
    st.markdown("""
    <style>
        @media (prefers-color-scheme: dark) {
            html, body, [data-testid="stAppViewContainer"], [data-testid="stApp"], .main {
                background-color: #0B1120 !important;
                color: #F1F5F9 !important;
            }
            [data-testid="stSidebar"], [data-testid="stSidebar"] > div:first-child {
                background-color: #111827 !important;
                color: #F1F5F9 !important;
            }
            [data-testid="stSidebar"] * {
                color: #E2E8F0 !important;
            }
            [data-testid="stSidebar"] button {
                background-color: #1E293B !important;
                border: 1px solid #334155 !important;
            }
            [data-testid="stChatMessage"] {
                background-color: #131C31 !important;
                border: 1px solid #1E293B !important;
                border-radius: 14px !important;
                padding: 10px 14px !important;
            }
            [data-testid="stChatMessage"] p, [data-testid="stChatMessage"] li, [data-testid="stChatMessage"] span {
                color: #F1F5F9 !important;
            }
            div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) {
                background: #1E293B !important;
                border: 1.5px solid #334155 !important;
            }
            div[data-testid="stVerticalBlock"]:has(> div.element-container #palaj-input-anchor) textarea {
                color: #F8FAFC !important;
            }
            div[data-testid="stPopoverBody"] {
                background: #1E293B !important;
                border: 1px solid #475569 !important;
            }
        }
    </style>
    """, unsafe_allow_html=True)
    st.markdown(CHAINLIT_SYSTEM_DARK_FIX, unsafe_allow_html=True)


cam_key = f"cam_file_{st.session_state.uploader_ver}"
gal_key = f"gal_file_{st.session_state.uploader_ver}"
fil_key = f"doc_file_{st.session_state.uploader_ver}"


attached_file = (
    st.session_state.get(cam_key)
    or st.session_state.get(gal_key)
    or st.session_state.get(fil_key)
)


# Top Header Row with Right-Side Theme Selector Icon (System / Dark)
col_hdr, col_thm = st.columns([11, 1], vertical_alignment="center")
with col_hdr:
    st.markdown('<div class="slim-header">📚 Standard 3 to 8 Smart AI Palaj Teacher</div>', unsafe_allow_html=True)
with col_thm:
    with st.container():
        st.markdown('<div id="palaj-theme-btn"></div>', unsafe_allow_html=True)
        cur_ico = "🌙" if st.session_state.ui_theme == "dark" else "🌓"
        with st.popover(cur_ico, help="Theme પસંદ કરો (System / Dark)"):
            if st.button("🖥️ System Theme", key="thm_sys_btn", use_container_width=True):
                st.session_state.ui_theme = "system"
                st.rerun()
            if st.button("🌙 Dark Theme", key="thm_drk_btn", use_container_width=True):
                st.session_state.ui_theme = "dark"
                st.rerun()


# Unified Bottom Input Bar (Single Box for Mobile & Desktop: + | Text | Mic | Send)
with st.container():
    st.markdown('<div id="palaj-input-anchor"></div>', unsafe_allow_html=True)


    # 1) Voice Recorder directly attached inside top of input box when Mic clicked
    if st.session_state.mic_open:
        c_mic_lbl, c_mic_cls = st.columns([8, 2], vertical_alignment="center")
        c_mic_lbl.caption("🎙️ નીચે માઈક દબાવીને ગુજરાતીમાં બોલો:")
        if c_mic_cls.button("✖", key="close_mic_btn"):
            st.session_state.mic_open = False
            st.rerun()
        audio_val = st.audio_input("રેકોર્ડ", key=f"mob_rec_{st.session_state.audio_counter}", label_visibility="collapsed")
        if audio_val is not None:
            raw_keys_tmp = st.secrets.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEYS") or st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""
            keys_tmp = [k.strip().strip("\"'") for k in str(raw_keys_tmp).split(",") if k.strip()]
            spoken, err_msg = transcribe_gujarati(audio_val, keys_tmp)
            st.session_state.audio_counter += 1
            st.session_state.mic_open = False
            if spoken:
                st.session_state.draft_text = f"{st.session_state.draft_text} {spoken}".strip()
                st.session_state.input_version += 1
            elif err_msg:
                st.warning(err_msg)
            st.rerun()


    # 2) Gallery or File Uploader inside top of input box when clicked
    if st.session_state.active_tool == "gallery" and not attached_file:
        c_gl, c_gc = st.columns([8, 2], vertical_alignment="center")
        c_gl.caption("🖼️ ગેલેરીમાંથી ફોટો પસંદ કરો:")
        if c_gc.button("✖", key="cls_gal_btn"):
            st.session_state.active_tool = None
            st.rerun()
        _ = st.file_uploader("Gallery", type=["png", "jpg", "jpeg", "webp"], key=gal_key, label_visibility="collapsed")


    elif st.session_state.active_tool == "files" and not attached_file:
        c_fl, c_fc = st.columns([8, 2], vertical_alignment="center")
        c_fl.caption("📄 PDF / ફાઈલ પસંદ કરો:")
        if c_fc.button("✖", key="cls_fil_btn"):
            st.session_state.active_tool = None
            st.rerun()
        _ = st.file_uploader("Files", type=["pdf", "txt"], key=fil_key, label_visibility="collapsed")


    # 3) Attached File Thumbnail inside top of input box
    if attached_file:
        c_img, c_txt, c_rm = st.columns([1.2, 7.3, 1.5], vertical_alignment="center")
        try:
            c_img.image(Image.open(io.BytesIO(attached_file.getvalue())), width=36)
        except Exception:
            c_img.markdown("📄")
        c_txt.caption(f"📎 {getattr(attached_file, 'name', 'Camera Photo')[:26]}")
        if c_rm.button("✖", key="rm_att_btn"):
            st.session_state.uploader_ver += 1
            st.session_state.active_tool = None
            st.rerun()


    # 4) Main Single Row: [ + ] [ Text Input ] [ Mic ] [ Send ]
    col_plus, col_in, col_mic, col_send = st.columns([1.1, 8, 1.1, 1.1], vertical_alignment="center")
    with col_plus:
        with st.popover("➕", help="કેમેરા, ગેલેરી, ફાઈલ"):
            ic1, ic2, ic3 = st.columns(3)
            if ic1.button("📷", key="ico_cam", help="કેમેરા"):
                st.session_state.active_tool = "camera"
                st.session_state.mic_open = False
                st.rerun()
            if ic2.button("🖼️", key="ico_gal", help="ગેલેરી"):
                st.session_state.active_tool = "gallery"
                st.session_state.mic_open = False
                st.rerun()
            if ic3.button("📄", key="ico_fil", help="ફાઈલ"):
                st.session_state.active_tool = "files"
                st.session_state.mic_open = False
                st.rerun()
    with col_in:
        user_text = st.text_area(
            "પ્રશ્ન...",
            value=st.session_state.draft_text,
            key=f"chat_box_{st.session_state.input_version}",
            height=48,
            placeholder="✏️ પાલજ શિક્ષકને પ્રશ્ન પૂછો...",
            label_visibility="collapsed"
        )
        st.session_state.draft_text = user_text
    with col_mic:
        if st.button("🎙️", key="real_mic_btn", help="બોલીને લખો"):
            st.session_state.mic_open = not st.session_state.mic_open
            st.session_state.active_tool = None
            st.rerun()
    with col_send:
        send_clicked = st.button("🚀", type="primary", key="real_send_btn", help="મોકલો")


quick_action = None
with st.sidebar:
    st.markdown("### 🎓 સ્માર્ટ AI શિક્ષક")
    raw_keys = st.secrets.get("GEMINI_API_KEYS") or os.environ.get("GEMINI_API_KEYS") or st.secrets.get("GEMINI_API_KEY") or os.environ.get("GEMINI_API_KEY") or ""
    api_keys = [k.strip().strip("\"'") for k in str(raw_keys).split(",") if k.strip()]
    model_choice = st.selectbox("🤖 AI મોડેલ:", ACTIVE_MODELS)


    c1, c2 = st.columns(2)
    if c1.button("📖 સારાંશ", use_container_width=True): quick_action = "summary"
    if c1.button("📝 MCQ ટેસ્ટ", use_container_width=True): quick_action = "mcq"
    if c2.button("📝 સ્વાધ્યાય", use_container_width=True): quick_action = "exercise"
    if c2.button("💡 ઉદાહરણ", use_container_width=True): quick_action = "easy_example"


    st.divider()
    if st.button("➕ નવી ચેટ (New Chat)", use_container_width=True):
        sync_current_session()
        st.session_state.messages = []
        st.session_state.active_session_idx = None
        st.session_state.mcq_questions = None
        st.session_state.mcq_user_answers = {}
        st.session_state.mcq_checked = False
        st.session_state.draft_text = ""
        st.session_state.active_tool = None
        st.session_state.mic_open = False
        st.session_state.uploader_ver += 1
        st.session_state.input_version += 1
        st.rerun()


    if st.session_state.chat_sessions:
        st.markdown("#### 📜 ચેટ ઇતિહાસ")
        for s_idx, sess in enumerate(st.session_state.chat_sessions[:12]):
            if st.button(f"💬 {sess['title']}", key=f"hist_sess_{s_idx}", use_container_width=True):
                sync_current_session()
                st.session_state.messages = list(sess["messages"])
                st.session_state.active_session_idx = s_idx
                st.session_state.mcq_questions = None
                st.session_state.mcq_checked = False
                st.rerun()


    sidebar_pdf_slot = st.empty()


# Full-Screen Camera Modal
if st.session_state.active_tool == "camera" and not attached_file:
    with st.container(border=True):
        st.markdown('<div id="palaj-full-camera"></div>', unsafe_allow_html=True)
        c_cam_t, c_cam_x = st.columns([8, 2], vertical_alignment="center")
        c_cam_t.markdown("#### 📷 કેમેરા")
        if c_cam_x.button("✖ બંધ", key="close_cam_modal", use_container_width=True):
            st.session_state.active_tool = None
            st.rerun()
        cam_shot = st.camera_input("ફોટો પાડો", key=cam_key, label_visibility="collapsed")
        if cam_shot is not None:
            st.session_state.active_tool = None
            st.rerun()


if send_clicked and (user_text.strip() or attached_file):
    st.session_state.messages.append({"role": "user", "content": user_text.strip() or "[ફોટો / ફાઈલ સંલગ્ન છે]"})
    sync_current_session()
    st.session_state.draft_text = ""
    st.session_state.active_tool = None
    st.session_state.mic_open = False
    st.session_state.input_version += 1
    st.rerun()


if quick_action:
    prompts = {"summary": "છેલ્લી ચર્ચા મુજબના પાઠનો મુદ્દાસર સારાંશ આપો.", "exercise": "છેલ્લી ચર્ચા મુજબના પાઠના સ્વાધ્યાયના પ્રશ્નો અને જવાબો આપો.", "mcq": "છેલ્લી ચર્ચા મુજબ ૫ MCQ બનાવો. ફોર્મેટ:\nપ્રશ્ન 1: પ્રશ્ન?\nA. ...\nB. ...\nC. ...\nD. ...\nસાચો જવાબ: B\nસમજૂતી: ...", "easy_example": "છેલ્લી ચર્ચા મુજબના વિષયના સરળ ઉદાહરણો આપો."}
    if quick_action == "mcq":
        st.session_state.mcq_questions = None
        st.session_state.mcq_user_answers = {}
        st.session_state.mcq_checked = False
    st.session_state.messages.append({"role": "user", "content": prompts[quick_action]})
    sync_current_session()


# Chat History
for idx_m, m in enumerate(st.session_state.messages):
    with st.chat_message(m["role"]):
        render_message_with_visuals(
            m["content"], m.get("image_bytes"), msg_idx=idx_m, math_svg=m.get("math_svg"),
            is_map_query=m.get("is_map_query", False), raw_query=m.get("raw_query", ""), cached_map_bytes=m.get("map_bytes")
        )


if st.session_state.mcq_questions:
    st.divider()
    st.markdown("### 📝 MCQ ટેસ્ટ - ૫ પ્રશ્નો")
    for i, q in enumerate(st.session_state.mcq_questions):
        st.markdown(f"**પ્રશ્ન {i+1}:** {q['question']}")
        keys = list(q["options"].keys())
        labels = [f"{k}. {q['options'][k]}" for k in keys]
        cur = st.session_state.mcq_user_answers.get(i)
        choice = st.radio("વિકલ્પ પસંદ કરો:", labels, index=(keys.index(cur) if cur in keys else None), key=f"mcq_{i}")
        st.session_state.mcq_user_answers[i] = choice[0] if choice else None
    if st.button("🏆 સ્કોર તપાસો"):
        st.session_state.mcq_checked = True
    if st.session_state.mcq_checked:
        score = sum(1 for i, q in enumerate(st.session_state.mcq_questions) if st.session_state.mcq_user_answers.get(i) == q["answer"])
        st.success(f"🎯 તમારો સ્કોર: **{score} / {len(st.session_state.mcq_questions)}**")


# Generate AI Response
if st.session_state.messages and st.session_state.messages[-1]["role"] == "user":
    clean_q = st.session_state.messages[-1]["content"].strip()
    with st.chat_message("assistant"):
        if not HAS_GENAI or not api_keys:
            st.error("⚠️ Secrets માં GEMINI_API_KEY દાખલ કરો.")
        else:
            user_att_parts = []
            if attached_file:
                fb = attached_file.getvalue()
                if getattr(attached_file, "type", "") == "application/pdf":
                    user_att_parts.append(types.Part.from_bytes(data=fb, mime_type="application/pdf"))
                else:
                    user_att_parts.append(Image.open(io.BytesIO(fb)))
                st.session_state.uploader_ver += 1


            grade, subject, local_pdf_paths = resolve_grade_subject_and_pdfs(clean_q, syllabus_data)
            is_map_q = wants_map(clean_q)
            math_svg_code = build_math_fraction_svg(clean_q) if (wants_math_geometry_visual(clean_q) and not is_map_q) else None
            is_drawing_q = wants_any_drawing_or_diagram(clean_q) and not is_map_q and not math_svg_code


            if is_map_q:
                st.markdown('<div class="book-badge">🗺️ પાઠ્યપુસ્તક શૈલીનો અસલી ભૌગોલિક સરહદો સાથેનો નકશો</div>', unsafe_allow_html=True)
            elif grade and subject and local_pdf_paths:
                st.markdown(f'<div class="book-badge">📖 ધોરણ {grade} | {_SUBJECT_LABELS.get(subject, subject)}</div>', unsafe_allow_html=True)


            recent_hist = "\n".join(f"{'વિદ્યાર્થી' if m['role']=='user' else 'શિક્ષક'}: {m['content']}" for m in st.session_state.messages[:-1][-3:])
            book_page_parts = build_vision_pdf_parts(local_pdf_paths[0]) if (local_pdf_paths and needs_textbook_vision(clean_q)) else []
            generated_img_bytes = generate_clean_drawing(clean_q, api_keys) if is_drawing_q else None


            visual_instruction = ""
            if is_map_q:
                visual_instruction = (
                    "\n**મહત્વની સૂચના:** પ્રશ્ન મુજબ સાચો ```map_json બ્લોક ફરજિયાત આપો:\n"
                    "- જો **કોઈ એક જિલ્લો, તાલુકો કે ગામ** (જેમ કે મહેસાણા જિલ્લો, પાટણ જિલ્લો, વિસનગર તાલુકો, પલાજ ગામ) પૂછ્યું હોય તો **ફરજિયાત** `\"region\": \"local\"` રાખો, `\"osm_query_en\"` માં અંગ્રેજી નામ (જેમ કે `\"Mehsana district, Gujarat, India\"`) અને `\"sub_places_en\"` માં અંદરના તાલુકા/સ્થળો આપો.\n"
                    "- જો વપરાશકર્તાએ **'ફક્ત / માત્ર / only' અમુક જિલ્લા કે રાજ્યો** પૂછ્યા હોય, તો `\"only_selected\": true` રાખો અને `\"highlights\"` માં ફક્ત તે જ જિલ્લાઓ/રાજ્યોના ગુજરાતી નામ આપો.\n"
                    "- જો **સમગ્ર ગુજરાત** પૂછ્યું હોય તો `\"region\": \"gujarat\", \"only_selected\": false` રાખો.\n"
                    "- જો **ભારત** પૂછ્યું હોય તો `\"region\": \"india\"` રાખો. જો **વિશ્વ** પૂછ્યું હોય તો `\"region\": \"world\"` રાખો.\n"
                    "```map_json\n"
                    '{"region": "local", "osm_query_en": "Mehsana district, Gujarat, India", "header_top": "સામાજિક વિજ્ઞાન - નકશા પૂર્તિ", "title": "મહેસાણા જિલ્લાનો નકશો", "sub_places_en": [{"en": "Mehsana, Gujarat", "guj": "મહેસાણા"}, {"en": "Visnagar, Gujarat", "guj": "વિસનગર"}], "legend": [{"color": "#FEF9C3", "label": "મહેસાણા જિલ્લો"}]}\n'
                    "```\nઅને નીચે પ્રશ્નમાં પૂછેલા વિસ્તાર/સ્થળોની મુદ્દાસર વિગતવાર સમજૂતી આપો."
                )
            elif is_drawing_q and generated_img_bytes:
                visual_instruction = "\n**મહત્વની સૂચના:** સિસ્ટમ દ્વારા ઉપર રંગીન ચિત્ર પહેલેથી જ દર્શાવવામાં આવ્યું છે! સીધો જ આ ચિત્ર વિશે વિદ્યાર્થીઓને ગમે તેવો સરળ અને મુદ્દાસર પરિચય આપો."
            elif is_drawing_q and not generated_img_bytes:
                visual_instruction = '\n**મહત્વની સૂચના:** તમારે જવાબમાં સૌથી પહેલા એકદમ સુંદર, રંગીન અને વિગતવાર `<svg width="100%" viewBox="0 0 520 350" xmlns="http://www.w3.org/2000/svg"><rect width="520" height="350" fill="#FFFFFF"/>...</svg>` ચિત્ર/આકૃતિ દોરવી જ પડશે.'


            sys_prompt = f"તમે ધોરણ 3 થી 8 ના વિદ્યાર્થીઓ અને શિક્ષકો માટેના ઝડપી અને નિષ્ણાત AI સહાયક છો. જવાબ શુદ્ધ ગુજરાતીમાં, ટૂંકમાં અને મુદ્દાસર આપો.{visual_instruction}"
            prompt_text = f"{sys_prompt}\n\n{recent_hist}\nપ્રશ્ન: {clean_q}"


            placeholder = st.empty()
            placeholder.markdown("⚡ *જવાબ તૈયાર થઈ રહ્યો છે...*")
            answer_text, success, last_err, computed_map_bytes = "", False, None, None


            for key in api_keys:
                client = get_cached_client(key)
                for mod in get_available_models_cached(key, model_choice):
                    try:
                        temp = ""
                        for chunk in client.models.generate_content_stream(model=mod, contents=book_page_parts + user_att_parts + [prompt_text]):
                            if chunk.text:
                                temp += chunk.text
                                if "```map_json" not in temp and "<svg" not in temp.lower():
                                    placeholder.markdown(temp + "▌")
                        if temp.strip():
                            placeholder.empty()
                            computed_map_bytes, _ = extract_or_build_map_bytes(temp, is_map_query=is_map_q, raw_query=clean_q) if (is_map_q or "```map_json" in temp) else (None, temp)
                            render_message_with_visuals(
                                temp, generated_img_bytes, msg_idx=len(st.session_state.messages),
                                math_svg=math_svg_code, is_map_query=is_map_q, raw_query=clean_q, cached_map_bytes=computed_map_bytes
                            )
                            answer_text, success = temp, True
                            break
                    except Exception as e:
                        last_err = e
                        if any(x in str(e) for x in ("429", "RESOURCE_EXHAUSTED", "API_KEY_INVALID")):
                            break
                if success:
                    break


            if success:
                st.session_state.messages.append({
                    "role": "assistant", "content": answer_text, "map_bytes": computed_map_bytes,
                    "image_bytes": generated_img_bytes, "math_svg": math_svg_code,
                    "is_map_query": is_map_q, "raw_query": clean_q
                })
                sync_current_session()
                if quick_action == "mcq" and st.session_state.mcq_questions is None:
                    if parsed := parse_mcq(answer_text):
                        st.session_state.mcq_questions = parsed
                st.rerun()
            else:
                placeholder.empty()
                st.error(f"❌ {format_friendly_error(last_err)}")


if st.session_state.messages:
    with sidebar_pdf_slot.container():
        st.divider()
        _ = st.download_button(
            "📄 PDF નોટ્સ (નકશા/ચાર્ટ સહિત)",
            data=build_pdf_bytes(st.session_state.messages),
            file_name="palaj_classroom_notes.pdf",
            mime="application/pdf",
            use_container_width=True,
            key=f"dl_pdf_btn_{len(st.session_state.messages)}"
        )
