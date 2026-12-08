# SwasthyaSetu — 50-Checkpoint Development Roadmap

Each checkpoint represents a focused, testable unit of work followed by an atomic Git commit.

---

## Phase 1: Foundation & Data Contracts (01–07)
- [x] **CP 01:** Add 50-checkpoint development roadmap (`CHECKPOINTS.md`) and `.gitignore`.
- [x] **CP 02:** Add `.env.example` and `requirements.txt`, and initialize Python `.venv`.
- [x] **CP 03:** Scaffold project directory layout (`app/`, `knowledge_base/`, `ui/`, `tests/`).
- [x] **CP 04:** Implement core enums and clinical intake Pydantic contracts in `app/schemas.py`.
- [x] **CP 05:** Implement triage, RAG, and report Pydantic contracts in `app/schemas.py`.
- [x] **CP 06:** Add environment-driven settings in `app/config.py`.
- [x] **CP 07:** Add schema validation and boundary unit tests in `tests/test_schemas.py`.

## Phase 2: Isolated Classification & Deterministic Triage Engine (08–15)
- [ ] **CP 08:** Implement Tier-1 hard red-flag rule engine in `app/services/triage_engine.py`.
- [ ] **CP 09:** Implement Tier-2 composite risk score calculator in `app/services/triage_engine.py`.
- [ ] **CP 10:** Add `evaluate_triage()` orchestrator with auditable rule & score breakdown.
- [ ] **CP 11:** Add unit tests for red-flag overrides and score boundaries in `tests/test_triage_engine.py`.
- [ ] **CP 12:** Implement `google/medsiglip-448` zero-shot visual symptom scorer in `app/services/vision_scorer.py`.
- [ ] **CP 13:** Add deterministic offline fallback scorer in `app/services/vision_scorer.py`.
- [ ] **CP 14:** Add vision scorer unit tests in `tests/test_vision_scorer.py`.
- [ ] **CP 15:** Integrate `vision_scorer` + `triage_engine` into `assess_case()` with tests.

## Phase 3: Triage-Gated First-Aid & OTC RAG Engine (16–23)
- [ ] **CP 16:** Author Red Cross / WHO-aligned first-aid protocols in `knowledge_base/red_cross_first_aid/`.
- [ ] **CP 17:** Author OpenFDA / DailyMed-aligned OTC monographs in `knowledge_base/openfda_otc_monographs/`.
- [ ] **CP 18:** Implement document chunker and index builder in `knowledge_base/build_index.py`.
- [ ] **CP 19:** Implement `rag_engine.py` retrieval layer with metadata filtering.
- [ ] **CP 20:** Implement strict triage-gating policy (`HIGH`, `MID`, `LOW`) in `app/services/rag_engine.py`.
- [ ] **CP 21:** Enforce mandatory escalation triggers and verification disclaimers on all outputs.
- [ ] **CP 22:** Add medication-gating and contraindication tests in `tests/test_rag_engine.py`.
- [ ] **CP 23:** Build local knowledge index and run end-to-end RAG retrieval smoke test.

## Phase 4: Interactive Chat VLM & Multilingual NLP Gateway (24–31)
- [ ] **CP 24:** Author strict OPQRST system prompt in `app/prompts/opqrst_system.txt`.
- [ ] **CP 25:** Implement 2–4 turn OPQRST state machine and JSON handoff parser in `app/services/chat_vlm.py`.
- [ ] **CP 26:** Wire Gemini 2.5 Flash / MedGemma API client with offline test stub in `app/services/chat_vlm.py`.
- [ ] **CP 27:** Add VLM turn progression and safety boundary tests in `tests/test_chat_vlm.py`.
- [ ] **CP 28:** Create bilingual regional medical term preservation glossary in `app/services/medical_glossary.py`.
- [ ] **CP 29:** Implement Multilingual NLP Gateway (ASR, NMT, optional TTS) in `app/services/nlp_gateway.py`.
- [ ] **CP 30:** Add glossary preservation and language tests in `tests/test_nlp_gateway.py`.
- [ ] **CP 31:** Implement multilingual response synthesis formatter for `FinalReport`.

## Phase 5: FastAPI Backend & Deterministic Orchestration (32–36)
- [ ] **CP 32:** Implement session store and end-to-end orchestrator in `app/services/orchestrator.py`.
- [ ] **CP 33:** Implement FastAPI endpoints (`/health`, `/session/start`, `/chat/turn`, `/triage/assess`, `/audio/transcribe`) in `app/main.py`.
- [ ] **CP 34:** Add image upload validation and structured error handlers in `app/main.py`.
- [ ] **CP 35:** Configure static asset serving for the custom UI and `Logo_SwasthyaSetu.png`.
- [ ] **CP 36:** Add FastAPI integration tests in `tests/test_api.py`.

## Phase 6: Anti-Vibe-Coded Clinical UI (37–45)
- [ ] **CP 37:** Design clinical design tokens and layout CSS in `ui/static/styles.css`.
- [ ] **CP 38:** Build semantic HTML shell with header, language selector, and disclaimer bar in `ui/static/index.html`.
- [ ] **CP 39:** Build Left Pane: Multimodal Intake Panel (image dropzone, voice control, OPQRST chat).
- [ ] **CP 40:** Build Right Pane: Live Clinical Triage & Action Plan Panel.
- [ ] **CP 41:** Implement Triage-Gated OTC Card & Escalation Triggers (`LOW` only) in Right Pane.
- [ ] **CP 42:** Implement client-side state and API integration in `ui/static/app.js`.
- [ ] **CP 43:** Add accessibility, ARIA live regions, and keyboard navigation polish.
- [ ] **CP 44:** Add optional Gradio demo wrapper in `ui/gradio_app.py`.
- [ ] **CP 45:** Serve and visually verify the live UI in a browser.

## Phase 7: 30-Case Clinical Safety Suite & Final Polish (46–50)
- [ ] **CP 46:** Create 30-case synthetic clinical test dataset (`tests/fixtures/clinical_cases_30.json`).
- [ ] **CP 47:** Implement automated safety suite in `tests/test_safety_suite.py` (0% under-triage, 100% OTC gating).
- [ ] **CP 48:** Run full `pytest` suite and resolve any edge cases or warnings.
- [ ] **CP 49:** Update `README.md` with setup, architecture, and safety verification docs.
- [ ] **CP 50:** Final audit, mark all checkpoints complete, and push to `origin/main`.
