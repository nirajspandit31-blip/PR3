import streamlit as st
from supabase import create_client, Client
import time
import numpy as np
from io import BytesIO
import wave
import json
from vosk import Model, KaldiRecognizer
import soundfile as sf
import os
import datetime
import requests  # for Gemini API

# ---------------- Streamlit Config ----------------
st.set_page_config(page_title="HealthGPT - Your Pocket Doctor",
                   page_icon="🩺", layout="wide")

# ---------------- Supabase Setup ----------------
SUPABASE_URL = "https://jnhfadolvhrwpnpjnwqw.supabase.co"
SUPABASE_KEY = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJzdXBhYmFzZSIsInJlZiI6ImpuaGZhZG9sdmhyd3BucGpud3F3Iiwicm9sZSI6InNlcnZpY2Vfcm9sZSIsImlhdCI6MTc1OTU4NTkwMiwiZXhwIjoyMDc1MTYxOTAyfQ.I1Mdj6Sfej90o2zUEWN1qZwlX7MpzU8hdtQbhbMQnow"
supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)
BUCKET_NAME = "audio-stream"

# ---------------- Sidebar ----------------
st.sidebar.title("⚙ Settings")
refresh_rate = st.sidebar.slider("Refresh every (seconds)", 1, 5, 2)
st.sidebar.info("This app listens for ESP32 → Supabase → Vosk → HealthGPT audio in real time.")

# ---------------- Header ----------------
st.markdown("""
    <h1 style='text-align:center; color:#2E86C1;'>🩺 HealthGPT - Your Pocket Doctor</h1>
    <p style='text-align:center; color:gray;'>AI-powered real-time symptom extraction and prescription suggestions</p>
""", unsafe_allow_html=True)

# ---------------- Load Vosk Model ----------------
model_path = r"F:\Desktop\app - Copy - Copy\models\vosk-model-small-en-us-0.15"
if not os.path.exists(model_path) or not os.path.isdir(model_path):
    st.error(f"❌ Vosk model folder not found at:\n{model_path}\nPlease download and extract a Vosk model and update model_path.")
    st.stop()

try:
    with st.spinner("🔄 Loading Vosk speech recognition model..."):
        vosk_model = Model(model_path)
    st.success("✅ Vosk model loaded successfully!")
except Exception as e:
    st.error(f"❌ Failed to load Vosk model: {e}")
    st.stop()

# ---------------- Medication Dataset ----------------
MED_DATA = [
    {"id":1, "symptom":"fever", "medicine":"Paracetamol", "category":"Analgesic / Antipyretic", "notes":"Reduces fever and mild pain"},
    {"id":2, "symptom":"headache", "medicine":"Ibuprofen", "category":"Analgesic / Anti-inflammatory", "notes":"Avoid on empty stomach"},
    {"id":3, "symptom":"cold", "medicine":"Cetirizine", "category":"Antihistamine", "notes":"Reduces sneezing and runny nose"},
    {"id":4, "symptom":"cough dry", "medicine":"Dextromethorphan", "category":"Cough Suppressant", "notes":"For dry, non-productive cough"},
    {"id":5, "symptom":"cough wet", "medicine":"Ambroxol", "category":"Expectorant", "notes":"Helps clear mucus"},
    {"id":6, "symptom":"sore throat", "medicine":"Warm saline gargle / Lozenges", "category":"Home Remedy", "notes":"Soothes throat irritation"},
    {"id":7, "symptom":"runny nose", "medicine":"Loratadine", "category":"Antihistamine", "notes":"Relieves allergy-related nasal symptoms"},
    {"id":8, "symptom":"nasal congestion", "medicine":"Oxymetazoline nasal spray", "category":"Decongestant", "notes":"Short-term use only"},
    {"id":9, "symptom":"weakness", "medicine":"Multivitamin tablets", "category":"Supplement", "notes":"Helps replenish energy levels"},
    {"id":10, "symptom":"body pain", "medicine":"Paracetamol or Ibuprofen", "category":"Analgesic", "notes":"Reduces pain and inflammation"},
    {"id":11, "symptom":"stomach pain", "medicine":"Dicyclomine", "category":"Antispasmodic", "notes":"Relieves abdominal cramps"},
    {"id":12, "symptom":"indigestion", "medicine":"Antacid / Pantoprazole", "category":"Antacid / PPI", "notes":"Neutralizes stomach acid"},
    {"id":13, "symptom":"acidity", "medicine":"Omeprazole", "category":"PPI", "notes":"For acid reflux / heartburn"},
    {"id":14, "symptom":"nausea", "medicine":"Domperidone", "category":"Antiemetic", "notes":"Prevents vomiting and nausea"},
    {"id":15, "symptom":"vomiting", "medicine":"Ondansetron", "category":"Antiemetic", "notes":"For motion sickness and infections"},
    {"id":16, "symptom":"diarrhea", "medicine":"ORS + Loperamide", "category":"Rehydration / Antimotility", "notes":"Prevent dehydration"},
    {"id":17, "symptom":"constipation", "medicine":"Lactulose syrup", "category":"Laxative", "notes":"Increases bowel movement"},
    {"id":18, "symptom":"gas", "medicine":"Simethicone", "category":"Antiflatulent", "notes":"Relieves gas discomfort"},
    {"id":19, "symptom":"allergies", "medicine":"Cetirizine / Loratadine", "category":"Antihistamine", "notes":"Seasonal and skin allergies"},
    {"id":20, "symptom":"skin rashes", "medicine":"Calamine lotion", "category":"Topical Lotion", "notes":"Soothes itching"},
    {"id":21, "symptom":"itching", "medicine":"Hydroxyzine", "category":"Antihistamine", "notes":"Avoid driving (drowsiness)"},
    {"id":22, "symptom":"acne", "medicine":"Benzoyl Peroxide gel", "category":"Topical", "notes":"Reduces acne bacteria"},
    {"id":23, "symptom":"fungal infection", "medicine":"Clotrimazole cream", "category":"Antifungal", "notes":"For ringworm"},
    {"id":24, "symptom":"dandruff", "medicine":"Ketoconazole shampoo", "category":"Antifungal", "notes":"Controls scalp itching"},
    {"id":25, "symptom":"toothache", "medicine":"Diclofenac", "category":"Analgesic", "notes":"Pain relief until dental care"},
    {"id":26, "symptom":"mouth ulcer", "medicine":"Chlorhexidine mouthwash", "category":"Antiseptic", "notes":"Reduces infection"},
    {"id":27, "symptom":"eye irritation", "medicine":"Artificial tears", "category":"Eye Care", "notes":"Relieves dryness"},
    {"id":28, "symptom":"ear pain", "medicine":"Ofloxacin ear drops", "category":"Antibiotic drops", "notes":"Use after doctor advice"},
    {"id":29, "symptom":"minor burns", "medicine":"Silver Sulfadiazine cream", "category":"Topical Antibiotic", "notes":"Prevents infection"},
    {"id":30, "symptom":"cuts", "medicine":"Povidone-iodine", "category":"Antiseptic", "notes":"Clean and prevent infection"},
    {"id":31, "symptom":"muscle pain", "medicine":"Diclofenac gel", "category":"Topical Analgesic", "notes":"Relieves local pain"},
    {"id":32, "symptom":"joint pain", "medicine":"Naproxen", "category":"NSAID", "notes":"For arthritis"},
    {"id":33, "symptom":"back pain", "medicine":"Ibuprofen", "category":"Analgesic", "notes":"Pain relief and muscle relaxant"},
    {"id":34, "symptom":"insomnia", "medicine":"Melatonin", "category":"Sleep Aid", "notes":"Regulates sleep cycle"},
    {"id":35, "symptom":"anxiety", "medicine":"Alprazolam", "category":"Anxiolytic", "notes":"Prescription only"},
    {"id":36, "symptom":"depression", "medicine":"Sertraline", "category":"SSRI", "notes":"Prescription only"},
    {"id":37, "symptom":"menstrual cramps", "medicine":"Mefenamic Acid", "category":"Analgesic", "notes":"For menstrual pain"},
    {"id":38, "symptom":"high bp", "medicine":"Amlodipine", "category":"Antihypertensive", "notes":"Controls BP"},
    {"id":39, "symptom":"low bp", "medicine":"ORS + salt", "category":"First Aid", "notes":"Increase BP mildly"},
    {"id":40, "symptom":"diabetes", "medicine":"Metformin", "category":"Antidiabetic", "notes":"Controls blood sugar"},
    {"id":41, "symptom":"common cold fever", "medicine":"Paracetamol + Cetirizine", "category":"Combo", "notes":"For viral cold"},
    {"id":42, "symptom":"conjunctivitis", "medicine":"Ciprofloxacin drops", "category":"Antibiotic", "notes":"Bacterial infection"},
    {"id":43, "symptom":"sunburn", "medicine":"Aloe vera gel", "category":"Soothing", "notes":"Reduces redness"},
    {"id":44, "symptom":"dehydration", "medicine":"ORS", "category":"Rehydration", "notes":"Restore fluids"},
    {"id":45, "symptom":"sneezing", "medicine":"Fexofenadine", "category":"Antihistamine", "notes":"Non-drowsy"},
    {"id":46, "symptom":"dizziness", "medicine":"Meclizine", "category":"Antivertigo", "notes":"Prevents motion sickness"},
    {"id":47, "symptom":"shortness of breath", "medicine":"Salbutamol inhaler", "category":"Bronchodilator", "notes":"For asthma"},
    {"id":48, "symptom":"chest pain non-cardiac", "medicine":"Pantoprazole", "category":"PPI", "notes":"For acid reflux"},
    {"id":49, "symptom":"itchy scalp", "medicine":"Coal tar shampoo", "category":"Topical", "notes":"For psoriasis"},
    {"id":50, "symptom":"anemia", "medicine":"Iron + Folic acid", "category":"Supplement", "notes":"Increase RBC"}
]

# ---------------- Helper Functions ----------------
def raw_to_wav(raw_bytes):
    if not raw_bytes:
        return None
    audio_array = np.frombuffer(raw_bytes, dtype=np.int16)
    wav_io = BytesIO()
    sf.write(wav_io, audio_array, 16000, format="WAV")
    wav_io.seek(0)
    return wav_io

def transcribe_vosk(wav_file):
    wf = wave.open(wav_file, "rb")
    rec = KaldiRecognizer(vosk_model, wf.getframerate())
    text = ""
    while True:
        data = wf.readframes(4000)
        if not data:
            break
        if rec.AcceptWaveform(data):
            res = json.loads(rec.Result())
            text += " " + res.get("text", "")
    res = json.loads(rec.FinalResult())
    text += " " + res.get("text", "")
    return text.strip()

def dataset_matcher(transcribed_text):
    t = transcribed_text.lower()
    found = []
    meds = []
    for entry in MED_DATA:
        keyword = entry["symptom"].lower()
        tokens = keyword.split()
        if all(tok in t for tok in tokens) or any(tok in t for tok in tokens[:1]):
            found.append(entry["symptom"])
            meds.append({"medicine": entry["medicine"], "category": entry["category"], "notes": entry["notes"]})
    if not found:
        for entry in MED_DATA:
            for tok in entry["symptom"].split():
                if tok and tok in t:
                    found.append(entry["symptom"])
                    meds.append({"medicine": entry["medicine"], "category": entry["category"], "notes": entry["notes"]})
                    break
    unique_meds = []
    seen = set()
    for m in meds:
        key = (m["medicine"], m["category"])
        if key not in seen:
            seen.add(key)
            unique_meds.append(m)
    return list(set(found)), unique_meds

# ---------------- Gemini AI integration ----------------
GEMINI_KEY = st.secrets.get("gemini", {}).get("api_key", None)

def call_gemini_analysis(transcribed_text, max_tokens=500):
    if not GEMINI_KEY:
        raise RuntimeError("Gemini API key not configured.")
    brief_dataset = "\n".join([f"{e['id']}. {e['symptom']} -> {e['medicine']}" for e in MED_DATA[:40]])
    prompt = (
        "You are a medical assistant. Given the following patient transcribed text, extract a concise list of probable symptoms "
        "and recommend up to 3 appropriate common medicines or treatments from the provided dataset. "
        "Return JSON with keys: symptoms (list of strings) and medications (list of objects with medicine, category, notes).\n\n"
        f"DATASET (partial):\n{brief_dataset}\n\n"
        f"TRANSCRIPTION: \"{transcribed_text}\"\n\n"
        "Instructions: match symptoms from the transcription to dataset entries where possible. If no direct match, give best-guess symptoms and recommend general first-aid or OTC options. Return only valid JSON."
    )
    headers = {
        "Authorization": f"Bearer {GEMINI_KEY}",
        "Content-Type": "application/json"
    }
    body = {
        "model": "gemini-1.5-mini",
        "messages": [{"role":"user","content":prompt}],
        "max_tokens": max_tokens,
        "temperature": 0.0
    }
    resp = requests.post("https://api.gemini.ai/v1/chat/completions", headers=headers, json=body, timeout=30)
    resp.raise_for_status()
    data = resp.json()
    reply = data["choices"][0]["message"]["content"]
    try:
        parsed = json.loads(reply)
        return parsed
    except Exception:
        import re
        m = re.search(r"\{.*\}", reply, flags=re.S)
        if m:
            return json.loads(m.group(0))
        raise RuntimeError("Gemini response not JSON-parsable:\n" + reply)

# ---------------- Other helpers ----------------
def clear_supabase_bucket():
    try:
        files = supabase.storage.from_(BUCKET_NAME).list(path="")
        for f in files:
            if f["name"].endswith(".raw"):
                supabase.storage.from_(BUCKET_NAME).remove(f["name"])
        st.info("🧹 Cleared old data from Supabase bucket.")
    except Exception as e:
        st.error(f"⚠ Error clearing bucket: {e}")

def save_session(transcribed_text, analysis):
    timestamp = datetime.datetime.now().strftime("%Y-%m-%d_%H-%M-%S")
    session_name = f"session_{timestamp}.json"
    folder = "sessions"
    os.makedirs(folder, exist_ok=True)
    payload = {"timestamp": timestamp, "transcription": transcribed_text, "analysis": analysis}
    with open(os.path.join(folder, session_name), "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return session_name

# ---------------- UI and main logic ----------------
status_placeholder = st.empty()
audio_col, text_col, ai_col = st.columns([1,1,1])

if "is_running" not in st.session_state:
    st.session_state.is_running = False
if "history" not in st.session_state:
    st.session_state.history = []

col1, col2 = st.columns([1,1])
with col1:
    start_button = st.button("▶ Start Listening", use_container_width=True)
with col2:
    stop_button = st.button("⏹ Stop", use_container_width=True)

if start_button:
    st.session_state.is_running = True
    status_placeholder.info("🎙 Listening started... collecting audio from Supabase.")
if stop_button:
    st.session_state.is_running = False
    status_placeholder.warning("🛑 Listening stopped manually.")

if st.session_state.is_running:
    collected_bytes = bytearray()
    processed_files = set()
    start_time = time.time()
    MIN_DURATION = 45  # 45 seconds minimum

    while (time.time() - start_time < MIN_DURATION) and st.session_state.is_running:
        try:
            resp = supabase.storage.from_(BUCKET_NAME).list(path="")
            blobs = [f["name"] for f in resp if f["name"].endswith(".raw")]
            new_blobs = [b for b in blobs if b not in processed_files]
            for blob_name in new_blobs:
                try:
                    raw_bytes = supabase.storage.from_(BUCKET_NAME).download(blob_name)
                    if len(raw_bytes) > 1000:  # ignore blank / tiny files
                        collected_bytes.extend(raw_bytes)
                        processed_files.add(blob_name)
                        status_placeholder.info(f"🎧 Collected: {blob_name}")
                    else:
                        status_placeholder.info(f"⚠️ Ignored blank file: {blob_name}")
                except Exception as e:
                    status_placeholder.error(f"Error downloading {blob_name}: {e}")
            time.sleep(refresh_rate)
        except Exception as e:
            status_placeholder.error(f"Main loop error: {e}")
            time.sleep(2)

    if len(collected_bytes) == 0:
        status_placeholder.warning("⚠️ No audio data collected in this session.")
    else:
        status_placeholder.success(f"🎉 Audio collection complete! {len(processed_files)} files processed, {len(collected_bytes)//2/16000:.2f} seconds of audio collected.")

