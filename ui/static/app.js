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
    chatMessages: [],
    mediaRecorder: null,
    audioChunks: [],
    isRecording: false,
    recordingTarget: "chat",
    activeSection: "intake",
    docFile: null,
    remImageUri: null,
    reminders: [],
    triggeredMinuteKey: "",
  };

  const els = {
    langSelect: document.getElementById("language-select"),
    newSessionBtn: document.getElementById("new-session-btn"),
    navTabs: Array.from(document.querySelectorAll(".nav-tab")),
    sections: {
      intake: document.getElementById("section-intake"),
      assessment: document.getElementById("section-assessment"),
      monitoring: document.getElementById("section-monitoring"),
      voiceChat: document.getElementById("section-voice-chat"),
    },
    alarmBanner: document.getElementById("alarm-banner"),
    alarmBannerText: document.getElementById("alarm-banner-text"),
    dismissAlarmBtn: document.getElementById("dismiss-alarm-btn"),

    // Section 1
    intakeForm: document.getElementById("intake-form"),
    dropzone: document.getElementById("upload-dropzone"),
    imageInput: document.getElementById("image-input"),
    cameraInput: document.getElementById("camera-input"),
    imagePreviewRow: document.getElementById("image-preview-row"),
    imagePreviewThumb: document.getElementById("image-preview-thumb"),
    imagePreviewName: document.getElementById("image-preview-name"),
    removeImageBtn: document.getElementById("remove-image-btn"),
    intakeDescription: document.getElementById("intake-description"),
    intakeRecordBtn: document.getElementById("intake-record-btn"),
    intakeAudioInput: document.getElementById("intake-audio-input"),
    intakeDuration: document.getElementById("intake-duration"),
    intakeDurationUnit: document.getElementById("intake-duration-unit"),
    intakeSeverity: document.getElementById("intake-severity"),
    intakeMedications: document.getElementById("intake-medications"),
    intakeStatus: document.getElementById("intake-status"),
    intakeContinueBtn: document.getElementById("intake-continue-btn"),

    // Section 2
    turnPill: document.getElementById("turn-pill"),
    stepperItems: Array.from(document.querySelectorAll("#intake-stepper .step-item")),
    chatLog: document.getElementById("chat-log"),
    chatForm: document.getElementById("chat-form"),
    chatInput: document.getElementById("chat-input"),
    backToIntakeBtn: document.getElementById("back-to-intake-btn"),
    s2HelpBtn: document.getElementById("s2-help-btn"),
    s2HelpDialog: document.getElementById("s2-help-dialog"),
    s2HelpClose: document.getElementById("s2-help-close"),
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
    demoVideoSection: document.getElementById("demo-video-section"),
    remedyDemoVideo: document.getElementById("remedy-demo-video"),
    remedyDemoSource: document.getElementById("remedy-demo-source"),
    remedyDemoTrack: document.getElementById("remedy-demo-track"),
    otcSection: document.getElementById("otc-section"),
    otcGrid: document.getElementById("otc-grid"),
    escalationList: document.getElementById("escalation-list"),
    disclaimerBox: document.getElementById("disclaimer-box"),
    copySummaryBtn: document.getElementById("copy-summary-btn"),
    printSummaryBtn: document.getElementById("print-summary-btn"),
    gotoMonitoringBtn: document.getElementById("goto-monitoring-btn"),

    // Section 3: Monitoring
    docUploadForm: document.getElementById("doc-upload-form"),
    docTitle: document.getElementById("doc-title"),
    docCategory: document.getElementById("doc-category"),
    docFileInput: document.getElementById("doc-file-input"),
    docCameraInput: document.getElementById("doc-camera-input"),
    docStatus: document.getElementById("doc-status"),
    docsList: document.getElementById("docs-list"),
    docsCountPill: document.getElementById("docs-count-pill"),

    reminderForm: document.getElementById("reminder-form"),
    remMedList: document.getElementById("med-presets-list"),
    remMedName: document.getElementById("rem-med-name"),
    remPresetMap: new Map(),
    remDose: document.getElementById("rem-dose"),
    remTiming: document.getElementById("rem-timing"),
    remFrequency: document.getElementById("rem-frequency"),
    remDescription: document.getElementById("rem-description"),
    remImageInput: document.getElementById("rem-image-input"),
    remImageName: document.getElementById("rem-image-name"),
    remStatus: document.getElementById("rem-status"),
    remindersList: document.getElementById("reminders-list"),
    remindersCountPill: document.getElementById("reminders-count-pill"),

    openVoiceChatBtn: document.getElementById("open-voice-chat-btn"),
    vcBackBtn: document.getElementById("vc-back-btn"),
    vcLangPill: document.getElementById("vc-lang-pill"),
    vcOrb: document.getElementById("vc-orb"),
    vcStateText: document.getElementById("vc-state-text"),
    vcTalkBtn: document.getElementById("vc-talk-btn"),
    vcStopAudioBtn: document.getElementById("vc-stop-audio-btn"),
    vcTurnPill: document.getElementById("vc-turn-pill"),
    vcChatLog: document.getElementById("vc-chat-log"),
    vcReportBox: document.getElementById("vc-report-box"),
    vcTriageBanner: document.getElementById("vc-triage-banner"),
    vcTriageBadge: document.getElementById("vc-triage-badge"),
    vcCategoryTag: document.getElementById("vc-category-tag"),
    vcReportSummary: document.getElementById("vc-report-summary"),
    vcEmergencyCta: document.getElementById("vc-emergency-cta"),
    vcActionsList: document.getElementById("vc-actions-list"),
    vcOtcSection: document.getElementById("vc-otc-section"),
    vcOtcGrid: document.getElementById("vc-otc-grid"),

    srStatus: document.getElementById("sr-status"),
  };

  function t(key) {
    return window.SwasthyaSetuI18n ? window.SwasthyaSetuI18n.t(key) : key;
  }

  function announce(text) {
    els.srStatus.textContent = text;
  }

  function switchSection(name) {
    if (name !== "voiceChat") {
      stopVoiceOutput();
    }
    state.activeSection = name;
    for (const [key, sec] of Object.entries(els.sections)) {
      if (sec) sec.hidden = key !== name;
    }
    const navHighlight = name === "voiceChat" ? "assessment" : name;
    for (const tab of els.navTabs) {
      if (tab.dataset.section === navHighlight) {
        tab.setAttribute("aria-current", "page");
      } else {
        tab.removeAttribute("aria-current");
      }
    }
    if (name === "voiceChat") {
      els.vcLangPill.textContent = els.langSelect.selectedOptions[0]?.textContent || state.language;
      els.vcTurnPill.textContent = els.turnPill.textContent;
      renderChatLog();
    }
    if (name === "monitoring") {
      loadDocuments();
      loadReminders();
    }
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

  function renderChatLog() {
    const targets = [els.chatLog, els.vcChatLog].filter(Boolean);
    for (const container of targets) {
      container.replaceChildren();
      for (const msg of state.chatMessages) {
        const wrapper = document.createElement("div");
        wrapper.className =
          msg.role === "user" ? "chat-msg chat-msg-user" : "chat-msg chat-msg-assistant";

        const label = document.createElement("span");
        label.className = "chat-role";
        label.textContent = msg.role === "user" ? t("s2.chatYou") : t("s2.chatAssistant");

        const body = document.createElement("div");
        body.textContent = msg.text;

        wrapper.appendChild(label);
        wrapper.appendChild(body);
        container.appendChild(wrapper);
      }
      container.scrollTop = container.scrollHeight;
    }
  }

  function appendMessage(role, text) {
    state.chatMessages.push({ role, text });
    renderChatLog();
  }

  function resetReportPanel() {
    state.lastReport = null;
    state.lastTriage = null;
    els.triageStateLabel.textContent = "Narrowing Cause";
    els.reportEmpty.hidden = false;
    els.reportContainer.hidden = true;
    els.otcSection.hidden = true;
    els.emergencyCallCta.hidden = true;
    els.cdsDetails.hidden = true;
    els.scoreGrid.replaceChildren();
    els.rulesList.replaceChildren();
    els.actionsList.replaceChildren();
    if (els.demoVideoSection) {
      els.demoVideoSection.hidden = true;
      els.remedyDemoVideo.pause();
    }
    els.otcGrid.replaceChildren();
    els.escalationList.replaceChildren();
    if (els.vcReportBox) {
      els.vcReportBox.hidden = true;
      els.vcActionsList.replaceChildren();
      els.vcOtcGrid.replaceChildren();
    }
  }

  function clearImage() {
    state.imageUri = null;
    els.imageInput.value = "";
    els.cameraInput.value = "";
    els.imagePreviewRow.hidden = true;
    els.imagePreviewThumb.src = "";
    els.imagePreviewName.textContent = "";
  }

  async function startNewSession() {
    state.language = els.langSelect.value;
    state.turnNumber = 0;
    els.turnPill.textContent = "Turn 0 / 4";
    updateStepper(0, false);
    clearImage();
    resetReportPanel();
    els.intakeDescription.value = "";
    els.intakeDuration.value = "";
    els.intakeSeverity.value = "";
    els.intakeMedications.value = "";
    state.chatMessages = [];
    renderChatLog();
    els.intakeStatus.textContent = t("s1.statusDefault");
    switchSection("intake");

    try {
      const resp = await fetch("/api/v1/session/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ language: state.language }),
      });
      if (!resp.ok) throw new Error("Failed to initialize session.");
      const data = await resp.json();
      state.sessionId = data.session_id;
    } catch {
      els.intakeStatus.textContent = "Could not reach backend session endpoint.";
    }
  }

  async function uploadImageFile(file) {
    if (!file) return;
    els.intakeStatus.textContent = "Uploading symptom photo...";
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
      els.intakeStatus.textContent = t("s1.statusPhotoAttached");
      announce(t("s1.statusPhotoAttached"));
    } catch (err) {
      els.intakeStatus.textContent = err.message;
    }
  }

  async function transcribeAudioBlob(fileOrBlob, filename, targetTextarea, statusEl) {
    statusEl.textContent = "Transcribing voice note...";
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
        targetTextarea.value = targetTextarea.value
          ? `${targetTextarea.value} ${data.transcript}`
          : data.transcript;
        targetTextarea.focus();
      }
      statusEl.textContent = "Voice note transcribed.";
    } catch (err) {
      statusEl.textContent = err.message;
    } finally {
      els.intakeAudioInput.value = "";
      els.audioInput.value = "";
    }
  }

  async function toggleVoiceRecording(btn, targetTextarea, statusEl) {
    if (state.isRecording && state.mediaRecorder) {
      state.mediaRecorder.stop();
      state.isRecording = false;
      els.recordVoiceBtn.setAttribute("aria-pressed", "false");
      btn.setAttribute("aria-pressed", "false");
      const labelSpan = btn.querySelector("span");
      if (labelSpan) {
        labelSpan.textContent = t("s1.recordVoice");
      } else {
        btn.textContent = t("s1.recordVoice");
      }
      return;
    }

    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      statusEl.textContent = "Microphone not supported; use Upload Audio instead.";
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
        await transcribeAudioBlob(blob, "mic-recording.webm", targetTextarea, statusEl);
      });

      recorder.start();
      state.isRecording = true;
      btn.setAttribute("aria-pressed", "true");
      const labelSpan = btn.querySelector("span");
      if (labelSpan) {
        labelSpan.textContent = t("s1.stopVoice");
      } else {
        btn.textContent = t("s1.stopVoice");
      }
      statusEl.textContent = "Recording voice... click Stop Recording when done.";
    } catch {
      statusEl.textContent = "Microphone access denied or unavailable.";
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
      LOW: t("s2.triageLow"),
      MID: t("s2.triageMid"),
      HIGH: t("s2.triageHigh"),
    };
    els.triageBadge.textContent = levelLabels[level] || level;
    const catKey = `cat.${report.visual_category}`;
    const translatedCat = t(catKey);
    const catLabel =
      translatedCat !== catKey
        ? translatedCat
        : report.visual_category.replaceAll("_", " ");
    els.categoryTag.textContent = catLabel;
    els.reportSummary.textContent = report.summary;
    els.emergencyCallCta.hidden = level !== "HIGH";

    renderExplainableCDS(triage);

    els.actionsList.replaceChildren();
    for (const step of report.immediate_actions) {
      const li = document.createElement("li");
      li.textContent = step;
      els.actionsList.appendChild(li);
    }

    if (els.demoVideoSection && report.visual_category) {
      els.demoVideoSection.hidden = false;
      els.remedyDemoSource.src = `/static/demos/${report.visual_category}.mp4`;
      els.remedyDemoTrack.src = `/static/demos/${report.visual_category}.vtt`;
      els.remedyDemoVideo.load();
    }

    els.otcGrid.replaceChildren();
    if (level === "LOW" && Array.isArray(report.otc_suggestions) && report.otc_suggestions.length > 0) {
      els.otcSection.hidden = false;
      for (const otc of report.otc_suggestions) {
        const card = document.createElement("article");
        card.className = "otc-card";

        const title = document.createElement("h4");
        title.textContent = otc.ingredient;

        const useCase = document.createElement("p");
        useCase.textContent = `${t("s2.otcUse")}: ${otc.use_case}`;

        const guidance = document.createElement("p");
        guidance.textContent = `${t("s2.otcGuidance")}: ${otc.guidance}`;

        const contra = document.createElement("p");
        contra.textContent = `${t("s2.otcCaution")}: ${otc.contraindication_notes}`;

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
    renderVoiceChatReport(report, levelLabels, catLabel);
    announce(`Triage assessment complete. Urgency level: ${level}.`);
  }

  function renderVoiceChatReport(report, levelLabels, catLabel) {
    if (!els.vcReportBox) return;
    const level = report.triage_level;
    els.vcReportBox.hidden = false;
    els.vcTriageBanner.className = `triage-banner tier-${level}`;
    els.vcTriageBadge.textContent = levelLabels[level] || level;
    els.vcCategoryTag.textContent = catLabel;
    els.vcReportSummary.textContent = report.summary;
    els.vcEmergencyCta.hidden = level !== "HIGH";

    els.vcActionsList.replaceChildren();
    for (const step of report.immediate_actions) {
      const li = document.createElement("li");
      li.textContent = step;
      els.vcActionsList.appendChild(li);
    }

    els.vcOtcGrid.replaceChildren();
    if (level === "LOW" && Array.isArray(report.otc_suggestions) && report.otc_suggestions.length > 0) {
      els.vcOtcSection.hidden = false;
      for (const otc of report.otc_suggestions) {
        const card = document.createElement("article");
        card.className = "otc-card";
        const title = document.createElement("h4");
        title.textContent = otc.ingredient;
        const guidance = document.createElement("p");
        guidance.textContent = `${t("s2.otcGuidance")}: ${otc.guidance}`;
        card.append(title, guidance);
        els.vcOtcGrid.appendChild(card);
      }
    } else {
      els.vcOtcSection.hidden = true;
    }
  }

  async function sendChatMessage(message) {
    if (state.busy) return;
    if (!state.sessionId) {
      await startNewSession();
    }

    state.busy = true;
    els.sendBtn.disabled = true;
    els.intakeContinueBtn.disabled = true;
    els.formStatus.textContent = "Analyzing and narrowing symptoms...";
    appendMessage("user", message);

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
      if (els.vcTurnPill) els.vcTurnPill.textContent = els.turnPill.textContent;
      updateStepper(Math.min(data.turn_number, 3), data.intake_complete);
      appendMessage("assistant", data.assistant_message);

      if (data.intake_complete && data.final_report) {
        renderReport(data.final_report, data.triage_result);
        els.formStatus.textContent = "Assessment and remedies ready.";
      } else {
        els.formStatus.textContent = "Answer the follow-up above to pinpoint the cause.";
      }
      return data;
    } catch (err) {
      els.formStatus.textContent = err.message;
    } finally {
      state.busy = false;
      els.sendBtn.disabled = false;
      els.intakeContinueBtn.disabled = false;
    }
  }

  async function handleSection1Submit(event) {
    event.preventDefault();
    const desc = els.intakeDescription.value.trim();
    if (!state.imageUri && !desc) {
      els.intakeStatus.textContent = t("s1.statusErrRequired");
      els.intakeDescription.setAttribute("aria-invalid", "true");
      els.intakeDescription.focus();
      return;
    }
    els.intakeDescription.removeAttribute("aria-invalid");

    const parts = [];
    parts.push(desc || "Please inspect the uploaded symptom photo and help identify the issue.");
    const durVal = els.intakeDuration.value.trim();
    if (durVal) {
      parts.push(`Duration: ${durVal} ${els.intakeDurationUnit.value}.`);
    }
    const sevVal = els.intakeSeverity.value;
    if (sevVal) {
      parts.push(`Pain/severity: ${sevVal}/10.`);
    }
    const medsVal = els.intakeMedications.value.trim();
    if (medsVal) {
      parts.push(`Current medications: ${medsVal}.`);
    }

    state.chatMessages = [];
    renderChatLog();
    resetReportPanel();
    switchSection("assessment");
    await sendChatMessage(parts.join(" "));
    els.chatInput.focus();
  }

  async function handleSection2Submit(event) {
    event.preventDefault();
    const message = els.chatInput.value.trim();
    if (!message) {
      els.chatInput.setAttribute("aria-invalid", "true");
      els.formStatus.textContent = "Please enter a reply before sending.";
      els.chatInput.focus();
      return;
    }
    els.chatInput.removeAttribute("aria-invalid");
    els.chatInput.value = "";
    await sendChatMessage(message);
    els.chatInput.focus();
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
      "Tested Home Remedies & First-Aid Steps:",
      ...r.immediate_actions.map((s, i) => `${i + 1}. ${s}`),
      "",
      "Escalation Triggers:",
      ...r.escalation_triggers.map((t) => `- ${t}`),
      "",
      r.disclaimer,
    ];
    try {
      await navigator.clipboard.writeText(lines.join("\n"));
      els.formStatus.textContent = "Clinical summary copied to clipboard.";
    } catch {
      els.formStatus.textContent = "Could not copy automatically; use Print Summary instead.";
    }
  }

  // --- SECTION 3: MONITORING (DOCUMENTS & REMINDERS) ---

  async function loadMedicationPresets() {
    try {
      const resp = await fetch("/api/v1/monitoring/medications/presets");
      if (!resp.ok) return;
      const presets = await resp.json();
      els.remMedList.replaceChildren();
      els.remPresetMap.clear();
      for (const med of presets) {
        els.remPresetMap.set(med.name.toLowerCase(), med.default_dose);
        const opt = document.createElement("option");
        opt.value = med.name;
        opt.label = `${med.name} (${med.default_dose})`;
        els.remMedList.appendChild(opt);
      }
    } catch {
      // Non-fatal
    }
  }

  async function loadDocuments() {
    try {
      const resp = await fetch("/api/v1/monitoring/documents");
      if (!resp.ok) return;
      const docs = await resp.json();
      els.docsCountPill.textContent = `${docs.length} Stored`;
      els.docsList.replaceChildren();

      if (docs.length === 0) {
        const empty = document.createElement("p");
        empty.className = "status-note";
        empty.textContent = t("s3.docsEmpty");
        els.docsList.appendChild(empty);
        return;
      }

      for (const doc of docs) {
        const card = document.createElement("article");
        card.className = "item-card";

        const meta = document.createElement("div");
        meta.className = "item-meta";
        if (doc.content_type.startsWith("image/")) {
          const img = document.createElement("img");
          img.src = doc.file_url;
          img.alt = doc.title;
          img.className = "item-thumb";
          meta.appendChild(img);
        }

        const textWrap = document.createElement("div");
        const title = document.createElement("p");
        title.className = "item-title";
        title.textContent = doc.title;
        const sub = document.createElement("p");
        sub.className = "item-sub";
        sub.textContent = `${doc.category.replaceAll("_", " ")} • ${Math.max(1, Math.round(doc.size_bytes / 1024))} KB`;
        textWrap.append(title, sub);
        meta.appendChild(textWrap);

        const actions = document.createElement("div");
        actions.className = "item-actions";
        const viewLink = document.createElement("a");
        viewLink.href = doc.file_url;
        viewLink.target = "_blank";
        viewLink.rel = "noopener";
        viewLink.className = "btn btn-secondary";
        viewLink.textContent = t("s3.open");

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-secondary";
        delBtn.textContent = t("s3.delete");
        delBtn.addEventListener("click", async () => {
          await fetch(`/api/v1/monitoring/documents/${doc.id}`, { method: "DELETE" });
          loadDocuments();
        });

        actions.append(viewLink, delBtn);
        card.append(meta, actions);
        els.docsList.appendChild(card);
      }
    } catch {
      els.docStatus.textContent = "Could not load stored documents.";
    }
  }

  async function handleDocUpload(event) {
    event.preventDefault();
    const file = state.docFile;
    if (!file) {
      els.docStatus.textContent = "Choose a PDF/image or take a photo first.";
      return;
    }

    const formData = new FormData();
    formData.append("file", file);
    formData.append("title", els.docTitle.value.trim() || file.name);
    formData.append("category", els.docCategory.value);

    els.docStatus.textContent = "Saving medical document...";
    try {
      const resp = await fetch("/api/v1/monitoring/documents", {
        method: "POST",
        body: formData,
      });
      if (!resp.ok) {
        const err = await resp.json().catch(() => ({}));
        throw new Error(err.detail || "Document upload failed.");
      }
      state.docFile = null;
      els.docTitle.value = "";
      els.docFileInput.value = "";
      els.docCameraInput.value = "";
      els.docStatus.textContent = "Document saved to vault.";
      loadDocuments();
    } catch (err) {
      els.docStatus.textContent = err.message;
    }
  }

  function playAlarmChime() {
    try {
      const AudioCtx = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtx) return;
      const ctx = new AudioCtx();
      [0, 0.25].forEach((offset) => {
        const osc = ctx.createOscillator();
        const gain = ctx.createGain();
        osc.type = "sine";
        osc.frequency.value = offset === 0 ? 660 : 880;
        gain.gain.setValueAtTime(0.15, ctx.currentTime + offset);
        gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + offset + 0.2);
        osc.connect(gain);
        gain.connect(ctx.destination);
        osc.start(ctx.currentTime + offset);
        osc.stop(ctx.currentTime + offset + 0.22);
      });
    } catch {
      // AudioContext may require prior user gesture
    }
  }

  function checkDueReminders() {
    const now = new Date();
    const hh = String(now.getHours()).padStart(2, "0");
    const mm = String(now.getMinutes()).padStart(2, "0");
    const currentHHMM = `${hh}:${mm}`;
    if (state.triggeredMinuteKey === currentHHMM) return;

    const due = state.reminders.filter((r) => r.enabled && r.timing === currentHHMM);
    if (due.length > 0) {
      state.triggeredMinuteKey = currentHHMM;
      const summary = due.map((r) => `${r.medication_name} (${r.dose})`).join(", ");
      els.alarmBannerText.textContent = `Medicine Reminder (${currentHHMM}): Time to take ${summary}`;
      els.alarmBanner.hidden = false;
      playAlarmChime();
      announce(`Medicine reminder alarm: ${summary}`);
    }
  }

  async function loadReminders() {
    try {
      const resp = await fetch("/api/v1/monitoring/reminders");
      if (!resp.ok) return;
      const reminders = await resp.json();
      state.reminders = reminders;
      const activeCount = reminders.filter((r) => r.enabled).length;
      els.remindersCountPill.textContent = `${activeCount} Active`;
      els.remindersList.replaceChildren();

      if (reminders.length === 0) {
        const empty = document.createElement("p");
        empty.className = "status-note";
        empty.textContent = t("s3.remEmpty");
        els.remindersList.appendChild(empty);
        return;
      }

      for (const rem of reminders) {
        const card = document.createElement("article");
        card.className = rem.enabled ? "item-card" : "item-card reminder-paused";

        const meta = document.createElement("div");
        meta.className = "item-meta";
        if (rem.image_uri) {
          const base = rem.image_uri.split(/[\\/]/).pop();
          const img = document.createElement("img");
          img.src = `/api/v1/uploads/${encodeURIComponent(base)}`;
          img.alt = rem.medication_name;
          img.className = "item-thumb";
          meta.appendChild(img);
        }

        const textWrap = document.createElement("div");
        const title = document.createElement("p");
        title.className = "item-title";
        title.textContent = `${rem.timing} • ${rem.medication_name} (${rem.dose})`;
        const sub = document.createElement("p");
        sub.className = "item-sub";
        sub.textContent = rem.description
          ? `${rem.frequency} — ${rem.description}`
          : rem.frequency;
        textWrap.append(title, sub);
        meta.appendChild(textWrap);

        const actions = document.createElement("div");
        actions.className = "item-actions";

        const toggleBtn = document.createElement("button");
        toggleBtn.type = "button";
        toggleBtn.className = "btn btn-secondary";
        toggleBtn.textContent = rem.enabled ? t("s3.pause") : t("s3.enable");
        toggleBtn.addEventListener("click", async () => {
          await fetch(`/api/v1/monitoring/reminders/${rem.id}/toggle`, { method: "POST" });
          loadReminders();
        });

        const delBtn = document.createElement("button");
        delBtn.type = "button";
        delBtn.className = "btn btn-secondary";
        delBtn.textContent = t("s3.delete");
        delBtn.addEventListener("click", async () => {
          await fetch(`/api/v1/monitoring/reminders/${rem.id}`, { method: "DELETE" });
          loadReminders();
        });

        actions.append(toggleBtn, delBtn);
        card.append(meta, actions);
        els.remindersList.appendChild(card);
      }
    } catch {
      els.remStatus.textContent = "Could not load reminders.";
    }
  }

  async function handleReminderSubmit(event) {
    event.preventDefault();
    const name = els.remMedName.value.trim();
    const dose = els.remDose.value.trim();
    const timing = els.remTiming.value;
    if (!name || !dose || !timing) {
      els.remStatus.textContent = "Medication name, dose, and alarm time are required.";
      return;
    }

    els.remStatus.textContent = "Saving reminder alarm...";
    try {
      const resp = await fetch("/api/v1/monitoring/reminders", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          medication_name: name,
          dose,
          timing,
          frequency: els.remFrequency.value,
          description: els.remDescription.value.trim(),
          image_uri: state.remImageUri,
        }),
      });
      if (!resp.ok) throw new Error("Failed to save reminder.");
      els.remMedName.value = "";
      els.remDose.value = "";
      els.remDescription.value = "";
      state.remImageUri = null;
      els.remImageInput.value = "";
      els.remImageName.textContent = "";
      els.remStatus.textContent = `Alarm set for ${timing}.`;
      loadReminders();
    } catch (err) {
      els.remStatus.textContent = err.message;
    }
  }

  // --- SECTION 4: LIVE VOICE CHAT ---
  const BCP47_MAP = {
    en: "en-IN",
    hi: "hi-IN",
    "hi-latn": "hi-IN",
    kn: "kn-IN",
    ta: "ta-IN",
    te: "te-IN",
    mr: "mr-IN",
    bn: "bn-IN",
    gu: "gu-IN",
    ml: "ml-IN",
  };

  let activeAudioEl = null;
  let vcRecorder = null;
  let vcChunks = [];
  let vcRecording = false;

  function setVoiceOrbState(mode, textKey) {
    if (!els.vcOrb || !els.vcStateText) return;
    els.vcOrb.className = mode ? `voice-orb state-${mode}` : "voice-orb";
    if (textKey) els.vcStateText.textContent = t(textKey);
  }

  function stopVoiceOutput() {
    if (activeAudioEl) {
      activeAudioEl.pause();
      activeAudioEl = null;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
    }
    if (!vcRecording) {
      setVoiceOrbState("", "vc.ready");
    }
  }

  async function speakText(text, lang) {
    if (!text || !text.trim()) return;
    stopVoiceOutput();
    setVoiceOrbState("speaking", "vc.speaking");

    try {
      const resp = await fetch("/api/v1/nlp/tts", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text, language: lang }),
      });
      if (resp.ok) {
        const data = await resp.json();
        if (data.audio_base64) {
          activeAudioEl = new Audio(`data:audio/wav;base64,${data.audio_base64}`);
          activeAudioEl.onended = () => setVoiceOrbState("", "vc.ready");
          await activeAudioEl.play();
          return;
        }
      }
    } catch {
      // Fallback to browser Web Speech API
    }

    if ("speechSynthesis" in window) {
      const utter = new SpeechSynthesisUtterance(text);
      const targetLocale = BCP47_MAP[lang] || "en-IN";
      utter.lang = targetLocale;
      const voices = window.speechSynthesis.getVoices();
      const matched = voices.find((v) =>
        v.lang.toLowerCase().startsWith(targetLocale.split("-")[0])
      );
      if (matched) utter.voice = matched;
      utter.onend = () => setVoiceOrbState("", "vc.ready");
      utter.onerror = () => setVoiceOrbState("", "vc.ready");
      window.speechSynthesis.speak(utter);
    } else {
      setVoiceOrbState("", "vc.ready");
    }
  }

  async function processLiveVoiceTurn(audioBlob) {
    setVoiceOrbState("", "vc.thinking");
    const formData = new FormData();
    formData.append("file", audioBlob, "live-voice.webm");
    formData.append("language", state.language);

    try {
      const trResp = await fetch("/api/v1/audio/transcribe", {
        method: "POST",
        body: formData,
      });
      if (!trResp.ok) throw new Error("Voice transcription failed.");
      const trData = await trResp.json();
      const spoken = (trData.transcript || "").trim();
      if (!spoken) {
        setVoiceOrbState("", "vc.ready");
        return;
      }

      const turnData = await sendChatMessage(spoken);
      if (turnData) {
        let toSpeak = turnData.assistant_message;
        if (turnData.intake_complete && turnData.final_report) {
          toSpeak = `${turnData.assistant_message} ${turnData.final_report.summary}`;
        }
        await speakText(toSpeak, state.language);
      } else {
        setVoiceOrbState("", "vc.ready");
      }
    } catch (err) {
      if (els.vcStateText) els.vcStateText.textContent = err.message;
      setVoiceOrbState("", null);
    }
  }

  async function toggleLiveVoiceTurn() {
    if (vcRecording && vcRecorder) {
      vcRecorder.stop();
      vcRecording = false;
      els.vcTalkBtn.setAttribute("aria-pressed", "false");
      els.vcTalkBtn.textContent = t("vc.startSpeaking");
      return;
    }

    stopVoiceOutput();
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      els.vcStateText.textContent = "Microphone is not available in this browser.";
      return;
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      vcChunks = [];
      vcRecorder = new MediaRecorder(stream);
      vcRecorder.addEventListener("dataavailable", (e) => {
        if (e.data.size > 0) vcChunks.push(e.data);
      });
      vcRecorder.addEventListener("stop", async () => {
        stream.getTracks().forEach((tr) => tr.stop());
        const blob = new Blob(vcChunks, { type: "audio/webm" });
        await processLiveVoiceTurn(blob);
      });

      vcRecorder.start();
      vcRecording = true;
      els.vcTalkBtn.setAttribute("aria-pressed", "true");
      els.vcTalkBtn.textContent = t("vc.stopSpeaking");
      setVoiceOrbState("listening", "vc.listening");
    } catch {
      els.vcStateText.textContent = "Microphone permission denied or unavailable.";
    }
  }

  // Event bindings
  for (const tab of els.navTabs) {
    tab.addEventListener("click", () => switchSection(tab.dataset.section));
  }
  els.backToIntakeBtn.addEventListener("click", () => switchSection("intake"));
  if (els.s2HelpBtn && els.s2HelpDialog) {
    els.s2HelpBtn.addEventListener("click", () => els.s2HelpDialog.showModal());
  }
  if (els.s2HelpClose && els.s2HelpDialog) {
    els.s2HelpClose.addEventListener("click", () => els.s2HelpDialog.close());
  }
  els.gotoMonitoringBtn.addEventListener("click", () => switchSection("monitoring"));
  if (els.openVoiceChatBtn) {
    els.openVoiceChatBtn.addEventListener("click", () => switchSection("voiceChat"));
  }
  if (els.vcBackBtn) {
    els.vcBackBtn.addEventListener("click", () => switchSection("assessment"));
  }
  if (els.vcTalkBtn) {
    els.vcTalkBtn.addEventListener("click", toggleLiveVoiceTurn);
  }
  if (els.vcStopAudioBtn) {
    els.vcStopAudioBtn.addEventListener("click", stopVoiceOutput);
  }
  els.dismissAlarmBtn.addEventListener("click", () => {
    els.alarmBanner.hidden = true;
  });

  async function translateExistingChat(targetLang) {
    if (state.chatMessages.length === 0) return;
    try {
      const resp = await fetch("/api/v1/nlp/translate", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          texts: state.chatMessages.map((m) => m.text),
          target_language: targetLang,
        }),
      });
      if (!resp.ok) return;
      const data = await resp.json();
      if (Array.isArray(data.translations)) {
        state.chatMessages = state.chatMessages.map((m, idx) => ({
          role: m.role,
          text: data.translations[idx] || m.text,
        }));
        renderChatLog();
      }
    } catch {
      // Keep existing messages on network failure
    }
  }

  els.langSelect.addEventListener("change", async () => {
    state.language = els.langSelect.value;
    if (window.SwasthyaSetuI18n) {
      window.SwasthyaSetuI18n.apply(state.language);
    }
    renderChatLog();
    if (state.activeSection === "voiceChat") {
      els.vcLangPill.textContent = els.langSelect.selectedOptions[0]?.textContent || state.language;
    }
    if (state.lastReport) {
      renderReport(state.lastReport, state.lastTriage);
    }
    loadDocuments();
    loadReminders();
    await translateExistingChat(state.language);
  });
  els.newSessionBtn.addEventListener("click", startNewSession);
  els.removeImageBtn.addEventListener("click", clearImage);

  els.imageInput.addEventListener("change", (e) => uploadImageFile(e.target.files?.[0]));
  els.cameraInput.addEventListener("change", (e) => uploadImageFile(e.target.files?.[0]));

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
    uploadImageFile(e.dataTransfer?.files?.[0]);
  });

  els.intakeRecordBtn.addEventListener("click", () =>
    toggleVoiceRecording(els.intakeRecordBtn, els.intakeDescription, els.intakeStatus)
  );
  els.intakeAudioInput.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) transcribeAudioBlob(file, file.name, els.intakeDescription, els.intakeStatus);
  });

  els.recordVoiceBtn.addEventListener("click", () =>
    toggleVoiceRecording(els.recordVoiceBtn, els.chatInput, els.formStatus)
  );
  els.audioInput.addEventListener("change", (e) => {
    const file = e.target.files?.[0];
    if (file) transcribeAudioBlob(file, file.name, els.chatInput, els.formStatus);
  });

  els.intakeForm.addEventListener("submit", handleSection1Submit);
  els.chatForm.addEventListener("submit", handleSection2Submit);
  els.chatInput.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) {
      e.preventDefault();
      els.chatForm.requestSubmit();
    }
  });

  els.copySummaryBtn.addEventListener("click", copyClinicalSummary);
  els.printSummaryBtn.addEventListener("click", () => window.print());

  // Monitoring listeners
  els.docFileInput.addEventListener("change", (e) => {
    state.docFile = e.target.files?.[0] || null;
    if (state.docFile) els.docStatus.textContent = `Selected: ${state.docFile.name}`;
  });
  els.docCameraInput.addEventListener("change", (e) => {
    state.docFile = e.target.files?.[0] || null;
    if (state.docFile) els.docStatus.textContent = `Captured photo: ${state.docFile.name}`;
  });
  els.docUploadForm.addEventListener("submit", handleDocUpload);

  els.remMedName.addEventListener("input", () => {
    const matchedDose = els.remPresetMap.get(els.remMedName.value.trim().toLowerCase());
    if (matchedDose) {
      els.remDose.value = matchedDose;
    }
  });

  els.remImageInput.addEventListener("change", async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const formData = new FormData();
    formData.append("file", file);
    els.remImageName.textContent = "Uploading photo...";
    try {
      const resp = await fetch("/api/v1/upload/image", { method: "POST", body: formData });
      if (!resp.ok) throw new Error("Upload failed.");
      const data = await resp.json();
      state.remImageUri = data.image_uri;
      els.remImageName.textContent = file.name;
    } catch {
      els.remImageName.textContent = "Photo upload failed.";
    }
  });

  els.reminderForm.addEventListener("submit", handleReminderSubmit);

  if (window.SwasthyaSetuI18n) {
    window.SwasthyaSetuI18n.apply(els.langSelect.value);
  }
  loadMedicationPresets();
  loadReminders();
  setInterval(checkDueReminders, 20000);
  startNewSession();
})();
