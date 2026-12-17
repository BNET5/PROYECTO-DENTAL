document.addEventListener("DOMContentLoaded", () => {
  const viewer = document.querySelector("[data-radiograph-viewer]");
  if (!viewer) return;

  const canvas = viewer.querySelector("[data-viewer-canvas]");
  const image = viewer.querySelector("[data-radiograph-image]");
  const wrap = viewer.querySelector("[data-viewer-image-wrap]");
  const loading = viewer.querySelector("[data-viewer-loading]");
  const zoomLabel = viewer.querySelector("[data-viewer-zoom]");
  let zoom = 1;
  let rotation = 0;
  let flipped = false;
  let contrast = false;
  let inverted = false;
  let panX = 0;
  let panY = 0;
  let dragging = false;
  let pointerStart = null;

  const update = () => {
    const flip = flipped ? -1 : 1;
    wrap.style.transform = `translate(${panX}px, ${panY}px) scale(${zoom * flip}) rotate(${rotation}deg)`;
    zoomLabel.textContent = `${Math.round(zoom * 100)} %`;
    image.classList.toggle("high-contrast", contrast);
    image.classList.toggle("inverted", inverted);
    viewer.querySelectorAll(`[data-viewer-action="contrast"], [data-viewer-action="invert"]`).forEach((button) => {
      const active = button.dataset.viewerAction === "contrast" ? contrast : inverted;
      button.setAttribute("aria-pressed", String(active));
    });
  };

  const fit = () => {
    zoom = 1;
    rotation = 0;
    flipped = false;
    contrast = false;
    inverted = false;
    panX = 0;
    panY = 0;
    update();
  };

  image.addEventListener("load", () => {
    loading.hidden = true;
    image.hidden = false;
    const overlay = viewer.querySelector("[data-prediction-overlay]");
    overlay.setAttribute("viewBox", `0 0 ${image.naturalWidth} ${image.naturalHeight}`);
    overlay.querySelectorAll("[data-prediction-index]").forEach((shape) => {
      if (shape.hasAttribute("data-prediction-label")) {
        const x = Number(shape.dataset.x), y = Number(shape.dataset.y);
        const width = Number(shape.dataset.width), height = Number(shape.dataset.height);
        const normalized = Math.max(Math.abs(x), Math.abs(y), Math.abs(width), Math.abs(height)) <= 1;
        const scaleX = normalized ? image.naturalWidth : 1, scaleY = normalized ? image.naturalHeight : 1;
        shape.setAttribute("x", (x - width / 2) * scaleX);
        shape.setAttribute("y", Math.max(18, (y - height / 2) * scaleY - 7));
        return;
      }
      if (shape.tagName.toLowerCase() === "polygon") {
        const pairs = shape.dataset.points.split(";").map((pair) => pair.split(",").map(Number));
        const normalized = pairs.flat().every((coordinate) => Math.abs(coordinate) <= 1);
        shape.setAttribute("points", pairs.map(([x, y]) => `${normalized ? x * image.naturalWidth : x},${normalized ? y * image.naturalHeight : y}`).join(" "));
        return;
      }
      const x = Number(shape.dataset.x);
      const y = Number(shape.dataset.y);
      const width = Number(shape.dataset.width);
      const height = Number(shape.dataset.height);
      const normalized = Math.max(Math.abs(x), Math.abs(y), Math.abs(width), Math.abs(height)) <= 1;
      const scaleX = normalized ? image.naturalWidth : 1;
      const scaleY = normalized ? image.naturalHeight : 1;
      shape.setAttribute("x", (x - width / 2) * scaleX);
      shape.setAttribute("y", (y - height / 2) * scaleY);
      shape.setAttribute("width", width * scaleX);
      shape.setAttribute("height", height * scaleY);
    });
  });
  image.addEventListener("error", () => { loading.textContent = "No se pudo abrir la imagen privada."; });

  viewer.querySelectorAll("[data-viewer-action]").forEach((button) => {
    button.addEventListener("click", () => {
      switch (button.dataset.viewerAction) {
        case "zoom-in": zoom = Math.min(zoom + 0.2, 4); break;
        case "zoom-out": zoom = Math.max(zoom - 0.2, 0.4); break;
        case "rotate-left": rotation -= 90; break;
        case "rotate-right": rotation += 90; break;
        case "flip": flipped = !flipped; break;
        case "contrast": contrast = !contrast; break;
        case "invert": inverted = !inverted; break;
        case "fit": fit(); return;
      }
      update();
    });
  });

  canvas.addEventListener("pointerdown", (event) => {
    if (event.button !== 0) return;
    dragging = true;
    pointerStart = {x: event.clientX - panX, y: event.clientY - panY};
    canvas.classList.add("is-dragging");
    canvas.setPointerCapture(event.pointerId);
  });
  canvas.addEventListener("pointermove", (event) => {
    if (!dragging || !pointerStart) return;
    panX = event.clientX - pointerStart.x;
    panY = event.clientY - pointerStart.y;
    update();
  });
  const endDrag = () => { dragging = false; pointerStart = null; canvas.classList.remove("is-dragging"); };
  canvas.addEventListener("pointerup", endDrag);
  canvas.addEventListener("pointercancel", endDrag);
  canvas.addEventListener("wheel", (event) => {
    event.preventDefault();
    zoom = Math.min(4, Math.max(0.4, zoom + (event.deltaY < 0 ? 0.1 : -0.1)));
    update();
  }, {passive: false});

  viewer.querySelectorAll("[data-select-prediction]").forEach((item) => {
    item.addEventListener("click", () => {
      const index = item.dataset.selectPrediction;
      viewer.querySelectorAll(".detection-item").forEach((row) => row.classList.toggle("selected", row === item));
      viewer.querySelectorAll(".prediction-box, .prediction-marker").forEach((shape) => shape.classList.toggle("selected", shape.dataset.predictionIndex === index));
    });
  });

  const toothSelect = viewer.querySelector("#viewer-tooth");
  const findingLink = viewer.querySelector("[data-finding-link]");
  toothSelect.addEventListener("change", () => {
    if (!toothSelect.value) {
      findingLink.classList.add("disabled-link");
      findingLink.setAttribute("aria-disabled", "true");
      findingLink.href = findingLink.href.split("?")[0];
      return;
    }
    findingLink.href = `${findingLink.href.split("?")[0]}?tooth=${encodeURIComponent(toothSelect.value)}`;
    findingLink.classList.remove("disabled-link");
    findingLink.removeAttribute("aria-disabled");
  });

  image.hidden = true;
  if (image.complete && image.naturalWidth) image.dispatchEvent(new Event("load"));
  else if (image.complete) loading.textContent = "No se pudo abrir la imagen privada.";
});
