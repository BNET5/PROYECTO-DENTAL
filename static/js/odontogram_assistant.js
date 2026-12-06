document.addEventListener("DOMContentLoaded", () => {
  const assistant = document.querySelector("[data-odontogram-assistant]");
  const chart = document.querySelector("[data-odontogram]");
  if (!assistant || !chart) return;

  const toothField = assistant.querySelector('[name="tooth_number"]');
  const topic = assistant.querySelector("#assistant-topic");
  const button = assistant.querySelector("[data-assistant-submit]");
  const result = assistant.querySelector("[data-assistant-result]");
  const csrf = assistant.querySelector('[name="csrfmiddlewaretoken"]').value;

  chart.querySelectorAll("[data-tooth]").forEach((tooth) => {
    tooth.addEventListener("click", () => { toothField.value = tooth.dataset.tooth; });
  });

  const makeList = (heading, values) => {
    const section = document.createElement("section");
    const title = document.createElement("strong");
    title.textContent = heading;
    section.append(title);
    const list = document.createElement("ul");
    values.forEach((value) => {
      const item = document.createElement("li");
      item.textContent = value;
      list.append(item);
    });
    section.append(list);
    return section;
  };

  button.addEventListener("click", async () => {
    result.replaceChildren();
    if (!toothField.value || !topic.value) {
      result.textContent = "Selecciona primero una pieza dental y un tema.";
      return;
    }
    button.disabled = true;
    button.textContent = "Preparando guía…";
    const form = new FormData();
    form.set("csrfmiddlewaretoken", csrf);
    form.set("tooth_number", toothField.value);
    form.set("topic", topic.value);
    try {
      const response = await fetch(assistant.dataset.endpoint, {
        method: "POST",
        body: form,
        headers: {"X-CSRFToken": csrf, "Accept": "application/json"},
        credentials: "same-origin",
      });
      const payload = await response.json();
      if (!response.ok) throw new Error(payload.error || "No se pudo preparar la guía.");
      const title = document.createElement("h3");
      title.textContent = `${payload.titulo} · pieza ${payload.pieza}`;
      result.append(title, makeList("Preguntas para completar", payload.preguntas), makeList("Datos que puedes registrar", payload.registro));
      const alert = document.createElement("p");
      alert.className = "assistant-alert";
      alert.textContent = payload.alerta;
      const disclaimer = document.createElement("small");
      disclaimer.textContent = payload.aviso;
      result.append(alert, disclaimer);
    } catch (error) {
      result.textContent = error.message || "No se pudo conectar con el asistente local.";
    } finally {
      button.disabled = false;
      button.textContent = "Preparar guía";
    }
  });
});
