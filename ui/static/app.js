(() => {
  "use strict";

  const state = {
    sessionId: null,
    language: "en",
    imageUri: null,
    turnNumber: 0,
    busy: false,
    lastReport: null,
    lastTriage: null,
    mediaRecorder: null,
    audioChunks: [],
    isRecording: false,
  };

  const els = {
    engineStatusPill: document.getElementById("engine-status-pill"),
    langSelect: document.getElementById("language-select"),
    newSessionBtn: document.getElementById("new-session-btn"),
    turnPill: document.getElementById("turn-pill"),
    stepperItems: Array.from(document.querySelectorAll("#intake-stepper .step-item")),
    dropzone: document.getElementById("upload-dropzone"),
    imageInput: document.getElementById("image-input"),
    imagePreviewRow: document.getElementById("image-preview-row"),
    imagePreviewThumb: document.getElementById("image-preview-thumb"),
    imagePreviewName: document.getElementById("image-preview-name"),
    removeImageBtn: document.getElementById("remove-image-btn"),
    chatLog: document.getElementById("chat-log"),
    quickChips: document.getElementById("quick-chips"),
    chipButtons: Array.from(document.querySelectorAll(".symptom-chip")),
    chatForm: document.getElementById("chat-form"),
    chatInput: document.getElementById("chat-input"),
    recordVoiceBtn: document.getElementById("record-voice-btn"),
    audioInput: document.getElementById("audio-input"),
    sendBtn: document.getElementById("send-btn"),
    formStatus: document.getElementById("form-status"),
    triageStateLabel: document.getElementById("triage-state-label"),
    reportEmpty: document.getElementById("report-empty"),
    reportContainer: document.getElementById("report-container"),
    triageBanner: document.getElementById("triage-banner"),
    triageBadge: document.getElementById("triage-badge"),
    categoryTag: document.getElementById("category-tag"),
    reportSummary: document.getElementById("report-summary"),
    emergencyCallCta: document.getElementById("emergency-call-cta"),
    cdsDetails: document.getElementById("cds-details"),
    scoreGrid: document.getElementById("score-grid"),
    rulesList: document.getElementById("rules-list"),
    actionsList: document.getElementById("actions-list"),
    otcSection: document.getElementById("otc-section"),
    otcGrid: document.getElementById("otc-grid"),
    escalationList: document.getElementById("escalation-list"),
    disclaimerBox: document.getElementById("disclaimer-box"),
    copySummaryBtn: document.getElementById("copy-summary-btn"),
    printSummaryBtn: document.getElementById("print-summary-btn"),
    srStatus: document.getElementById("sr-status"),
  };

  function announce(text) {
    els.srStatus.textContent = text;
  }

  function setStatus(text) {
    els.formStatus.textContent = text;
  }

  function updateStepper(activeIndex, allDone = false) {
    els.stepperItems.forEach((item, idx) => {
      item.classList.remove("step-active", "step-done");
      item.removeAttribute("aria-current");
      if (allDone || idx < activeIndex) {
        item.classList.add("step-done");
      } else if (idx === activeIndex) {
        item.classList.add("step-active");
        item.setAttribute("aria-current", "step");
      }
    });
  }

  function appendMessage(role, text) {
    const wrapper = document.createElement("div");
    wrapper.className =
      role === "user" ? "chat-msg chat-msg-user" : "chat-msg chat-msg-assistant";

    const label = document.createElement("span");
    label.className = "chat-role";
    label.textContent = role === "user" ? "You" : "Intake Assistant";

    const body = document.createElement("div");
    body.textContent = text;

    wrapper.appendChild(label);
    wrapper.appendChild(body);
    els.chatLog.appendChild(wrapper);
    els.chatLog.scrollTop = els.chatLog.scrollHeight;
  }

  function resetReportPanel() {
    state.lastReport = null;
    state.lastTriage = null;
    els.triageStateLabel.textContent = "Awaiting Intake";
    els.reportEmpty.hidden = false;
    els.reportContainer.hidden = true;
    els.otcSection.hidden = true;
    els.emergencyCallCta.hidden = true;
    els.cdsDetails.hidden = true;
    els.scoreGrid.replaceChildren();
    els.rulesList.replaceChildren();
    els.actionsList.replaceChildren();
    els.otcGrid.replaceChildren();
    els.escalationList.replaceChildren();
  }

  function clearImage() {
    state.imageUri = null;
    els.imageInput.value = "";
    els.imagePreviewRow.hidden = true;
    els.imagePreviewThumb.src = "";
    els.imagePreviewName.textContent = "";
  }

  async function startNewSession() {
    state.language = els.langSelect.value;
    state.turnNumber = 0;
    els.turnPill.textContent = "Turn 0 / 4";
    els.quickChips.hidden = false;
    updateStepper(0, false);
    clearImage();
    resetReportPanel();

    els.chatLog.replaceChildren();
    appendMessage(
      "assistant",
      "Describe your symptom (for example: burn, cut, rash, swelling, or wound) and optionally attach a photo. I will ask a few short questions before running the triage check."
    );

    try {
      const resp = await fetch("/api/v1/session/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: state.language }),
      });
      if (!resp.ok) throw new Error("Failed to initialize session.");
      const data = await resp.json();
      state.sessionId = data.session_id;
      setStatus("Ready for intake.");
    } catch {
      setStatus("Could not reach backend session endpoint.");
    }
  }

  async function uploadImageFile(file) {
    if (!file) return;
    setStatus("Uploading symptom image...");
    const formData = new FormData();
    formData.append("file", file);

    try {
      const resp = await fetch("/api/v1/upload/image", {
        method: "POST",
        body: formData,
      });
      if (!resp.ok) {
        const errData = await resp.json().catch(() => ({}));
        throw new Error(errData.detail || "Image upload rejected.");
      }
      const data = await resp.json();
      state.imageUri = data.image_uri;
      els.imagePreviewThumb.src = URL.createObjectURL(file);
      els.imagePreviewName.textContent = file.name;
      els.imagePreviewRow.hidden = false;
      setStatus("Symptom photo attached.");
      announce("Symptom photo attached.");
    } catch (err) {
      setStatus(err.message);
    }
  }

  async function transcribeAudioBlob(fileOrBlob, filename = "voice-note.webm") {
    setStatus("Transcribing voice note...");
    const formData = new FormData();
    formData.append("file", fileOrBlob, filename);
    formData.append("language", state.language);

    try {
      const resp = await fetch("/api/v1/audio/transcribe", {
        method: "POST",
        body: formData,
      });
      if (!resp.ok) throw new Error("Audio transcription failed.");
      const data = await resp.json();
      if (data.transcript) {
        els.chatInput.value = els.chatInput.value
          ? `${els.chatInput.value} ${data.transcript}`
          : data.transcript;
        els.chatInput.focus();
      }
      setStatus("Voice note transcribed into input box.");
    } catch (err) {
      setStatus(err.message);
    } finally {
      els.audioInput.value = "";
    }
  }

  async function toggleVoiceRecording() {
    if (state.isRecording && state.mediaRecorder) {
      state.mediaRecorder.stop();
      state.isRecording = false;
      els.recordVoiceBtn.setAttribute("aria-pressed", "false");
      els.recordVoiceBtn.textContent = "Record Voice";
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      setStatus("Microphone recording is not supported in this browser; use Upload Audio instead.");
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      state.audioChunks = [];
      const recorder = new MediaRecorder(stream);
      state.mediaRecorder = recorder;

      recorder.addEventListener("dataavailable", (e) => {
        if (e.data.size > 0) state.audioChunks.push(e.data);
      });

      recorder.addEventListener("stop", async () => {
        stream.getTracks().forEach((t) => t.stop());
        const blob = new Blob(state.audioChunks, { type: "audio/webm" });
        await transcribeAudioBlob(blob, "mic-recording.webm");
      });

      recorder.start();
      state.isRecording = true;
      els.recordVoiceBtn.setAttribute("aria-pressed", "true");
      els.recordVoiceBtn.textContent = "Stop Recording";
      setStatus("Recording voice... click Stop Recording when done.");
    } catch {
      setStatus("Microphone access denied or unavailable.");
    }
  }

  function renderExplainableCDS(triage) {
    els.scoreGrid.replaceChildren();
    els.rulesList.replaceChildren();
    if (!triage) {
      els.cdsDetails.hidden = true;
      return;
    }

    els.cdsDetails.hidden = false;
    const sb = triage.score_breakdown;
    const cells = [
      ["Pain Weight (40%)", `${Math.round(sb.pain_component * 100)}%`],
      ["Duration Weight (20%)", `${Math.round(sb.duration_component * 100)}%`],
      ["Visual Severity (25%)", `${Math.round(sb.visual_component * 100)}%`],
      ["Composite Score", sb.composite_score.toFixed(2)],
    ];
    for (const [label, value] of cells) {
      const div = document.createElement("div");
      div.className = "score-cell";
      const strong = document.createElement("strong");
      strong.textContent = value;
      div.append(label, strong);
      els.scoreGrid.appendChild(div);
    }

    for (const rule of triage.triggered_rules) {
      const li = document.createElement("li");
      li.textContent = rule;
      els.rulesList.appendChild(li);
    }
  }

  function renderReport(report, triage) {
    state.lastReport = report;
    state.lastTriage = triage;

    const level = report.triage_level;
    els.reportEmpty.hidden = true;
    els.reportContainer.hidden = false;
    els.triageStateLabel.textContent = `Triage: ${level}`;
    updateStepper(3, true);

    els.triageBanner.className = `triage-banner tier-${level}`;
    const levelLabels = {
      LOW: "LOW URGENCY — Self-Care at Home",
      MID: "MODERATE URGENCY — Clinic Visit Within 24 Hours",
      HIGH: "HIGH URGENCY — Immediate Emergency Care",
    };
    els.triageBadge.textContent = levelLabels[level] || level;
    els.categoryTag.textContent = report.visual_category.replaceAll("_", " ");
    els.reportSummary.textContent = report.summary;
    els.emergencyCallCta.hidden = level !== "HIGH";

    renderExplainableCDS(triage);

    els.actionsList.replaceChildren();
    for (const step of report.immediate_actions) {
      const li = document.createElement("li");
      li.textContent = step;
      els.actionsList.appendChild(li);
    }

    // Strict UI enforcement: OTC suggestions only shown for LOW triage
    els.otcGrid.replaceChildren();
    if (level === "LOW" && Array.isArray(report.otc_suggestions) && report.otc_suggestions.length > 0) {
      els.otcSection.hidden = false;
      for (const otc of report.otc_suggestions) {
        const card = document.createElement("article");
        card.className = "otc-card";

        const title = document.createElement("h4");
        title.textContent = otc.ingredient;

        const useCase = document.createElement("p");
        useCase.textContent = `Use: ${otc.use_case}`;

        const guidance = document.createElement("p");
        guidance.textContent = `Guidance: ${otc.guidance}`;

        const contra = document.createElement("p");
        contra.textContent = `Caution: ${otc.contraindication_notes}`;

        card.append(title, useCase, guidance, contra);
        els.otcGrid.appendChild(card);
      }
    } else {
      els.otcSection.hidden = true;
    }

    els.escalationList.replaceChildren();
    for (const trigger of report.escalation_triggers) {
      const li = document.createElement("li");
      li.textContent = trigger;
      els.escalationList.appendChild(li);
    }

    els.disclaimerBox.textContent = report.disclaimer;
    announce(`Triage assessment complete. Urgency level: ${level}.`);
  }

  async function copyClinicalSummary() {
    if (!state.lastReport) return;
    const r = state.lastReport;
    const lines = [
      `SwasthyaSetu Clinical Summary (${new Date().toLocaleString()})`,
      `Triage Level: ${r.triage_level}`,
      `Visual Category: ${r.visual_category}`,
      `Summary: ${r.summary}`,
      "",
      "Immediate First-Aid Steps:",
      ...r.immediate_actions.map((s, i) => `${i + 1}. ${s}`),
      "",
      "Escalation Triggers:",
      ...r.escalation_triggers.map((t) => `- ${t}`),
      "",
      r.disclaimer,
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      setStatus("Clinical summary copied to clipboard.");
      announce("Clinical summary copied to clipboard.");
    } catch {
      setStatus("Could not copy automatically; use Print Summary instead.");
    }
  }

  async function handleChatSubmit(event) {
    event.preventDefault();
    if (state.busy) return;

    const message = els.chatInput.value.trim();
    if (!message) {
      els.chatInput.setAttribute("aria-invalid", "true");
      setStatus("Please enter a symptom description or answer before sending.");
      els.chatInput.focus();
      return;
    }
    els.chatInput.removeAttribute("aria-invalid");

    if (!state.sessionId) {
      await startNewSession();
    }

    state.busy = true;
    els.sendBtn.disabled = true;
    els.quickChips.hidden = true;
    setStatus("Processing clinical intake...");
    appendMessage("user", message);
    els.chatInput.value = "";

    try {
      const resp = await fetch("/api/v1/chat/turn", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          session_id: state.sessionId,
          message,
          language: state.language,
          image_uri: state.imageUri,
        }),
      });
      if (!resp.ok) throw new Error("Failed to process intake turn.");
      const data = await resp.json();

      state.turnNumber = data.turn_number;
      els.turnPill.textContent = `Turn ${data.turn_number} / 4`;
      updateStepper(Math.min(data.turn_number, 3), data.intake_complete);
      appendMessage("assistant", data.assistant_message);

      if (data.intake_complete && data.final_report) {
        renderReport(data.final_report, data.triage_result);
        setStatus("Triage assessment complete.");
      } else {
        setStatus("Please answer the follow-up question above.");
      }
    } catch (err) {
      setStatus(err.message);
    } finally {
      state.busy = false;
      els.sendBtn.disabled = false;
      els.chatInput.focus();
    }
  }

  // Event bindings
  els.langSelect.addEventListener("change", () => {
    state.language = els.langSelect.value;
    setStatus(`Language switched to ${els.langSelect.selectedOptions[0].textContent}.`);
  });

  els.newSessionBtn.addEventListener("click", startNewSession);
  els.removeImageBtn.addEventListener("click", clearImage);
  els.recordVoiceBtn.addEventListener("click", toggleVoiceRecording);
  els.copySummaryBtn.addEventListener("click", copyClinicalSummary);
  els.printSummaryBtn.addEventListener("click", () => window.print());

  for (const chip of els.chipButtons) {
    chip.addEventListener("click", () => {
      els.chatInput.value = chip.dataset.prompt || "";
      els.chatInput.focus();
      setStatus("Symptom starter added — you can edit or press Send.");
    });
  }

  els.imageInput.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) uploadImageFile(file);
  });

  els.audioInput.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) transcribeAudioBlob(file, file.name);
  });

  els.dropzone.addEventListener("dragover", (e) => {
    e.preventDefault();
    els.dropzone.classList.add("drag-active");
  });
  els.dropzone.addEventListener("dragleave", () => {
    els.dropzone.classList.remove("drag-active");
  });
  els.dropzone.addEventListener("drop", (e) => {
    e.preventDefault();
    els.dropzone.classList.remove("drag-active");
    const file = e.dataTransfer?.files?.[0];
    if (file) uploadImageFile(file);
  });

  els.chatInput.addEventListener("input", () => {
    if (els.chatInput.value.trim()) {
      els.chatInput.removeAttribute("aria-invalid");
    }
  });

  // IME-safe Enter to submit (Shift+Enter for newline)
  els.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      els.chatForm.requestSubmit();
    }
  });

  els.chatForm.addEventListener("submit", handleChatSubmit);

  async function refreshEngineStatus() {
    try {
      const resp = await fetch("/health");
      if (!resp.ok) return;
      const data = await resp.json();
      const eng = data.engines || {};
      const active = [];
      if (eng.gemini_vlm) active.push("VLM");
      if (eng.medsiglip_vision) active.push("Vision");
      if (eng.sarvam_nlp) active.push("NLP");
      els.engineStatusPill.textContent =
        active.length > 0 ? `Live: ${active.join(" + ")}` : "Offline Fallback Mode";
    } catch {
      els.engineStatusPill.textContent = "Backend Unreachable";
    }
  }

  refreshEngineStatus();
  startNewSession();
})();
