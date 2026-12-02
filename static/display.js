const idle = document.querySelector("#idle");
const photo = document.querySelector("#slide");
const statusHeading = document.querySelector("#display-status");
const detail = document.querySelector("#display-detail");
let active = null;
let expiration;

function idleMessage(title, message) {
  statusHeading.textContent = title;
  detail.textContent = message;
  idle.hidden = false;
}

function clearPhoto() {
  active = null;
  photo.hidden = true;
  photo.removeAttribute("src");
}

photo.addEventListener("load", () => {
  if (active !== null) {
    photo.hidden = false;
    idle.hidden = true;
  }
});

photo.addEventListener("error", () => {
  clearPhoto();
  idleMessage("Photo unavailable", "Trying again automatically.");
});

async function refresh() {
  const start = performance.now();
  const controller = new AbortController();
  const deadline = setTimeout(() => controller.abort(), 5000);
  let delay = 750;
  try {
    const response = await fetch("/api/slide", { signal: controller.signal });
    if (!response.ok) throw new Error("Slideshow unavailable");
    const data = await response.json();
    if (data.slide === null) {
      clearTimeout(expiration);
      clearPhoto();
      idleMessage("Waiting for photos", "New uploads will appear here automatically.");
    } else {
      const remaining = Math.max(0, data.remaining_ms - (performance.now() - start));
      clearTimeout(expiration);
      expiration = setTimeout(clearPhoto, remaining);
      if (active !== data.slide && remaining > 0) {
        photo.hidden = true;
        active = data.slide;
        photo.src = "/api/slide/" + active + "/photo";
      }
      delay = Math.min(delay, Math.max(35, remaining + 20));
    }
  } catch {
    clearTimeout(expiration);
    clearPhoto();
    idleMessage("Reconnecting", "The slideshow will resume automatically.");
    delay = 1500;
  } finally {
    clearTimeout(deadline);
  }
  setTimeout(refresh, delay);
}

refresh();
