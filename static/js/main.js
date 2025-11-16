const form = document.getElementById("upload-form");
const errorEl = document.getElementById("form-error");
const progressCard = document.getElementById("progress-card");
const progressSteps = document.getElementById("progress-steps");
const progressStatus = document.getElementById("progress-status");

let pollTimer = null;

form?.addEventListener("submit", async (event) => {
  event.preventDefault();
  errorEl.textContent = "";

  const formData = new FormData(form);
  try {
    const response = await fetch("/api/uploads", {
      method: "POST",
      body: formData,
    });

    const payload = await response.json();
    if (!response.ok) {
      throw new Error(payload.error || "Не удалось загрузить переписку");
    }

    form.reset();
    progressCard.hidden = false;
    pollStatus(payload.upload_id);
  } catch (err) {
    errorEl.textContent = err.message;
  }
});

function pollStatus(uploadId) {
  clearInterval(pollTimer);
  updateProgressUI("queued");

  const poll = async () => {
    const resp = await fetch(`/api/uploads/${uploadId}/status`);
    const payload = await resp.json();
    updateProgressUI(payload.status, payload);
    if (["ready", "error"].includes(payload.status)) {
      clearInterval(pollTimer);
      if (payload.status === "ready") {
        progressStatus.textContent =
          "Готово! Наш агент скоро напишет вам в WhatsApp/Telegram.";
      } else {
        progressStatus.textContent = payload.error || "Произошла ошибка.";
      }
    }
  };

  poll();
  pollTimer = setInterval(poll, 1500);
}

function updateProgressUI(stage, payload = {}) {
  const stages = ["parsing", "exemplar_selection", "prompt_generation", "rag_indexing"];
  stages.forEach((step) => {
    const el = progressSteps.querySelector(`[data-stage='${step}']`);
    if (!el) return;
    el.classList.remove("active", "done");
    if (stage === step) {
      el.classList.add("active");
    } else if (stages.indexOf(step) < stages.indexOf(stage)) {
      el.classList.add("done");
    }
  });
  progressStatus.textContent = `Статус: ${translateStage(stage)}`;
}

function translateStage(stage) {
  switch (stage) {
    case "queued":
      return "в очереди";
    case "parsing":
      return "парсим чат";
    case "exemplar_selection":
      return "выбираем эталоны";
    case "prompt_generation":
      return "создаём промпт";
    case "rag_indexing":
      return "индексируем память";
    case "ready":
      return "готово";
    case "error":
      return "ошибка";
    default:
      return stage;
  }
}
