const form = document.querySelector("#library-form");
const library = document.querySelector("#library");
const items = document.querySelector("#library-photos");
const status = document.querySelector("#library-status");
const error = document.querySelector("#library-error");
const closePhotos = document.querySelector("#sign-out");
const withdraw = document.querySelector("#withdraw");
const dialog = document.querySelector("#confirm-action");
let credentials;
let session;
let confirmation;
const previews = new Set();

function showError(message) {
  error.hidden = !message;
  error.textContent = message || "";
}

async function requestLibrary(action, id = "") {
  const body = new FormData();
  body.set("name", credentials.get("name"));
  body.set("code", credentials.get("code"));
  body.set("action", action);
  const response = await fetch(form.action + id, { method: "POST", body, signal: session.signal });
  if (!response.ok) {
    const data = await response.json();
    throw new Error(data.error);
  }
  return response;
}

function closeLibrary() {
  session.abort();
  for (const url of previews) URL.revokeObjectURL(url);
  previews.clear();
  credentials = null;
  items.replaceChildren();
  library.hidden = true;
  form.hidden = false;
  form.reset();
  showError();
  status.textContent = "";
  form.elements.name.focus();
}

function confirmRemoval(action, id, item, image) {
  const all = action === "withdraw";
  document.querySelector("#confirm-title").textContent = all ? "Withdraw consent?" : "Remove this photo?";
  document.querySelector("#confirm-details").textContent = all
    ? "Your saved photos will be removed from the slideshow and this return code will stop working."
    : "This photo will be removed from your saved photos and the slideshow.";
  document.querySelector("#confirm-button").textContent = all ? "Withdraw consent" : "Remove photo";
  confirmation = async () => {
    await requestLibrary(action, id);
    if (all) {
      closeLibrary();
      status.textContent = "Consent withdrawn and saved photos removed.";
      return;
    }
    const url = image.getAttribute("src");
    if (url) URL.revokeObjectURL(url);
    previews.delete(url);
    item.remove();
    status.textContent = items.children.length ? "Photo removed." : "Photo removed. You have no saved photos.";
    closePhotos.focus();
  };
  dialog.returnValue = "";
  dialog.showModal();
}

dialog.addEventListener("close", async () => {
  if (dialog.returnValue !== "confirmed") return;
  showError();
  try {
    await confirmation();
  } catch (failure) {
    if (failure.name !== "AbortError") showError(failure.message);
  }
});

form.addEventListener("submit", async event => {
  event.preventDefault();
  showError();
  const button = form.querySelector("button");
  button.disabled = true;
  session = new AbortController();
  const signal = session.signal;
  credentials = new FormData(form);
  try {
    const response = await requestLibrary("list");
    const { photos } = await response.json();
    form.reset();
    form.hidden = true;
    library.hidden = false;
    closePhotos.focus();
    status.textContent = photos.length ? "" : "You have no saved photos.";
    for (const [index, id] of photos.entries()) {
      if (signal.aborted) return;
      const item = document.createElement("li");
      const image = document.createElement("img");
      image.alt = "Saved photo " + (index + 1);
      const remove = document.createElement("button");
      remove.className = "secondary";
      remove.type = "button";
      remove.textContent = "Remove";
      remove.setAttribute("aria-label", "Remove saved photo " + (index + 1));
      remove.addEventListener("click", () => confirmRemoval("remove", id, item, image));
      item.append(image, remove);
      items.append(item);
      try {
        const response = await requestLibrary("view", id);
        const blob = await response.blob();
        if (!signal.aborted && item.isConnected) {
          const url = URL.createObjectURL(blob);
          previews.add(url);
          image.src = url;
        }
      } catch (failure) {
        if (failure.name !== "AbortError") image.alt += " unavailable";
      }
    }
  } catch (failure) {
    credentials = null;
    showError(failure.message);
  } finally {
    button.disabled = false;
  }
});

closePhotos.addEventListener("click", closeLibrary);
withdraw.addEventListener("click", () => confirmRemoval("withdraw", ""));
