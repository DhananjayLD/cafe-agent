import streamlit as st
import os
import json
import sys
import time
import requests
from datetime import datetime, timezone, timedelta

if sys.platform == 'win32':
    try:
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    except AttributeError:
        pass

from google import genai
import gspread
from google.oauth2.service_account import Credentials

st.set_page_config(page_title="स्टार कॅफे", page_icon="☕", layout="centered")

hide_streamlit_style = """
            <style>
            #MainMenu {visibility: hidden;}
            footer {visibility: hidden;}
            header {visibility: hidden;}
            .block-container {
                padding-top: 1rem !important;
                padding-bottom: 0rem !important;
            }
            </style>
            """
st.markdown(hide_streamlit_style, unsafe_allow_html=True)

# ==========================================
# 1. कॅफेची माहिती
# ==========================================
CAFE_INFO = """
कॅफेचे नाव: स्टार कॅफे
वेळ: सकाळी ८ ते रात्री ११
पत्ता: दुकान क्र. ५, कॉलेज रोड, नागपूर
फोन: ९८७६५४३२१०
मेनू:
- कॉफी: ₹८०
- चहा: ₹४०
- सँडविच: ₹१२०
- पिझ्झा: ₹२५०
- बर्गर: ₹१५०
- पनीर टिक्का पिझ्झा (स्पेशल): ₹२५०
स्पेशल: आजचा स्पेशल "पनीर टिक्का पिझ्झा" ₹२५०
सुविधा: वाय-फाय, पार्किंग, टेबल बुकिंग, घरपोच सेवा (५ किमी पर्यंत)
"""

# ==========================================
# 2. Gemini API Key
# ==========================================
try:
    GEMINI_KEY = st.secrets["GEMINI_API_KEY"]
except Exception:
    GEMINI_KEY = os.environ.get("GEMINI_API_KEY")

client = genai.Client(api_key=GEMINI_KEY)

# ==========================================
# 3. Google Sheets Client
# ==========================================
try:
    GCP_INFO = dict(st.secrets["gcp_service_account"])
except Exception:
    GCP_INFO = json.loads(os.environ.get("GCP_SERVICE_ACCOUNT"))

GCP_INFO["private_key"] = GCP_INFO["private_key"].replace("\\n", "\n")
creds = Credentials.from_service_account_info(
    GCP_INFO,
    scopes=["https://spreadsheets.google.com/feeds", "https://www.googleapis.com/auth/drive"]
)
client_sheet = gspread.authorize(creds)
sheet = client_sheet.open("Cafe Bookings").sheet1

# ==========================================
# 4. Telegram Notification Function (Debug सह)
# ==========================================
def send_telegram_notification(name, phone, date, time_str, people):
    """नवीन बुकिंगची notification Telegram वर पाठवा"""
    try:
        bot_token = st.secrets["TELEGRAM_BOT_TOKEN"]
        chat_id = st.secrets["TELEGRAM_CHAT_ID"]

        # Debug output - logs मध्ये दिसेल
        print(f"DEBUG: Bot Token सुरुवात = {bot_token[:15]}...")
        print(f"DEBUG: Chat ID = {chat_id}")

        message = f"""🔔 नवीन टेबल बुकिंग!

👤 नाव: {name}
📱 मोबाईल: {phone}
📅 तारीख: {date}
🕐 वेळ: {time_str}
👥 लोक: {people}

कृपया पुष्टी करा!"""

        url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
        response = requests.post(url, json={
            "chat_id": chat_id,
            "text": message,
        }, timeout=10)

        # Debug output - API response
        print(f"DEBUG Telegram Response: {response.status_code}")
        print(f"DEBUG Telegram Body: {response.text}")

    except Exception as e:
        print(f"DEBUG Telegram Exception: {e}")


# ==========================================
# 5. Streamlit UI
# ==========================================
st.markdown("<h1 style='text-align: center; color: #6b3410; font-size: 26px; margin-bottom: 0;'>☕ स्टार कॅफे</h1>", unsafe_allow_html=True)
st.markdown("<p style='text-align: center; font-size: 14px; color: gray; margin-top: 0;'>नागपूर</p>", unsafe_allow_html=True)

st.markdown(
    """
    <div style="display: flex; justify-content: center;">
        <div style="text-align: center;">
            <img src="https://images.unsplash.com/photo-1554118811-1e0d58224f24?w=400" width="200" style="border-radius: 10px;">
            <p style="font-size: 12px; margin: 0;">स्टार कॅफे</p>
        </div>
    </div>
    """,
    unsafe_allow_html=True
)

st.markdown("---")

tab1, tab2 = st.tabs(["🪑 टेबल बुक करा", "💬 चॅट करा"])

# ==========================================
# Tab 1: टेबल बुकिंग
# ==========================================
with tab1:
    st.markdown("<h3 style='color: #6b3410;'>टेबल बुक करा</h3>", unsafe_allow_html=True)

    customer_name = st.text_input("तुमचं नाव:")
    customer_phone = st.text_input("मोबाईल नंबर:")

    # भारतीय वेळ (IST) आपोआप
    IST = timezone(timedelta(hours=5, minutes=30))
    now_ist = datetime.now(tz=IST)

    booking_date = st.date_input("तारीख:", value=now_ist.date())
    booking_time = st.time_input("वेळ:", value=now_ist.time().replace(second=0, microsecond=0))
    people_count = st.number_input("किती लोक येणार?", min_value=1, max_value=20, value=2)

    if st.button("टेबल बुक करा"):
        if customer_name and customer_phone:
            try:
                sheet.append_row([
                    now_ist.strftime("%Y-%m-%d %H:%M"),
                    customer_name,
                    customer_phone,
                    str(booking_date),
                    booking_time.strftime("%H:%M"),
                    str(people_count)
                ])
                
                send_telegram_notification(
                    customer_name, customer_phone,
                    str(booking_date), booking_time.strftime("%H:%M"),
                    str(people_count)
                )
                
                st.success("✅ टेबल बुकिंग यशस्वीरित्या नोंदवली गेली! आम्ही तुम्हाला कॉल करून पुष्टी करू.")
            except Exception as e:
                st.error(f"एरर: {e}")
        else:
            st.error("कृपया नाव आणि मोबाईल नंबर भरा.")

# ==========================================
# Tab 2: चॅट (AI)
# ==========================================
with tab2:
    st.markdown("<h3 style='color: #6b3410;'>AI सहाय्यकाशी बोला</h3>", unsafe_allow_html=True)

    if "messages" not in st.session_state:
        st.session_state.messages = []

    for message in st.session_state.messages:
        with st.chat_message(message["role"]):
            st.markdown(message["content"])

    if prompt := st.chat_input("तुमचा प्रश्न इथे लिहा..."):
        with st.chat_message("user"):
            st.markdown(prompt)
        st.session_state.messages.append({"role": "user", "content": prompt})

        with st.chat_message("assistant"):
            with st.spinner("विचार करत आहे..."):
                try:
                    system_prompt = f"""
                    तुम्ही "स्टार कॅफे" चे AI सहाय्यक आहात. खाली कॅफेची माहिती दिली आहे:
                    {CAFE_INFO}
                    
                    नियम:
                    1. फक्त कॅफेच्या माहितीबद्दल उत्तर द्या (मेनू, किंमत, वेळ, पत्ता, बुकिंग, सुविधा).
                    2. बिल/ऑर्डरबद्दल अचूक उत्तर द्या, अंदाज बांधू नका.
                    3. माहिती नसेल तर "माहिती उपलब्ध नाही, कृपया फोन करा: ९८७६५४३२१०" असे सांगा.
                    4. औषध, वैद्यकीय सल्ला, किंवा कॅफेशी संबंधित नसलेल्या विषयांवर उत्तर देऊ नका.
                    5. उत्तर संक्षिप्त, मैत्रीपूर्ण आणि मराठीत ठेवा.
                    """

                    contents = []
                    for msg in st.session_state.messages:
                        role = "user" if msg["role"] == "user" else "model"
                        contents.append({"role": role, "parts": [{"text": msg["content"]}]})

                    max_retries = 3
                    for attempt in range(max_retries):
                        try:
                            response = client.models.generate_content(
                                model="gemini-3.5-flash-lite",
                                contents=contents,
                                config=genai.types.GenerateContentConfig(
                                    system_instruction=system_prompt
                                )
                            )
                            break
                        except Exception as e:
                            if "503" in str(e) and attempt < max_retries - 1:
                                time.sleep(3)
                            else:
                                raise e

                    ai_reply = response.text
                    st.markdown(ai_reply)
                    st.session_state.messages.append({"role": "assistant", "content": ai_reply})

                except Exception as e:
                    st.error(f"एक एरर आली: {e}")