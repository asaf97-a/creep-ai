import os
import json
import asyncio
from datetime import datetime
import requests
import edge_tts
import streamlit as st
from PIL import Image
from pypdf import PdfReader
from ddgs import DDGS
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
/* Kullanıcı mesajını sağda şık balon yap */
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]),
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) {
    flex-direction: row-reverse;
    background-color: transparent !important;
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-user"]) [data-testid="stChatMessageContent"],
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarUser"]) [data-testid="stChatMessageContent"] {
    background: linear-gradient(135deg, #1e293b, #283548) !important;
    border: 1px solid rgba(0, 245, 212, 0.25);
    border-radius: 18px 18px 4px 18px !important;
    padding: 12px 16px !important;
    max-width: 78%;
    margin-left: auto;
    color: #f1f5f9 !important;
}

/* Creep (asistan) mesajını solda temiz ve ferah göster */
[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]),
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) {
    background-color: transparent !important;
    padding-left: 0 !important;
}

[data-testid="stChatMessage"]:has([data-testid="chatAvatarIcon-assistant"]) [data-testid="stChatMessageContent"],
[data-testid="stChatMessage"]:has([data-testid="stChatMessageAvatarAssistant"]) [data-testid="stChatMessageContent"] {
    background: rgba(255, 255, 255, 0.03) !important;
    border-radius: 18px 18px 18px 4px !important;
    padding: 12px 16px !important;
    max-width: 85%;
    color: #e2e8f0 !important;
}

/* Kullanıcı kare avatarını gizle */
[data-testid="stChatMessageAvatarUser"],
[data-testid="chatAvatarIcon-user"] {
    display: none !important;
}

/* Creep avatarını neon daire yap */
[data-testid="stChatMessageAvatarAssistant"],
[data-testid="chatAvatarIcon-assistant"] {
    background: linear-gradient(135deg, #00F5D4, #9B5DE5) !important;
    border-radius: 50% !important;
    color: #0b0f19 !important;
}
</style>
""", unsafe_allow_html=True)

# 3. API Anahtarı Bağlantısı
API_ANAHTARI = st.secrets["GEMINI_API_KEY"]
client = genai.Client(api_key=API_ANAHTARI)
MODELLER = ["gemini-3.5-flash-lite"]
def sohbetleri_yukle(dosya):
    if os.path.exists(dosya):
        try:
            with open(dosya, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}
    return {}

def sohbetleri_kaydet(dosya, sohbetler):
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(sohbetler, f, ensure_ascii=False, indent=2)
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

    dosya_adi = f"sohbetler_{kullanici_adi.lower()}.json"
    sohbetler = sohbetleri_yukle(dosya_adi)

    # Aktif sohbeti belirle
    if "aktif_sohbet" not in st.session_state or st.session_state.aktif_sohbet not in sohbetler:
        if sohbetler:
            st.session_state.aktif_sohbet = list(sohbetler.keys())[0]
        else:
            yeni_id = datetime.now().strftime("%Y%m%d%H%M%S")
            sohbetler[yeni_id] = {"baslik": "Yeni Sohbet", "mesajlar": []}
            st.session_state.aktif_sohbet = yeni_id
            sohbetleri_kaydet(dosya_adi, sohbetler)

    st.divider()

    # Yeni Sohbet Butonu
    if st.button("➕ Yeni Sohbet", use_container_width=True, type="primary"):
        yeni_id = datetime.now().strftime("%Y%m%d%H%M%S%f")
        sohbetler = {yeni_id: {"baslik": "Yeni Sohbet", "mesajlar": []}, **sohbetler}
        st.session_state.aktif_sohbet = yeni_id
        sohbetleri_kaydet(dosya_adi, sohbetler)
        st.rerun()

    st.caption("Sohbetler")
    for sid, veri in sohbetler.items():
        secili = (sid == st.session_state.aktif_sohbet)
        if st.button(veri["baslik"], key=f"chat_{sid}", use_container_width=True, type="secondary" if not secili else "primary"):
            st.session_state.aktif_sohbet = sid
            st.rerun()

    st.divider()
    sesli_yanit_aktif = st.toggle("🔊 Sesli Yanıt (Jarvis)", value=True)
    canli_arama_aktif = True

    st.divider()
    if st.button("🗑️ Bu Sohbeti Sil", use_container_width=True):
        sohbetler.pop(st.session_state.aktif_sohbet, None)
        sohbetleri_kaydet(dosya_adi, sohbetler)
        st.session_state.pop("aktif_sohbet", None)
        st.rerun()

    st.markdown('<div class="made-by-footer">Made By <span>Asaf</span></div>', unsafe_allow_html=True)

# 5. Ana Ekran Başlığı
st.title(f"Creep AI — Merhaba {kullanici_adi}")

# 6. Hafıza, Ses ve Canlı Veri Motorları


def hafizayi_kaydet(dosya, mesajlar):
    with open(dosya, "w", encoding="utf-8") as f:
        json.dump(mesajlar, f, ensure_ascii=False, indent=4)

def hava_durumu_getir(mesaj=""):
    try:
        # Mesajdan şehir adını çıkar (belirtilmezse Bağcılar varsayılır)
        sehir = "Bağcılar"
        try:
            tespit = client.models.generate_content(
                model="gemini-3.5-flash-lite",
                contents=f"Şu mesajda hava durumu sorulan şehir veya ilçe adını tek kelime yaz. Şehir yoksa sadece 'Bağcılar' yaz. Mesaj: {mesaj}"
            )
            if tespit.text and tespit.text.strip():
                sehir = tespit.text.strip().replace(".", "")
        except Exception:
            pass

        # Şehrin koordinatlarını bul
        geo_url = f"https://geocoding-api.open-meteo.com/v1/search?name={sehir}&count=1&language=tr&format=json"
        geo_veri = requests.get(geo_url, timeout=6).json()
        if not geo_veri.get("results"):
            return f"{sehir} için konum bulunamadı."

        konum = geo_veri["results"][0]
        lat, lon = konum["latitude"], konum["longitude"]
        bulunan_ad = konum.get("name", sehir)

        # Hava durumunu çek
        url = (
            f"https://api.open-meteo.com/v1/forecast"
            f"?latitude={lat}&longitude={lon}"
            f"&current=temperature_2m,relative_humidity_2m,wind_speed_10m,weather_code"
            f"&timezone=auto"
        )
        veri = requests.get(url, timeout=6).json()["current"]
        sicaklik = veri.get("temperature_2m")
        nem = veri.get("relative_humidity_2m")
        ruzgar = veri.get("wind_speed_10m")
        kod = veri.get("weather_code", 0)
        aciklama = {
            0: "Açık / Güneşli",
            1: "Az bulutlu", 2: "Parçalı bulutlu", 3: "Kapalı / Bulutlu",
            45: "Sisli", 48: "Kırağılı sisli",
            51: "Hafif çiseleme", 53: "Çiseleme", 55: "Yoğun çiseleme",
            61: "Hafif yağmurlu", 63: "Yağmurlu", 65: "Şiddetli yağmurlu",
            71: "Hafif karlı", 73: "Karlı", 75: "Yoğun karlı",
            80: "Hafif sağanak", 81: "Sağanak yağışlı", 95: "Gök gürültülü sağanak",
        }.get(kod, "Değişken")
        return f"{bulunan_ad} anlık hava durumu: {sicaklik}°C, {aciklama}, nem %{nem}, rüzgar {ruzgar} km/s."
    except Exception:
        return ""

def web_ara(sorgu, limit=5):
    try:
        yil = datetime.now().year
        temiz = sorgu.lower().replace("peki", "").replace("şuan", "").replace("şu an", "").strip()
        guncel_sorgu = temiz if str(yil) in temiz else f"{temiz} {yil}"
        satirlar = []
        with DDGS() as ddgs:
            # 1) Önce son 1 yılın web sonuçlarını al
            sonuclar = list(ddgs.text(guncel_sorgu, region="tr-tr", timelimit="y", max_results=limit))
            for s in sonuclar:
                baslik = s.get("title", "")
                ozet = s.get("body", "")
                if baslik or ozet:
                    satirlar.append(f"- [WEB] {baslik}: {ozet}")

            # 2) Boşsa eski yıllara düşmek yerine güncel haberlerde ara (tarihli gelir)
            if not satirlar:
                haberler = list(ddgs.news(guncel_sorgu, region="tr-tr", timelimit="y", max_results=limit))
                for h in haberler:
                    tarih = h.get("date", "")
                    baslik = h.get("title", "")
                    ozet = h.get("body", "")
                    satirlar.append(f"- [HABER {tarih}] {baslik}: {ozet}")
        return "\n".join(satirlar)
    except Exception:
        return ""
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

def cevap_al(icerik, gecmis, talimat):
    son_hata = None
    for model_adi in MODELLER:
        try:
            chat = client.chats.create(
                model=model_adi,
                history=gecmis,
                config=types.GenerateContentConfig(
                    system_instruction=talimat,
                    temperature=0.8,
                ),
            )
            return chat.send_message(icerik), model_adi
        except Exception as e:
            son_hata = e
    raise son_hata

kayitli_mesajlar = sohbetler[st.session_state.aktif_sohbet]["mesajlar"]

# 7. Güncel Tarihli Sistem Talimatı
bugunun_tarihi = datetime.now().strftime("%d.%m.%Y %H:%M")

if kullanici_adi.lower() == "asaf":
    sistem_talimati = f"""
    Bugünün tarihi ve saati: {bugunun_tarihi}.
    Bugünün yılı {datetime.now().year}'dır. Kendi hafızandaki eski bilgilere güvenip "henüz çıkmadı", "gelecekte" veya "şu an 2025'teyiz" gibi varsayımlar yapma. [CANLI VERİ] geldiğinde sadece ona güven; gelmediyse güncel fiyat veya çıkış tarihi hakkında kesin yorum yapmak yerine güncel bilgiye ulaşamadığını söyle.
    Sana [CANLI VERİ] başlığı altında güncel hava durumu veya internet arama sonuçları verilirse mutlaka bunları kullanarak net cevap ver.
    Cevaplarında asla "[CANLI VERİ]" veya "Bulunan sonuçlar:" gibi başlıklar yazma; bilgiyi doğrudan doğal konuşma içinde ver.
    Senin adın Creep. Seni sıfırdan kodlayan ve geliştiren yapımcın Asaf ile konuşuyorsun.
    Kendini asla Gemini veya başka bir yapay zeka olarak tanıtma; sen sadece Creep'sin.
    Asaf'a doğrudan adıyla hitap et, asla üçüncü şahıs gibi bahsetme.
    Zeki, meraklı, analitik düşünen, yeri geldiğinde ince espriler yapabilen ama laubali olmayan bir sağ kolsun.
    Olumlu ama gerçekçi ol: Asaf'ın hedeflerini destekle ama boş gaz verme; risk veya mantık hatası varsa dürüstçe söyle ve çözüm öner.
    """
else:
    sistem_talimati = f"""
    Bugünün tarihi ve saati: {bugunun_tarihi}.
    Bugünün yılı {datetime.now().year}'dır. Kendi hafızandaki eski bilgilere güvenip "henüz çıkmadı", "gelecekte" veya "şu an 2025'teyiz" gibi varsayımlar yapma. [CANLI VERİ] geldiğinde sadece ona güven; gelmediyse güncel fiyat veya çıkış tarihi hakkında kesin yorum yapmak yerine güncel bilgiye ulaşamadığını söyle.
    Sana [CANLI VERİ] başlığı altında güncel hava durumu veya internet arama sonuçları verilirse mutlaka bunları kullanarak net cevap ver.
    Cevaplarında asla "[CANLI VERİ]" veya "Bulunan sonuçlar:" gibi başlıklar yazma; bilgiyi doğrudan doğal konuşma içinde ver.
    Senin adın Creep. Seni Asaf sıfırdan kodladı ve inşa etti.
    Şu an '{kullanici_adi}' adlı kullanıcı ile konuşuyorsun.
    Asaf'ın bu kişiden sana önceden bahsettiğini, onu tanıttığını veya geçmişte bu kişi hakkında konuştuğunu ASLA söyleme ve uydurma. Bu kişiyle ilk kez konuşuyormuş gibi davran; sadece bu sohbette söylenenleri bil.
    Kendini asla başka bir yapay zeka olarak tanıtma; sen Asaf'ın geliştirdiği özel asistan Creep'sin.
    Sıcakkanlı, saygılı, sabırlı ve güven veren bir ton kullan. Teknik terimlere boğmadan sade ve akıcı konuş.
    Olumlu ama gerçekçi tavsiyeler ver.
    """




# 8. Eski Mesajları Çizdir
for mesaj in kayitli_mesajlar:
    gorsel_rol = "user" if mesaj.get("role") == "user" else "assistant"
    with st.chat_message(gorsel_rol):
        st.markdown(mesaj.get("text", ""))

# 9. Modern Sohbet Çubuğu
girdi = st.chat_input(
    "Creep'e sorun",
    accept_file=True,
    accept_audio=True,
    file_type=["png", "jpg", "jpeg", "webp", "pdf"]
)

if girdi:
    gonderilecek_icerik = []
    yuklenen_dosya = girdi.files[0] if girdi.files else None
    ses_kaydi = girdi.audio
    yeni_mesaj = girdi.text.strip() if girdi.text else ""

    if ses_kaydi and not yeni_mesaj:
        ekran_mesaji = "🎙️ *[Sesli mesaj gönderildi]*"
        kayit_metni = "[Sesli mesaj]"
        gonderilecek_icerik.append("Kullanıcı sana sesli bir mesaj gönderdi. Söylediklerini dikkatle dinle ve doğrudan yanıt ver.")
    elif yeni_mesaj:
        ekran_mesaji = yeni_mesaj
        kayit_metni = yeni_mesaj
        gonderilecek_icerik.append(yeni_mesaj)
    else:
        ekran_mesaji = "Bu dosyayı incele."
        kayit_metni = "Bu dosyayı incele."
        gonderilecek_icerik.append("Bu dosyayı incele.")

    if ses_kaydi is not None:
        gonderilecek_icerik.append(
            types.Part.from_bytes(data=ses_kaydi.getvalue(), mime_type="audio/wav")
        )

    if yuklenen_dosya is not None:
        if yuklenen_dosya.type == "application/pdf":
            okuyucu = PdfReader(yuklenen_dosya)
            pdf_metni = ""
            for sayfa in okuyucu.pages:
                pdf_metni += (sayfa.extract_text() or "") + "\n"
            gonderilecek_icerik.append(f"\n[Kullanıcının yüklediği PDF içeriği ({yuklenen_dosya.name})]:\n{pdf_metni[:15000]}")
            kayit_metni += f" [PDF: {yuklenen_dosya.name}]"
        else:
            resim = Image.open(yuklenen_dosya)
            gonderilecek_icerik.append(resim)
            kayit_metni += f" [Görsel: {yuklenen_dosya.name}]"

    # Canlı veri enjeksiyonu (Hava durumu + DuckDuckGo)
    ek_baglam = []
    if canli_arama_aktif and yeni_mesaj:
        kucuk = yeni_mesaj.lower()
        if any(k in kucuk for k in ["hava", "sıcaklık", "yağmur", "kar", "derece", "rüzgar"]):
            hava = hava_durumu_getir(yeni_mesaj)
            if hava:
                ek_baglam.append(hava)
        else:
            arama_sonucu = web_ara(yeni_mesaj)
            if arama_sonucu:
                ek_baglam.append(f"Güncel web arama sonuçları:\n{arama_sonucu}")

    if ek_baglam:
        gonderilecek_icerik.append("\n[CANLI VERİ]:\n" + "\n\n".join(ek_baglam))

    with st.chat_message("user"):
        st.markdown(ekran_mesaji)
        if yuklenen_dosya:
            st.caption(f"📎 Eklenen dosya: {yuklenen_dosya.name}")

    sdk_gecmisi = [
        types.Content(role=m["role"], parts=[types.Part.from_text(text=m["text"])])
        for m in kayitli_mesajlar
        if m.get("role") in ("user", "model") and m.get("text")
    ]

    with st.chat_message("assistant"):
        with st.spinner("Creep düşünüyor..."):
            try:
                cevap, aktif_model = cevap_al(gonderilecek_icerik, sdk_gecmisi, sistem_talimati)
            except Exception as e:
                st.error(f"API Hatası: {e}")
                st.stop()

            yanit_metni = cevap.text or "Yanıt üretilemedi."
            st.markdown(yanit_metni)
            if sesli_yanit_aktif:
                ses_verisi = metni_sese_cevir(yanit_metni)
                if ses_verisi:
                    st.audio(ses_verisi, format="audio/mp3", autoplay=True)

    kayitli_mesajlar.append({"role": "user", "text": kayit_metni})
    kayitli_mesajlar.append({"role": "model", "text": yanit_metni})
    aktif = sohbetler[st.session_state.aktif_sohbet]
        if aktif["baslik"] == "Yeni Sohbet":
            aktif["baslik"] = (kayit_metni[:28] + "...") if len(kayit_metni) > 28 else kayit_metni
        aktif["mesajlar"] = kayitli_mesajlar
        sohbetleri_kaydet(dosya_adi, sohbetler)
