import os
import json
import asyncio
from datetime import datetime
import requests
import edge_tts
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from google import genai
from google.genai import types

# 1. Sayfa Başlığı ve Ayarları
st.set_page_config(page_title="CREEP AI", page_icon="💠", layout="centered")

# 2. Fütüristik Tasarım ve CSS
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;900&display=swap');

.creep-logo-box {
    display: flex;
    align-items: center;
    gap: 12px;
    margin-bottom: 10px;
}
.creep-title {
    font-family: 'Orbitron', sans-serif;
    font-size: 26px;
    font-weight: 900;
    letter-spacing: 2px;
    background: linear-gradient(90deg, #00F5D4, #00BBF9, #9B5DE5);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    text-shadow: 0px 0px 20px rgba(0, 245, 212, 0.3);
    margin: 0;
}

.made-by-footer {
    position: fixed;
    bottom: 24px;
    left: 20px;
    font-size: 12px;
    font-family: 'Orbitron', sans-serif;
    letter-spacing: 1.5px;
    color: #8892b0;
    z-index: 999;
}
.made-by-footer span {
    background: linear-gradient(90deg, #00F5D4, #9B5DE5);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    font-weight: bold;
}

[data-testid="stChatInput"] > div {
    border-radius: 28px !important;
    padding-left: 8px !important;
    padding-right: 8px !important;
}
</style>
""", unsafe_allow_html=True)

# 3. API Anahtarı Bağlantısı
API_ANAHTARI = st.secrets["GEMINI_API_KEY"]
client = genai.Client(api_key=API_ANAHTARI)
MODELLER = ["gemini-3.5-flash-lite", "gemini-2.5-flash"]

# 4. Sol Menü
with st.sidebar:
    st.markdown("""
    <div class="creep-logo-box">
        <svg width="36" height="36" viewBox="0 0 100 100" fill="none" xmlns="http://www.w3.org/2000/svg">
            <defs>
                <linearGradient id="neonGrad" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stop-color="#00F5D4"/>
                    <stop offset="50%" stop-color="#00BBF9"/>
                    <stop offset="100%" stop-color="#9B5DE5"/>
                </linearGradient>
            </defs>
            <polygon points="50,5 93,28 93,72 50,95 7,72 7,28" stroke="url(#neonGrad)" stroke-width="6" fill="rgba(0, 245, 212, 0.08)"/>
            <polygon points="50,22 76,37 76,63 50,78 24,63 24,37" stroke="url(#neonGrad)" stroke-width="3" fill="none"/>
            <circle cx="50" cy="50" r="10" fill="url(#neonGrad)"/>
        </svg>
        <div class="creep-title">CREEP AI</div>
    </div>
    """, unsafe_allow_html=True)

    st.divider()

    kullanici_adi = st.text_input("Sisteme Kim Giriş Yapıyor?", value="Asaf").strip()
    if not kullanici_adi:
        kullanici_adi = "Misafir"

    dosya_adi = f"hafiza_{kullanici_adi.lower()}.json"
    st.info(f"Aktif Profil: **{kullanici_adi}**")

    st.divider()
    sesli_yanit_aktif = st.toggle("🔊 Sesli Yanıt (Jarvis)", value=True)
    canli_arama_aktif = st.toggle("🌐 Canlı İnternet Araması", value=False)

    st.divider()
    if st.button("🗑️ Bu Profilin Hafızasını Temizle", use_container_width=True):
        if os.path.exists(dosya_adi):
            os.remove(dosya_adi)
        st.rerun()

    st.markdown('<div class="made-by-footer">Made By <span>Asaf</span></div>', unsafe_allow_html=True)

# 5. Ana Ekran Başlığı
st.title(f"Creep AI — Merhaba {kullanici_adi}")

# 6. Hafıza, Ses ve Model Motoru
def hafizayi_yukle(dosya):
    if os.path.exists(dosya):
        try:
            with open(dosya, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return []
    return []

def hafizayi_kaydet(dosya, mesajlar):
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(mesajlar, f, ensure_ascii=False, indent=4)

async def _yedek_ses_async(metin):
    iletisim = edge_tts.Communicate(metin, "tr-TR-AhmetNeural", rate="+5%")
    ses_verisi = b""
    async for parca in iletisim.stream():
        if parca["type"] == "audio":
            ses_verisi += parca["data"]
    return ses_verisi

def metni_sese_cevir(metin):
    temiz_metin = metin.replace("*", "").replace("#", "").replace("`", "")

    eleven_key = st.secrets.get("ELEVENLABS_API_KEY", "")
    voice_id = st.secrets.get("JARVIS_VOICE_ID", "")

    if eleven_key and voice_id:
        url = f"https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"
        headers = {
            "Accept": "audio/mpeg",
            "Content-Type": "application/json",
            "xi-api-key": eleven_key
        }
        data = {
            "text": temiz_metin,
            "model_id": "eleven_multilingual_v2",
            "voice_settings": {
                "stability": 0.60,
                "similarity_boost": 0.85
            }
        }
        try:
            cevap = requests.post(url, json=data, headers=headers, timeout=15)
            if cevap.status_code == 200:
                return cevap.content
        except Exception:
            pass

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    try:
        return loop.run_until_complete(_yedek_ses_async(temiz_metin))
    except Exception:
        return None
    finally:
        loop.close()

def cevap_al(icerik, gecmis, talimat, arama_acik):
    son_hata = None
    arac_secenekleri = [[types.Tool(google_search=types.GoogleSearch())], None] if arama_acik else [None]

    for model_adi in MODELLER:
        for araclar in arac_secenekleri:
            try:
                chat = client.chats.create(
                    model=model_adi,
                    history=gecmis,
                    config=types.GenerateContentConfig(
                        system_instruction=talimat,
                        temperature=0.8,
                        tools=araclar,
                    ),
                )
                return chat.send_message(icerik), model_adi, (araclar is not None)
            except Exception as e:
                son_hata = e
    raise son_hata

kayitli_mesajlar = hafizayi_yukle(dosya_adi)

# 7. Güncel Tarihli Sistem Talimatı
bugunun_tarihi = datetime.now().strftime("%d.%m.%Y %H:%M")

if kullanici_adi.lower() == "asaf":
    sistem_talimati = f"""
    Bugünün tarihi ve saati: {bugunun_tarihi}.
    Güncel olaylar, haberler, tarihler veya canlı bilgi sorulursa ve arama aracı açıksa mutlaka kullan.
    Senin adın Creep. Seni sıfırdan kodlayan ve geliştiren yapımcın Asaf ile konuşuyorsun.
    Kendini asla Gemini veya başka bir yapay zeka olarak tanıtma; sen sadece Creep'sin.
    Asaf'a doğrudan adıyla hitap et, asla üçüncü şahıs gibi bahsetme.
    Zeki, meraklı, analitik düşünen, yeri geldiğinde ince espriler yapabilen ama
