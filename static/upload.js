const form = document.querySelector("#visit");
const photos = document.querySelector("#photos");
const picker = document.querySelector(".picker");
const fileList = document.querySelector("#file-list");
const error = document.querySelector("#error");
const submit = document.querySelector("#submit");
const receipt = document.querySelector("#receipt");
const returnCode = document.querySelector("#return-code");
const receiptCode = document.querySelector("#receipt-code");
let invalidField;
let previewUrls = [];

function clearError() {
  error.hidden = true;
  if (invalidField) {
    invalidField.removeAttribute("aria-invalid");
    invalidField.removeAttribute("aria-errormessage");
    invalidField = null;
  }
}

function showError(message, field) {
  error.textContent = message;
  error.hidden = false;
  invalidField = form.elements.namedItem(field);
  if (invalidField) {
    invalidField.setAttribute("aria-invalid", "true");
    invalidField.setAttribute("aria-errormessage", "error");
    invalidField.focus();
  }
}

function photoError() {
  if (photos.files.length > 5) return "Choose up to 5 photos.";
  if (Array.from(photos.files).some(file => file.size > 5 * 1024 * 1024)) {
    return "Each photo must be 5 MB or smaller.";
  }
}

form.addEventListener("input", event => {
  if (event.target === invalidField) clearError();
});

function clearPreviews() {
  previewUrls.forEach(url => URL.revokeObjectURL(url));
  previewUrls = [];
  fileList.replaceChildren();
}

function showPreviews() {
  clearError();
  clearPreviews();
  const message = photoError();
  if (message) {
    photos.value = "";
    showError(message, "photos");
    return;
  }
  if (!photos.files.length) return;
  const list = document.createElement("ul");
  list.className = "previews";
  for (const [index, file] of Array.from(photos.files).entries()) {
    const item = document.createElement("li");
    const image = document.createElement("img");
    image.alt = "";
    image.src = URL.createObjectURL(file);
    previewUrls.push(image.src);
    const name = document.createElement("span");
    name.textContent = file.name;
    const remove = document.createElement("button");
    remove.className = "secondary";
    remove.type = "button";
    remove.textContent = "Remove";
    remove.setAttribute("aria-label", "Remove " + file.name);
    remove.addEventListener("click", () => {
      const remaining = new DataTransfer();
      Array.from(photos.files).forEach((selected, position) => {
        if (position !== index) remaining.items.add(selected);
      });
      photos.files = remaining.files;
      showPreviews();
      photos.focus();
    });
    item.append(image, name, remove);
    list.append(item);
  }
  fileList.append(list);
}

photos.addEventListener("change", showPreviews);
picker.addEventListener("dragover", event => {
  event.preventDefault();
  picker.classList.add("dragging");
});
picker.addEventListener("dragleave", () => picker.classList.remove("dragging"));
picker.addEventListener("drop", event => {
  event.preventDefault();
  picker.classList.remove("dragging");
  if (!submit.disabled && event.dataTransfer.files.length) {
    photos.files = event.dataTransfer.files;
    showPreviews();
  }
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (submit.disabled) return;
  clearError();
  const message = photoError();
  if (message) {
    showError(message, "photos");
    return;
  }
  submit.disabled = true;
  submit.textContent = "Uploading…";
  try {
    const response = await fetch(form.action, { method: "POST", body: new FormData(form) });
    const data = await response.json();
    if (!response.ok) {
      showError(data.error, data.field || "");
      return;
    }

    const added = data.new === 1 ? "1 new photo" : data.new + " new photos";
    const replayed = data.previous === 1 ? "1 previous photo" : data.previous + " previous photos";
    document.querySelector("#receipt-message").textContent =
      (data.previous ? added + " and " + replayed : added) + " added to the slideshow queue.";
    returnCode.hidden = !data.code;
    receiptCode.textContent = data.code || "";
    form.reset();
    clearPreviews();
    form.hidden = true;
    receipt.hidden = false;
    document.querySelector("#receipt-heading").focus();
  } catch {
    showError("Couldn’t confirm the upload. Check your connection and the slideshow before retrying.", "");
  } finally {
    submit.disabled = false;
    submit.textContent = "Upload to slideshow";
  }
});

document.querySelector("#another").addEventListener("click", () => {
  receiptCode.textContent = "";
  receipt.hidden = true;
  form.hidden = false;
  document.querySelector("#name").focus();
});
