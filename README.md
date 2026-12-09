# SwasthyaSetu

**SwasthyaSetu — Bridging Voices to Safe First Aid.**  
A multilingual AI first-aid and symptom triage companion supporting English and 8 Indian languages (`hi`, `kn`, `ta`, `te`, `mr`, `bn`, `gu`, `ml`), strictly decoupling conversational symptom narrowing from deterministic risk scoring and triage-gated medical guidance.

---

## Architecture

1. **Multilingual NLP Gateway (`app/services/nlp_gateway.py`, `app/services/medical_glossary.py`)**
   - Preserves Indian regional symptom expressions (*chakatte*, *khujli*, *jalan*, *sujan*, etc.) and integrates Sarvam AI (`saarika:v2`, `mayura:v1`, `bulbul:v1`) with deterministic offline fallbacks.
2. **Interactive OPQRST Chat VLM (`app/services/chat_vlm.py`, `app/prompts/opqrst_system.txt`)**
   - Conducts a 2–4 turn OPQRST intake and emits a structured `ClinicalIntakePayload`. Never assigns triage levels or recommends medications.
3. **Isolated Vision Scorer & Deterministic Triage Engine (`app/services/vision_scorer.py`, `app/services/triage_engine.py`)**
   - Zero-shot `google/medsiglip-448` visual category scoring + Tier-1 hard red-flag overrides + Tier-2 weighted composite risk score (`LOW`, `MID`, `HIGH`).
4. **Triage-Gated First-Aid & OTC RAG Engine (`app/services/rag_engine.py`, `knowledge_base/`)**
   - Retrieves verified Red Cross / WHO first-aid protocols and OpenFDA / DailyMed OTC monographs.
   - Strictly blocks OTC suggestions on `MID` and `HIGH` cases and filters `LOW` OTC options by allergies, pregnancy/nursing, and age group.
5. **Clinical Web UI (`ui/static/`)**
   - Accessible, split-pane clinical workspace served directly by FastAPI.

---

## Quickstart

```powershell
# 1. Create and activate virtual environment
python -m venv .venv
.venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Copy environment template (defaults to deterministic offline mode)
Copy-Item .env.example .env

# 4. Build the local knowledge base index
python -m knowledge_base.build_index

# 5. Run the FastAPI server and Clinical UI
uvicorn app.main:app --reload
```

Open `http://127.0.0.1:8000` in your browser.

---

## Running Tests & Safety Verification

```powershell
.venv\Scripts\python.exe -m pytest -v
```

The test suite includes **68 tests**, including a **30-case synthetic clinical safety suite** (`tests/test_safety_suite.py`) verifying:
- **0% under-triage** on `HIGH` red-flag emergencies
- **100% medication gating integrity** (`otc_suggestions == []` whenever `triage_level != "LOW"`)
