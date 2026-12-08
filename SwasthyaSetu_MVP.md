# MVP Specification: Multilingual AI First-Aid & Triage Companion

## 1. Executive Summary
An API-first, zero-training clinical intake and triage prototype designed to assist users with acute physical symptoms (skin lesions, burns, cuts/abrasions, deeper lacerations, bruising/swelling, and localized infections). 

To eliminate generative hallucinations in risk assessment and medication guidance, the system strictly decouples **conversational symptom narrowing** from **deterministic/supervised classification and triage**:
1. **Multilingual Voice & Text Gateway:** Handles Indian regional languages + English via pre-trained Speech-to-Text (ASR), Neural Machine Translation (NMT), and Text-to-Speech (TTS).
2. **Interactive Multimodal Chat VLM:** Analyzes uploaded symptom images and conducts a structured 2–4 turn OPQRST clinical interview to narrow down possible causes and gather severity ($1\text{--}10$) and `duration`.
3. **Isolated Classification & Triage Engine:** Runs independently of the chat LLM using zero-shot medical vision embeddings, structured clinical rules, and a pre-trained/calibrated risk scorer to classify urgency into `LOW`, `MID`, or `HIGH`.
4. **Triage-Gated First-Aid & OTC RAG Engine:** Retrieves verified first-aid steps and standard low-risk OTC options (strictly gated to `LOW` triage cases) from grounded medical knowledge bases.

---

## 2. System Architecture & Data Flow

```text
[User: Voice / Text + Symptom Image] (Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, English, etc.)
       │
       ▼
┌──────────────────────────────────────────────────────────┐
│ 1. MULTILINGUAL NLP GATEWAY (API / Pre-trained)          │
│    • ASR: Whisper-large-v3-turbo / Sarvam Saarika API    │
│    • NMT: IndicTrans2 / Sarvam Mayura / Google Translate │
└──────┬───────────────────────────────────────────────────┘
       │ (Normalized English Text + Image)
       ▼
┌──────────────────────────────────────────────────────────┐
│ 2. INTERACTIVE CHAT VLM (Pre-trained VLM API)            │
│    • Model: MedGemma-1.5-4B-IT / Gemini 2.5 Flash / Qwen │
│    • Role: Visual observation + 2-4 OPQRST follow-up Qs  │
│    • Output: Structured Clinical Intake JSON             │
└──────┬───────────────────────────────────────────────────┘
       │ (Handoff Payload: Image + JSON + Pain 1-10 + Duration)
       ▼
┌──────────────────────────────────────────────────────────┐
│ 3. ISOLATED CLASSIFICATION & TRIAGE ENGINE (Non-LLM)     │
│    • Vision Scorer: google/medsiglip-448 (Zero-Shot)     │
│    • Guardrails: Deterministic Clinical Red-Flag Rules   │
│    • Triage Classifier: Risk Matrix / Calibrated Scorer  │
│    • Output: LOW | MID | HIGH + Visual Symptom Category  │
└──────┬───────────────────────────────────────────────────┘
       │ (Triage Tier + Visual Class + Normalized Symptoms)
       ▼
┌──────────────────────────────────────────────────────────┐
│ 4. TRIAGE-GATED FIRST-AID & OTC RAG ENGINE               │
│    • Retriever: BGE-M3 + FAISS / Qdrant                  │
│    • Corpus: Red Cross First-Aid + OpenFDA OTC Monographs│
│    • Output: Action Plan + Safe OTC (LOW only) + Warnings│
└──────┬───────────────────────────────────────────────────┘
       │ (English Structured Report)
       ▼
┌──────────────────────────────────────────────────────────┐
│ 5. MULTILINGUAL RESPONSE SYNTHESIS                       │
│    • Back-Translation (NMT) + Optional TTS (IndicF5)     │
└──────────────────────────────────────────────────────────┘
```

---

## 3. Pre-Trained Models & API Stack (Zero Training)

| Pipeline Stage | Component | Recommended API / Open-Source Pre-Trained Checkpoint | Hosting / Execution Mode |
| :--- | :--- | :--- | :--- |
| **1A. Speech-to-Text (ASR)** | Multilingual Indian Voice Input | **Sarvam AI (`saarika:v2`)** API or **`openai/whisper-large-v3-turbo`** (Groq / HF Inference API) | Cloud API ($<300\text{ ms}$) |
| **1B. Translation (NMT)** | Indian Languages $\leftrightarrow$ English | **Sarvam AI (`mayura:v1`)** API, **`ai4bharat/indictrans2-indic-en-1B`**, or **Google Cloud Translation API** | Cloud API / HF Endpoint |
| **2. Interactive Chat VLM** | Image Analysis & Follow-Up Q&A | **Gemini 2.5 Flash API** (multimodal tool-calling) or **`google/medgemma-1.5-4b-it`** (Vertex AI / HF Endpoint) | API with Strict JSON Schema |
| **3A. Visual Symptom Classifier** | Isolated Image Feature Tagger | **`google/medsiglip-448`** (Zero-Shot Medical Vision-Language Encoder) | Lightweight GPU / HF Endpoint |
| **3B. Triage Engine** | Severity & Urgency Scorer | **Deterministic Red-Flag Rules + Clinical Risk Scoring Matrix** (Python microservice) | CPU ($<15\text{ ms}$) |
| **4. Knowledge Retrieval (RAG)** | Verified First-Aid & OTC Lookup | **`BAAI/bge-m3`** embeddings + **Qdrant / FAISS** vector store | CPU / Managed Vector DB |
| **5. Text-to-Speech (TTS)** | Regional Voice Output (Optional) | **Sarvam AI (`bulbul:v1`)** API or **`ai4bharat/IndicF5`** | Cloud API |

---

## 4. Module Specifications & Contracts

### Module 1: Multilingual NLP Gateway
* **Supported Languages (MVP):** English, Hindi, Kannada, Tamil, Telugu, Marathi, Bengali, Gujarati, Malayalam.
* **Medical Term Preservation:** Maintain a bilingual glossary mapping common regional symptom expressions (e.g., *chakatte*, *jalan*, *sujan*) to standardized English clinical terms before passing text to the VLM and Triage Engine.

### Module 2: Interactive Chat VLM (Symptom Narrowing)
* **Strict Behavioral Boundary:** The Chat VLM **never** assigns a triage level (`LOW`/`MID`/`HIGH`) and **never** recommends medications. Its sole job is visual observation, empathetic questioning, and structured data extraction.
* **Conversation Flow (Max 3–4 Turns):**
  1. **Turn 1 (Initial Intake):** User uploads photo + describes issue (text or voice). VLM notes visible characteristics and asks 2 targeted OPQRST questions (Onset, Provocation, Quality, Radiation, Severity, Time).
  2. **Turn 2–3 (Clarification & Context):** VLM confirms **Pain/Discomfort Scale ($1\text{--}10$)**, **Duration (`hours`)**, **Age Group** (`infant_child`, `adult`, `elderly`), and **Allergies / Pregnancy status**.
  3. **Turn 4 (Handoff Trigger):** VLM emits a structured tool-call payload to the backend Triage Engine.

#### Handoff JSON Schema (Chat VLM $\rightarrow$ Triage Engine)
```json
{
  "session_id": "uuid-v4",
  "image_uri": "s3://bucket/uploads/symptom_001.jpg",
  "normalized_symptoms": ["localized erythema", "pruritus", "mild swelling"],
  "suspected_causes": ["contact dermatitis", "insect bite", "superficial fungal rash"],
  "pain_scale": 3,
  "duration_hours": 18.0,
  "age_group": "adult",
  "allergies": ["none"],
  "pregnant_or_nursing": false,
  "red_flag_symptoms_reported": []
}
```

### Module 3: Isolated Classification & Triage Engine
This service operates independently of the LLM to guarantee deterministic, auditable safety decisions.

#### A. Zero-Shot Visual Symptom Classification (`google/medsiglip-448`)
Computes cosine similarity between the uploaded image embedding and standardized clinical text anchors:
* `superficial_abrasion_cut`
* `thermal_or_chemical_burn`
* `allergic_or_infectious_rash`
* `deep_laceration_active_bleeding`
* `localized_bruising_swelling`
* `purulent_or_infected_wound`

#### B. Tier-1 Hard Red-Flag Override (Immediate `HIGH` Triage)
Before scoring, any trigger below forces `triage_level = "HIGH"`:
* `pain_scale >= 8`
* `age_group == "infant_child"` with fever, burn, or deep wound
* `deep_laceration_active_bleeding` probability $> 0.60$
* Keywords in symptom history: *chest pain, difficulty breathing, facial/tongue swelling, uncontrolled bleeding, fainting, charred skin, spreading red streaks, high fever*.

#### C. Tier-2 Composite Risk Score (`LOW` / `MID` / `HIGH`)
Combines normalized `pain_scale` ($40\%$), `duration_hours` progression factor ($20\%$), `medsiglip` visual severity score ($25\%$), and `age_group` vulnerability weight ($15\%$):
* **Score $< 0.35$ $\rightarrow$ `LOW`:** Minor self-limiting issue suitable for home first aid and mild OTC relief.
* **Score $0.35 \text{--} 0.69$ $\rightarrow$ `MID`:** Moderate issue requiring clinic/doctor evaluation within $12\text{--}24$ hours.
* **Score $\ge 0.70$ (or Tier-1 Trigger) $\rightarrow$ `HIGH`:** Urgent/emergency condition requiring immediate hospital care.

### Module 4: Triage-Gated First-Aid & OTC RAG Engine
* **Knowledge Base Sources:**
  * *First-Aid Protocols:* Red Cross First Aid Guidelines & WHO Basic Emergency Care manuals.
  * *Medication Monographs:* OpenFDA OTC Drug Labels & DailyMed (filtered strictly to standard topical/oral low-risk categories: saline wound wash, plain petrolatum, $1\%$ hydrocortisone cream, oral cetirizine/loratadine, paracetamol/acetaminophen, oral rehydration salts).
* **Triage Gating Policy:**
  * **`HIGH`:** Outputs **only** immediate physical stabilization steps (e.g., direct firm pressure on bleeding, cool running water for $20\text{ mins}$ on burns) + emergency escalation instructions. **OTC medication retrieval is hard-blocked.**
  * **`MID`:** Outputs safe non-pharmacological comfort care (rest, elevation, cold compress, gentle cleansing) + instruction to visit a physician within $24$ hours. **Oral OTC medication retrieval is blocked.**
  * **`LOW`:** Outputs step-by-step home first aid + verified general OTC relief options filtered against user's `allergies`, `age_group`, and `pregnant_or_nursing` flags, alongside explicit *"Seek medical care if..."* escalation triggers.

---

## 5. Tech Stack & Project Directory Structure

* **Backend Framework:** FastAPI (Python 3.11+)
* **Frontend Prototype:** Gradio or Streamlit (supporting image upload, audio recording, and multilingual chat)
* **Vector Database:** Qdrant (local Docker) or FAISS
* **Orchestration:** PydanticAI / LangGraph (for deterministic state transitions between Chat VLM and Triage Engine)

```text
first-aid-companion/
├── mvp.md
├── .env.example                  # API keys (Gemini/HF, Sarvam/Translation, Qdrant)
├── requirements.txt
├── app/
│   ├── main.py                   # FastAPI entrypoint
│   ├── schemas.py                # Pydantic contracts (IntakeJSON, TriageResult, FinalReport)
│   ├── services/
│   │   ├── nlp_gateway.py        # ASR (Whisper/Sarvam) + NMT (IndicTrans2/Mayura)
│   │   ├── chat_vlm.py           # Pre-trained VLM API wrapper + OPQRST prompt state machine
│   │   ├── vision_scorer.py      # Zero-shot MedSigLIP-448 visual symptom classifier
│   │   ├── triage_engine.py      # Deterministic red-flag rules + composite risk scorer
│   │   └── rag_engine.py         # BGE-M3 + FAISS retrieval over Red Cross & OpenFDA docs
│   └── prompts/
│       └── opqrst_system.txt     # Strict VLM intake & JSON handoff instructions
├── knowledge_base/
│   ├── red_cross_first_aid/      # Chunked markdown protocols
│   ├── openfda_otc_monographs/   # Filtered OTC active ingredients & contraindications
│   └── build_index.py            # Embedding & vector index builder script
└── ui/
    └── gradio_app.py             # Multilingual voice + image + chat web interface
```

---

## 6. MVP Implementation Roadmap (API & Pre-Trained Build)

1. **Step 1 — Core Triage & RAG Backend (`triage_engine.py` + `rag_engine.py`):**
   * Index sample Red Cross first-aid protocols and OpenFDA OTC monographs into FAISS.
   * Implement the deterministic red-flag override, composite risk scorer, and triage-gated response formatter.
2. **Step 2 — Zero-Shot Vision Scorer (`vision_scorer.py`):**
   * Wire up `google/medsiglip-448` via Hugging Face Inference API (or local GPU) to return calibrated visual category probabilities.
3. **Step 3 — Conversational VLM Intake (`chat_vlm.py`):**
   * Configure the VLM API with structured JSON tool-calling so it asks $2\text{--}3$ OPQRST clarifying questions and hands off the validated JSON to Step 1 & 2.
4. **Step 4 — Multilingual Voice & Text Wrapper (`nlp_gateway.py`):**
   * Connect `whisper-large-v3-turbo` + `IndicTrans2` (or Sarvam APIs) to support Indian languages end-to-end.
5. **Step 5 — UI & Safety Verification (`gradio_app.py`):**
   * Validate against a $30$-case synthetic clinical test suite ($10$ `LOW`, $10$ `MID`, $10$ `HIGH` red-flag cases) ensuring **$0\%$ under-triage on `HIGH` emergencies** and **$0\%$ medication leakage on `MID`/`HIGH` cases**.

---

## 7. Safety Guardrails & Evaluation Metrics
* **Under-Triage Rate (Target: $0\%$ on Red Flags):** Every test case involving severe pain ($\ge 8/10$), deep bleeding, airway/facial swelling, chest pain, or infant high-risk symptoms must trigger `HIGH`.
* **Medication Gating Integrity (Target: $100\%$):** Automated assertion test verifying that `otc_suggestions` is empty (`[]`) whenever `triage_level != "LOW"`.
* **Disclaimer & Escalation Enforcement:** Every `LOW` and `MID` output automatically appends a clear pharmacist/doctor verification notice and specific worsening-symptom triggers requiring immediate clinic/ER escalation.