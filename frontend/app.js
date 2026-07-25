const camera = document.getElementById("camera");
const preview = document.getElementById("preview");
const previewPlaceholder = document.getElementById("preview-placeholder");
const fileInput = document.getElementById("file-input");
const cameraInput = document.getElementById("camera-input");
const takePhotoBtn = document.getElementById("take-photo-btn");
const captureBtn = document.getElementById("capture-btn");
const cameraHint = document.getElementById("camera-hint");
const snapBtn = document.getElementById("snap-btn");
const retakeBtn = document.getElementById("retake-btn");
const cropSection = document.getElementById("crop-section");
const cropImage = document.getElementById("crop-image");
const cropBtn = document.getElementById("crop-btn");
const skipCropBtn = document.getElementById("skip-crop-btn");
const cropRetakeBtn = document.getElementById("crop-retake-btn");
const reviewSection = document.getElementById("review-section");
const analyzeStatus = document.getElementById("analyze-status");
const itemForm = document.getElementById("item-form");
const submitBtn = document.getElementById("submit-btn");
const successSection = document.getElementById("success-section");
const successMessage = document.getElementById("success-message");
const anotherBtn = document.getElementById("another-btn");
const statusBar = document.getElementById("status-bar");
const testBtn = document.getElementById("test-btn");
const testResults = document.getElementById("test-results");
const parentSelect = document.getElementById("parent-id");
const quickAddToggle = document.getElementById("quick-add-toggle");
const quickAddPanel = document.getElementById("quick-add-panel");
const quickAddFilters = document.getElementById("quick-add-filters");
const quickAddGrid = document.getElementById("quick-add-grid");
const quickAddStatus = document.getElementById("quick-add-status");
const quickParentSelect = document.getElementById("quick-parent-id");
const textDescription = document.getElementById("text-description");
const textAnalyzeBtn = document.getElementById("text-analyze-btn");
const textAnalyzeStatus = document.getElementById("text-analyze-status");

let standardCatalog = { categories: [], items: [] };
let quickAddCategory = "all";

function escapeHtml(value) {
  return String(value).replace(
    /[&<>"']/g,
    (char) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[char]
  );
}

function formatError(detail) {
  if (!detail) return "Request failed";
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) {
    return detail.map((entry) => entry.msg || JSON.stringify(entry)).join("; ");
  }
  return String(detail);
}

let stream = null;
let currentBlob = null;
let cropper = null;
let previewObjectUrl = null;
let cropObjectUrl = null;

const canUseLiveCamera =
  window.isSecureContext &&
  typeof navigator.mediaDevices?.getUserMedia === "function";

function setupCaptureUi() {
  if (canUseLiveCamera) {
    captureBtn.hidden = false;
    return;
  }

  cameraHint.hidden = false;
  captureBtn.hidden = true;
}

function showCaptureActions() {
  takePhotoBtn.hidden = false;
  fileInput.closest("label").hidden = false;
  captureBtn.hidden = !canUseLiveCamera;
  snapBtn.hidden = true;
  retakeBtn.hidden = true;
}

async function loadHealth() {
  try {
    const res = await fetch("/api/health");
    const data = await res.json();
    renderStatusBar(data);
  } catch {
    statusBar.hidden = false;
    statusBar.className = "status-bar warn";
    statusBar.textContent = "Cannot reach the server";
  }
}

function renderStatusBar(data) {
  const issues = [];

  if (!data.ollama?.ok) {
    issues.push(`Ollama: ${data.ollama?.message || "not ready"}`);
  }
  if (!data.homebox?.ok) {
    issues.push(`Homebox: ${data.homebox?.message || "not configured"}`);
  }

  statusBar.hidden = false;
  if (issues.length === 0) {
    statusBar.className = "status-bar ok";
    statusBar.textContent = `Ready — ${data.ollama.model} + Homebox connected`;
  } else {
    statusBar.className = "status-bar warn";
    statusBar.textContent = issues.join(" · ");
  }
}

function renderTestResults(data) {
  testResults.hidden = false;

  const rows = [
    {
      label: "Ollama",
      ok: data.ollama?.ok,
      detail: `${data.ollama?.message || "Unknown"} (${data.ollama?.latency_ms ?? "?"} ms)`,
    },
    {
      label: "Homebox",
      ok: data.homebox?.ok,
      detail: `${data.homebox?.message || "Unknown"} (${data.homebox?.latency_ms ?? "?"} ms)`,
    },
  ];

  testResults.innerHTML = `
    <h2>Connection test ${data.ok ? "passed" : "failed"}</h2>
    <ul>
      ${rows
        .map(
          (row) => `
        <li class="${row.ok ? "ok" : "fail"}">
          <div class="label">${row.ok ? "✓" : "✗"} ${row.label}</div>
          <div class="detail">${row.detail}</div>
        </li>
      `
        )
        .join("")}
    </ul>
  `;

  renderStatusBar({
    ollama: { ok: data.ollama?.ok, model: data.ollama?.model, message: data.ollama?.message },
    homebox: { ok: data.homebox?.ok, message: data.homebox?.message },
  });
}

async function runConnectionTest() {
  testBtn.disabled = true;
  testBtn.textContent = "Testing…";
  testResults.hidden = false;
  testResults.innerHTML = "<p class='hint'>Testing Ollama model and Homebox… this may take up to a minute.</p>";

  try {
    const res = await fetch("/api/test-connections", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Test failed");
    renderTestResults(data);
  } catch (err) {
    testResults.innerHTML = `<p class="hint">Test failed: ${err.message}</p>`;
  } finally {
    testBtn.disabled = false;
    testBtn.textContent = "Test connections";
  }
}

async function loadLocations() {
  try {
    const res = await fetch("/api/locations");
    if (!res.ok) return;
    const data = await res.json();
    for (const loc of data.locations || []) {
      for (const select of [parentSelect, quickParentSelect].filter(Boolean)) {
        const option = document.createElement("option");
        option.value = loc.id;
        option.textContent = loc.name;
        select.append(option);
      }
    }
  } catch {
    // Locations are optional; form still works without them.
  }
}

function renderQuickAddFilters() {
  const chips = [
    { id: "all", label: "All" },
    ...(standardCatalog.categories || []),
  ];

  quickAddFilters.innerHTML = chips
    .map(
      (chip) => `
      <button
        type="button"
        class="chip${quickAddCategory === chip.id ? " active" : ""}"
        data-category="${chip.id}"
      >
        ${chip.label}
      </button>
    `
    )
    .join("");

  for (const button of quickAddFilters.querySelectorAll("button[data-category]")) {
    button.addEventListener("click", () => {
      quickAddCategory = button.dataset.category || "all";
      renderQuickAddFilters();
      renderQuickAddItems();
    });
  }
}

function renderQuickAddOptions(item) {
  const options = item.options || [];
  if (options.length === 0) return "";

  const fields = options
    .map((option) => {
      const blank = option.required
        ? ""
        : `<option value=""${option.default ? "" : " selected"}>—</option>`;
      const values = option.values
        .map(
          (value) =>
            `<option value="${escapeHtml(value)}"${
              value === option.default ? " selected" : ""
            }>${escapeHtml(value)}</option>`
        )
        .join("");

      return `
        <label class="quick-item-option">
          ${escapeHtml(option.label)}${option.required ? " *" : ""}
          <select data-option="${escapeHtml(option.id)}">${blank}${values}</select>
        </label>
      `;
    })
    .join("");

  return `<div class="quick-item-options">${fields}</div>`;
}

function previewName(item, chosen) {
  const values = {};
  for (const option of item.options || []) {
    values[option.id] = chosen[option.id] || "";
  }
  const filled = (item.name_template || "{name}")
    .replace("{name}", item.name)
    .replace(/\{(\w+)\}/g, (_, key) => values[key] ?? "");
  return filled.replace(/\s+/g, " ").trim().replace(/^[-,\s]+|[-,\s]+$/g, "");
}

function renderQuickAddItems() {
  const items =
    quickAddCategory === "all"
      ? standardCatalog.items
      : standardCatalog.items.filter((item) => item.category === quickAddCategory);

  quickAddGrid.innerHTML = items
    .map(
      (item) => `
      <article class="quick-item" data-preset-id="${item.id}">
        <img src="${item.image_url}" alt="" loading="lazy" />
        <div class="quick-item-body">
          <strong>${item.name}</strong>
          <p>${item.description}</p>
          ${renderQuickAddOptions(item)}
          <div class="quick-item-actions">
            <label>
              Qty
              <input type="number" min="1" max="999" value="${item.default_quantity}" data-qty />
            </label>
            <button type="button" class="btn primary compact" data-add>Add</button>
          </div>
          <p class="quick-item-msg" data-msg hidden></p>
        </div>
      </article>
    `
    )
    .join("");

  for (const card of quickAddGrid.querySelectorAll(".quick-item")) {
    const presetId = card.dataset.presetId;
    const item = items.find((row) => row.id === presetId);
    const addBtn = card.querySelector("[data-add]");
    const qtyInput = card.querySelector("[data-qty]");
    const msg = card.querySelector("[data-msg]");
    const selects = [...card.querySelectorAll("[data-option]")];
    const title = card.querySelector("strong");

    const chosenOptions = () =>
      Object.fromEntries(
        selects.filter((s) => s.value).map((s) => [s.dataset.option, s.value])
      );

    // Show the name this will create, so option choices are not a guess.
    const syncTitle = () => {
      if (selects.length > 0) title.textContent = previewName(item, chosenOptions());
    };
    for (const select of selects) select.addEventListener("change", syncTitle);
    syncTitle();

    addBtn.addEventListener("click", async () => {
      addBtn.disabled = true;
      msg.hidden = true;

      try {
        const res = await fetch("/api/standard-items", {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            preset_id: presetId,
            quantity: Number(qtyInput.value) || 1,
            parent_id: quickParentSelect.value || null,
            options: chosenOptions(),
          }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(formatError(data.detail) || "Could not add item");

        msg.hidden = false;
        msg.className = "quick-item-msg ok";
        msg.textContent =
          data.action === "incremented"
            ? `Updated “${data.item?.name}” — now ×${data.item?.quantity}`
            : `Added “${data.item?.name}” to Homebox`;
      } catch (err) {
        msg.hidden = false;
        msg.className = "quick-item-msg fail";
        msg.textContent = err.message;
      } finally {
        addBtn.disabled = false;
      }
    });
  }
}

async function loadStandardItems() {
  try {
    const res = await fetch("/api/standard-items");
    if (!res.ok) return;
    standardCatalog = await res.json();
    renderQuickAddFilters();
    renderQuickAddItems();
  } catch {
    quickAddStatus.hidden = false;
    quickAddStatus.textContent = "Could not load quick-add presets.";
  }
}

function setupQuickAdd() {
  if (!quickAddToggle || !quickAddPanel) {
    console.warn("Quick add UI elements not found");
    return;
  }

  quickAddToggle.addEventListener("click", (event) => {
    event.preventDefault();
    event.stopPropagation();

    const willOpen = !quickAddPanel.classList.contains("is-open");
    quickAddPanel.classList.toggle("is-open", willOpen);
    quickAddToggle.textContent = willOpen ? "Hide" : "Show";
    quickAddToggle.setAttribute("aria-expanded", String(willOpen));

    if (willOpen && standardCatalog.items.length === 0) {
      loadStandardItems();
    }
  });
}

function stopCamera() {
  if (stream) {
    for (const track of stream.getTracks()) track.stop();
    stream = null;
  }
  camera.hidden = true;
  camera.srcObject = null;
}

function revokePreviewUrl() {
  if (previewObjectUrl) {
    URL.revokeObjectURL(previewObjectUrl);
    previewObjectUrl = null;
  }
}

function revokeCropUrl() {
  if (cropObjectUrl) {
    URL.revokeObjectURL(cropObjectUrl);
    cropObjectUrl = null;
  }
}

function destroyCropper() {
  if (cropper) {
    cropper.destroy();
    cropper = null;
  }
}

function clearCropImage() {
  destroyCropper();
  revokeCropUrl();
  cropImage.removeAttribute("src");
}

function hideCaptureActions() {
  snapBtn.hidden = true;
  takePhotoBtn.hidden = true;
  fileInput.closest("label").hidden = true;
  captureBtn.hidden = true;
  retakeBtn.hidden = true;
}

function showPreviewFromBlob(blob) {
  currentBlob = blob;
  stopCamera();
  clearCropImage();
  revokePreviewUrl();

  preview.hidden = true;
  previewPlaceholder.hidden = true;
  reviewSection.hidden = true;
  successSection.hidden = true;
  hideCaptureActions();

  cropSection.hidden = false;
  cropObjectUrl = URL.createObjectURL(blob);
  cropImage.src = cropObjectUrl;

  cropImage.onload = () => {
    destroyCropper();
    cropper = new window.Cropper(cropImage, {
      viewMode: 1,
      dragMode: "move",
      aspectRatio: NaN,
      autoCropArea: 0.9,
      responsive: true,
      restore: false,
      guides: true,
      center: true,
      highlight: true,
      cropBoxMovable: true,
      cropBoxResizable: true,
      toggleDragModeOnDblclick: false,
    });
  };
}

function canvasToBlob(canvas) {
  return new Promise((resolve) => {
    canvas.toBlob((blob) => resolve(blob), "image/jpeg", 0.92);
  });
}

async function proceedWithBlob(blob) {
  destroyCropper();
  cropSection.hidden = true;

  revokePreviewUrl();
  previewObjectUrl = URL.createObjectURL(blob);
  preview.src = previewObjectUrl;
  preview.hidden = false;
  previewPlaceholder.hidden = true;
  retakeBtn.hidden = false;

  reviewSection.hidden = false;
  successSection.hidden = true;
  submitBtn.disabled = true;
  analyzeStatus.textContent = "Analyzing photo with AI…";

  await analyzeImage(blob);
}

async function confirmCrop() {
  if (!cropper) return;

  cropBtn.disabled = true;
  skipCropBtn.disabled = true;

  try {
    const canvas = cropper.getCroppedCanvas({
      maxWidth: 2048,
      maxHeight: 2048,
      imageSmoothingEnabled: true,
      imageSmoothingQuality: "high",
    });

    if (!canvas) throw new Error("Could not crop image");

    const blob = await canvasToBlob(canvas);
    if (!blob) throw new Error("Could not save cropped image");

    currentBlob = blob;
    await proceedWithBlob(blob);
  } catch (err) {
    analyzeStatus.textContent = `Crop failed: ${err.message}`;
    reviewSection.hidden = false;
  } finally {
    cropBtn.disabled = false;
    skipCropBtn.disabled = false;
  }
}

async function useFullImage() {
  if (!currentBlob) return;
  await proceedWithBlob(currentBlob);
}

async function startCamera() {
  stopCamera();
  preview.hidden = true;
  previewPlaceholder.hidden = true;
  camera.hidden = false;

  try {
    stream = await navigator.mediaDevices.getUserMedia({
      video: { facingMode: { ideal: "environment" } },
      audio: false,
    });
    camera.srcObject = stream;
    captureBtn.hidden = true;
    snapBtn.hidden = false;
    retakeBtn.hidden = false;
  } catch (err) {
    previewPlaceholder.hidden = false;
    cameraHint.hidden = false;
    cameraHint.textContent =
      "Live camera needs HTTPS. Use “Take photo” instead — it opens your phone’s camera app.";
  }
}

function snapPhoto() {
  const canvas = document.createElement("canvas");
  canvas.width = camera.videoWidth;
  canvas.height = camera.videoHeight;
  canvas.getContext("2d").drawImage(camera, 0, 0);
  canvas.toBlob((blob) => {
    if (blob) showPreviewFromBlob(blob);
  }, "image/jpeg", 0.92);
}

function resetCapture() {
  stopCamera();
  clearCropImage();
  currentBlob = null;
  revokePreviewUrl();
  preview.hidden = true;
  preview.src = "";
  previewPlaceholder.hidden = false;
  cropSection.hidden = true;
  reviewSection.hidden = true;
  successSection.hidden = true;
  showCaptureActions();
  itemForm.reset();
  submitBtn.disabled = true;
  analyzeStatus.textContent = "";
  if (textDescription) textDescription.value = "";
  if (textAnalyzeStatus) {
    textAnalyzeStatus.hidden = true;
    textAnalyzeStatus.textContent = "";
  }
}

function fillReviewFromExtracted(item, statusEl, statusMessage) {
  document.getElementById("name").value = item.name || "";
  document.getElementById("description").value = item.description || "";
  document.getElementById("quantity").value = item.quantity || 1;

  cropSection.hidden = true;
  reviewSection.hidden = false;
  successSection.hidden = true;
  submitBtn.disabled = false;

  if (statusEl) {
    statusEl.hidden = false;
    statusEl.textContent = statusMessage;
  }
  analyzeStatus.textContent = statusMessage;
}

async function analyzeTextDescription() {
  const text = (textDescription?.value || "").trim();
  if (text.length < 2) {
    if (textAnalyzeStatus) {
      textAnalyzeStatus.hidden = false;
      textAnalyzeStatus.textContent = "Enter at least a short description.";
    }
    return;
  }

  currentBlob = null;
  revokePreviewUrl();
  preview.hidden = true;
  preview.src = "";
  previewPlaceholder.hidden = false;
  cropSection.hidden = true;
  stopCamera();
  showCaptureActions();

  textAnalyzeBtn.disabled = true;
  textAnalyzeBtn.textContent = "Analyzing…";
  if (textAnalyzeStatus) {
    textAnalyzeStatus.hidden = false;
    textAnalyzeStatus.textContent = "Expanding description with AI…";
  }
  reviewSection.hidden = false;
  successSection.hidden = true;
  submitBtn.disabled = true;
  analyzeStatus.textContent = "Expanding description with AI…";

  try {
    const res = await fetch("/api/analyze-text", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text }),
    });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Analysis failed");

    fillReviewFromExtracted(
      data.extracted,
      textAnalyzeStatus,
      "Review the details below, then add to Homebox (no photo).",
    );
  } catch (err) {
    const message = `Analysis failed: ${err.message}`;
    if (textAnalyzeStatus) {
      textAnalyzeStatus.hidden = false;
      textAnalyzeStatus.textContent = message;
    }
    analyzeStatus.textContent = message;
  } finally {
    textAnalyzeBtn.disabled = false;
    textAnalyzeBtn.textContent = "Analyze with AI";
  }
}

async function analyzeImage(blob) {
  const formData = new FormData();
  formData.append("image", blob, "capture.jpg");

  try {
    const res = await fetch("/api/analyze", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Analysis failed");

    fillReviewFromExtracted(
      data.extracted,
      null,
      "Review the details below, then add to Homebox.",
    );
  } catch (err) {
    analyzeStatus.textContent = `Analysis failed: ${err.message}`;
  }
}

function bindClick(element, handler) {
  if (element) element.addEventListener("click", handler);
}

bindClick(captureBtn, startCamera);
bindClick(testBtn, runConnectionTest);
bindClick(snapBtn, snapPhoto);
bindClick(cropBtn, confirmCrop);
bindClick(skipCropBtn, useFullImage);
bindClick(cropRetakeBtn, resetCapture);
bindClick(retakeBtn, resetCapture);
bindClick(anotherBtn, resetCapture);
bindClick(textAnalyzeBtn, analyzeTextDescription);

if (fileInput) {
  fileInput.addEventListener("change", () => {
    const file = fileInput.files?.[0];
    if (file) showPreviewFromBlob(file);
    fileInput.value = "";
  });
}

if (cameraInput) {
  cameraInput.addEventListener("change", () => {
    const file = cameraInput.files?.[0];
    if (file) showPreviewFromBlob(file);
    cameraInput.value = "";
  });
}

if (itemForm) {
  itemForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    submitBtn.disabled = true;
    submitBtn.textContent = "Adding…";

    const formData = new FormData(itemForm);
    if (currentBlob) {
      formData.append("image", currentBlob, "capture.jpg");
    }

    try {
      const res = await fetch("/api/items", { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(formatError(data.detail) || "Failed to add item");

      reviewSection.hidden = true;
      successSection.hidden = false;
      successMessage.textContent = `"${data.item?.name || formData.get("name")}" was added to your Homebox inventory${
        data.image_uploaded ? " with photo" : ""
      }.`;
    } catch (err) {
      analyzeStatus.textContent = `Could not add item: ${err.message}`;
      submitBtn.disabled = false;
    } finally {
      submitBtn.textContent = "Add to Homebox";
    }
  });
}

function initApp() {
  setupQuickAdd();
  setupCaptureUi();
  loadHealth();
  loadLocations();
}

initApp();
