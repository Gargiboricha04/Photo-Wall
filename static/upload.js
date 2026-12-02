const form = document.querySelector("#visit");
const photos = document.querySelector("#photos");
const fileList = document.querySelector("#file-list");
const error = document.querySelector("#error");
const submit = document.querySelector("#submit");
const receipt = document.querySelector("#receipt");
const returnCode = document.querySelector("#return-code");
const receiptCode = document.querySelector("#receipt-code");
let invalidField;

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

photos.addEventListener("change", () => {
  const list = document.createElement("ul");
  for (const file of photos.files) {
    const item = document.createElement("li");
    item.textContent = file.name;
    list.append(item);
  }
  fileList.replaceChildren(...(list.children.length ? [list] : []));
  const message = photoError();
  if (message) showError(message, "photos");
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
    fileList.replaceChildren();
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
