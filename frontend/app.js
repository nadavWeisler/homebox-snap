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
const multiReviewSection = document.getElementById("multi-review-section");
const analyzeStatus = document.getElementById("analyze-status");
const multiAnalyzeStatus = document.getElementById("multi-analyze-status");
const multiItemList = document.getElementById("multi-item-list");
const multiAddBtn = document.getElementById("multi-add-btn");
const multiRetakeBtn = document.getElementById("multi-retake-btn");
const multiParentSelect = document.getElementById("multi-parent-id");
const multiItemsToggle = document.getElementById("multi-items-toggle");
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
let pendingItems = [];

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

const MAX_IMAGE_EDGE = 1600;
const JPEG_QUALITY = 0.82;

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

function loadImageElement(blob) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(blob);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve(img);
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error("Could not read image"));
    };
    img.src = url;
  });
}

async function compressImage(blob, { maxEdge = MAX_IMAGE_EDGE, quality = JPEG_QUALITY } = {}) {
  if (!blob || !blob.type?.startsWith("image/")) return blob;

  try {
    const img = await loadImageElement(blob);
    const longest = Math.max(img.width, img.height);
    const scale = longest > maxEdge ? maxEdge / longest : 1;
    const width = Math.max(1, Math.round(img.width * scale));
    const height = Math.max(1, Math.round(img.height * scale));

    // Skip re-encode when already small enough and JPEG.
    if (scale === 1 && blob.type === "image/jpeg" && blob.size < 900_000) {
      return blob;
    }

    const canvas = document.createElement("canvas");
    canvas.width = width;
    canvas.height = height;
    const ctx = canvas.getContext("2d");
    ctx.drawImage(img, 0, 0, width, height);

    const compressed = await new Promise((resolve) => {
      canvas.toBlob((result) => resolve(result), "image/jpeg", quality);
    });

    if (!compressed) return blob;
    return compressed.size < blob.size ? compressed : blob;
  } catch {
    return blob;
  }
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
          <div class="detail">${escapeHtml(row.detail)}</div>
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
  testBtn.textContent = "…";
  testResults.hidden = false;
  testResults.innerHTML = "<p class='hint'>Testing Ollama model and Homebox… this may take up to a minute.</p>";

  try {
    const res = await fetch("/api/test-connections", { method: "POST" });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Test failed");
    renderTestResults(data);
  } catch (err) {
    testResults.innerHTML = `<p class="hint">Test failed: ${escapeHtml(err.message)}</p>`;
  } finally {
    testBtn.disabled = false;
    testBtn.textContent = "Test";
  }
}

async function loadLocations() {
  try {
    const res = await fetch("/api/locations");
    if (!res.ok) return;
    const data = await res.json();
    const selects = [parentSelect, quickParentSelect, multiParentSelect].filter(Boolean);
    for (const loc of data.locations || []) {
      for (const select of selects) {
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
        ${escapeHtml(chip.label)}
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
          <strong>${escapeHtml(item.name)}</strong>
          <p>${escapeHtml(item.description)}</p>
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
  pendingItems = [];
  stopCamera();
  clearCropImage();
  revokePreviewUrl();

  preview.hidden = true;
  previewPlaceholder.hidden = true;
  reviewSection.hidden = true;
  multiReviewSection.hidden = true;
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

function wantsMultipleItems() {
  return Boolean(multiItemsToggle?.checked);
}

async function proceedWithBlob(blob) {
  destroyCropper();
  cropSection.hidden = true;

  const prepared = await compressImage(blob);
  currentBlob = prepared;

  revokePreviewUrl();
  previewObjectUrl = URL.createObjectURL(prepared);
  preview.src = previewObjectUrl;
  preview.hidden = false;
  previewPlaceholder.hidden = true;
  retakeBtn.hidden = false;

  reviewSection.hidden = true;
  multiReviewSection.hidden = true;
  successSection.hidden = true;

  if (wantsMultipleItems()) {
    multiReviewSection.hidden = false;
    multiAddBtn.disabled = true;
    multiAnalyzeStatus.textContent = "Finding products in the photo…";
    multiItemList.innerHTML = "";
  } else {
    reviewSection.hidden = false;
    submitBtn.disabled = true;
    analyzeStatus.textContent = "Analyzing photo with AI…";
  }

  await analyzeImage(prepared, wantsMultipleItems());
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
  } catch {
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
  pendingItems = [];
  revokePreviewUrl();
  preview.hidden = true;
  preview.src = "";
  previewPlaceholder.hidden = false;
  cropSection.hidden = true;
  reviewSection.hidden = true;
  multiReviewSection.hidden = true;
  multiItemList.innerHTML = "";
  successSection.hidden = true;
  showCaptureActions();
  itemForm.reset();
  submitBtn.disabled = true;
  multiAddBtn.disabled = true;
  analyzeStatus.textContent = "";
  multiAnalyzeStatus.textContent = "";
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
  multiReviewSection.hidden = true;
  reviewSection.hidden = false;
  successSection.hidden = true;
  submitBtn.disabled = false;

  if (statusEl) {
    statusEl.hidden = false;
    statusEl.textContent = statusMessage;
  }
  analyzeStatus.textContent = statusMessage;
}

function renderMultiItems(items) {
  pendingItems = items.map((item, index) => ({
    id: `item-${index}`,
    name: item.name || "",
    description: item.description || "",
    quantity: item.quantity || 1,
    include: true,
  }));

  multiItemList.innerHTML = pendingItems
    .map(
      (item, index) => `
      <article class="multi-item" data-index="${index}">
        <label class="multi-item-include">
          <input type="checkbox" data-include checked />
          <span>Include</span>
        </label>
        <label>
          Name
          <input type="text" data-field="name" maxlength="255" value="${escapeHtml(item.name)}" required />
        </label>
        <label>
          Description
          <textarea data-field="description" rows="3" maxlength="1000">${escapeHtml(item.description)}</textarea>
        </label>
        <label class="multi-item-qty">
          Qty
          <input type="number" data-field="quantity" min="1" value="${item.quantity}" />
        </label>
        <button type="button" class="btn ghost compact" data-remove>Remove</button>
      </article>
    `
    )
    .join("");

  for (const card of multiItemList.querySelectorAll(".multi-item")) {
    const index = Number(card.dataset.index);
    const include = card.querySelector("[data-include]");
    const removeBtn = card.querySelector("[data-remove]");

    include.addEventListener("change", () => {
      pendingItems[index].include = include.checked;
      card.classList.toggle("is-excluded", !include.checked);
      syncMultiAddButton();
    });

    for (const field of card.querySelectorAll("[data-field]")) {
      field.addEventListener("input", () => {
        const key = field.dataset.field;
        pendingItems[index][key] =
          key === "quantity" ? Math.max(1, Number(field.value) || 1) : field.value;
        syncMultiAddButton();
      });
    }

    removeBtn.addEventListener("click", () => {
      pendingItems[index].include = false;
      card.remove();
      syncMultiAddButton();
    });
  }

  syncMultiAddButton();
}

function syncMultiAddButton() {
  const selected = pendingItems.filter((item) => item.include && item.name.trim());
  multiAddBtn.disabled = selected.length === 0;
  multiAddBtn.textContent =
    selected.length <= 1
      ? "Add to Homebox"
      : `Add ${selected.length} products to Homebox`;
}

function selectedPendingItems() {
  const parentId = multiParentSelect?.value || null;
  return pendingItems
    .filter((item) => item.include && item.name.trim())
    .map((item) => ({
      name: item.name.trim(),
      description: item.description || null,
      quantity: Math.max(1, Number(item.quantity) || 1),
      parent_id: parentId,
    }));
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
  pendingItems = [];
  revokePreviewUrl();
  preview.hidden = true;
  preview.src = "";
  previewPlaceholder.hidden = false;
  cropSection.hidden = true;
  multiReviewSection.hidden = true;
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

async function analyzeImage(blob, multiple) {
  const formData = new FormData();
  formData.append("image", blob, "capture.jpg");
  formData.append("multiple", multiple ? "true" : "false");

  try {
    const res = await fetch("/api/analyze", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Analysis failed");

    const items = Array.isArray(data.items) && data.items.length ? data.items : [data.extracted];

    if (multiple) {
      renderMultiItems(items);
      multiAnalyzeStatus.textContent =
        items.length === 1
          ? "Found 1 product — review and add, or retake if this should be multiple items."
          : `Found ${items.length} products — edit or remove any, then add to Homebox.`;
      return;
    }

    fillReviewFromExtracted(
      items[0],
      null,
      "Review the details below, then add to Homebox.",
    );
  } catch (err) {
    const message = `Analysis failed: ${err.message}`;
    if (multiple) {
      multiAnalyzeStatus.textContent = message;
    } else {
      analyzeStatus.textContent = message;
    }
  }
}

function successCopyForCreate(data, fallbackName) {
  const name = data.item?.name || fallbackName;
  if (data.image_uploaded) {
    return `"${name}" was added to your Homebox inventory with photo.`;
  }
  if (data.image_error) {
    return `"${name}" was added, but the photo failed to upload: ${data.image_error}`;
  }
  return `"${name}" was added to your Homebox inventory.`;
}

async function submitBatchItems() {
  const items = selectedPendingItems();
  if (!items.length) return;

  multiAddBtn.disabled = true;
  multiAddBtn.textContent = "Adding…";

  const formData = new FormData();
  formData.append("items_json", JSON.stringify(items));
  formData.append("attach_image_to_all", "true");
  if (currentBlob) {
    formData.append("image", currentBlob, "capture.jpg");
  }

  try {
    const res = await fetch("/api/items/batch", { method: "POST", body: formData });
    const data = await res.json();
    if (!res.ok) throw new Error(formatError(data.detail) || "Failed to add items");

    multiReviewSection.hidden = true;
    successSection.hidden = false;
    const photoNote =
      data.image_attached > 0
        ? ` Photo attached to ${data.image_attached}.`
        : currentBlob
          ? " Items were created, but photo attachment failed."
          : "";
    successMessage.textContent = `Added ${data.created} product${data.created === 1 ? "" : "s"} to Homebox.${photoNote}`;
  } catch (err) {
    multiAnalyzeStatus.textContent = `Could not add items: ${err.message}`;
    syncMultiAddButton();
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
bindClick(multiAddBtn, submitBatchItems);
bindClick(multiRetakeBtn, resetCapture);

if (fileInput) {
  fileInput.addEventListener("change", async () => {
    const file = fileInput.files?.[0];
    if (file) showPreviewFromBlob(await compressImage(file, { maxEdge: 2400, quality: 0.9 }));
    fileInput.value = "";
  });
}

if (cameraInput) {
  cameraInput.addEventListener("change", async () => {
    const file = cameraInput.files?.[0];
    if (file) showPreviewFromBlob(await compressImage(file, { maxEdge: 2400, quality: 0.9 }));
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
      const prepared = await compressImage(currentBlob);
      formData.append("image", prepared, "capture.jpg");
    }

    try {
      const res = await fetch("/api/items", { method: "POST", body: formData });
      const data = await res.json();
      if (!res.ok) throw new Error(formatError(data.detail) || "Failed to add item");

      reviewSection.hidden = true;
      successSection.hidden = false;
      successMessage.textContent = successCopyForCreate(data, formData.get("name"));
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
