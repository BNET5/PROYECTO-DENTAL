document.addEventListener("DOMContentLoaded", () => {
  const form = document.querySelector("[data-radiograph-review]");
  if (!form) return;

  const image = form.querySelector("[data-annotation-image]");
  const canvas = form.querySelector("[data-annotation-canvas]");
  const context = canvas.getContext("2d");
  const hidden = form.querySelector("#id_caries_polygons");
  const noCaries = form.querySelector("#id_no_caries_observed");
  const list = form.querySelector("[data-polygon-list]");
  const hint = form.querySelector("[data-annotation-hint]");
  let polygons = [];
  let current = [];

  try {
    polygons = JSON.parse(hidden.value || "[]");
  } catch {
    polygons = [];
  }
  if (!Array.isArray(polygons)) polygons = [];

  const normalizedPoint = (event) => {
    const bounds = canvas.getBoundingClientRect();
    return [
      Math.min(1, Math.max(0, (event.clientX - bounds.left) / bounds.width)),
      Math.min(1, Math.max(0, (event.clientY - bounds.top) / bounds.height)),
    ];
  };

  const drawPolygon = (polygon, color, close = true) => {
    if (!polygon.length) return;
    const bounds = canvas.getBoundingClientRect();
    context.beginPath();
    context.moveTo(polygon[0][0] * bounds.width, polygon[0][1] * bounds.height);
    polygon.slice(1).forEach(([x, y]) => context.lineTo(x * bounds.width, y * bounds.height));
    if (close && polygon.length > 2) context.closePath();
    context.strokeStyle = color;
    context.lineWidth = Math.max(2, bounds.width / 300);
    context.stroke();
    if (close && polygon.length > 2) {
      context.fillStyle = "rgba(220, 38, 38, 0.18)";
      context.fill();
    }
    polygon.forEach(([x, y]) => {
      context.beginPath();
      context.arc(x * bounds.width, y * bounds.height, Math.max(3, bounds.width / 180), 0, Math.PI * 2);
      context.fillStyle = color;
      context.fill();
    });
  };

  const render = () => {
    const bounds = image.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const ratio = window.devicePixelRatio || 1;
    canvas.width = Math.round(bounds.width * ratio);
    canvas.height = Math.round(bounds.height * ratio);
    context.setTransform(ratio, 0, 0, ratio, 0, 0);
    polygons.forEach((polygon) => drawPolygon(polygon, "#dc2626"));
    drawPolygon(current, "#0f766e", false);
    hidden.value = JSON.stringify(polygons);
    list.replaceChildren();
    polygons.forEach((polygon, index) => {
      const item = document.createElement("div");
      item.className = "review-polygon-item";
      const label = document.createElement("span");
      label.textContent = `Zona ${index + 1} · ${polygon.length} puntos`;
      const remove = document.createElement("button");
      remove.type = "button";
      remove.className = "button secondary";
      remove.textContent = "Quitar";
      remove.addEventListener("click", () => {
        polygons.splice(index, 1);
        render();
      });
      item.append(label, remove);
      list.append(item);
    });
    hint.textContent = current.length
      ? `Contorno actual: ${current.length} punto(s). Marca al menos 3 para agregarlo.`
      : "Haz clic en la imagen para comenzar un contorno.";
  };

  image.addEventListener("load", render);
  if (image.complete) render();
  new ResizeObserver(render).observe(image);

  canvas.addEventListener("click", (event) => {
    if (noCaries.checked) return;
    current.push(normalizedPoint(event));
    render();
  });

  form.querySelector("[data-add-polygon]").addEventListener("click", () => {
    if (current.length < 3) {
      hint.textContent = "Marca al menos 3 puntos antes de agregar una zona.";
      return;
    }
    polygons.push(current);
    current = [];
    render();
  });

  form.querySelector("[data-undo-point]").addEventListener("click", () => {
    current.pop();
    render();
  });

  form.querySelector("[data-clear-polygon]").addEventListener("click", () => {
    current = [];
    render();
  });

  noCaries.addEventListener("change", () => {
    if (noCaries.checked && current.length) current = [];
    render();
  });

  form.addEventListener("submit", (event) => {
    hidden.value = JSON.stringify(polygons);
    if (noCaries.checked && polygons.length) {
      event.preventDefault();
      hint.textContent = "Quita las zonas marcadas para confirmar que no observas caries.";
      return;
    }
    if (!noCaries.checked && polygons.length === 0) {
      event.preventDefault();
      hint.textContent = "Marca las zonas observadas o confirma que no observas caries.";
    }
  });
});
