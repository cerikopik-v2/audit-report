(function () {
  "use strict";

  var cfg = window.brizReportConfig || {};
  var forms = document.querySelectorAll("[data-briz-report-form]");
  if (!forms.length || !cfg.restUrl) {
    return;
  }

  forms.forEach(function (form) {
    var submitBtn = form.querySelector(".briz-report-submit");
    var numberInput = form.querySelector('input[name="record_number"]');
    var statusBox = form.querySelector("[data-briz-report-status]");
    var defaultBtnText = submitBtn ? submitBtn.textContent : "";

    function showStatus(kind, text) {
      if (!statusBox) return;
      statusBox.hidden = false;
      statusBox.className = "briz-report-status is-" + kind;
      statusBox.textContent = text;
    }

    form.addEventListener("submit", function (event) {
      event.preventDefault();

      var selectedRadio = form.querySelector('input[name="entity_type"]:checked');
      var entityType = selectedRadio ? selectedRadio.value : "audits";
      var rawNumber = numberInput ? numberInput.value.trim() : "";

      if (!rawNumber) {
        showStatus("error", "Укажите номер записи в системе БРИЗ.");
        if (numberInput) numberInput.focus();
        return;
      }

      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Отправка запроса...";
      }
      showStatus("loading", "Запускаем формирование отчёта...");

      fetch(cfg.restUrl, {
        method: "POST",
        credentials: "same-origin",
        headers: {
          "Content-Type": "application/json",
          "X-WP-Nonce": cfg.nonce || ""
        },
        body: JSON.stringify({
          entity_type: entityType,
          record_number: rawNumber
        })
      })
        .then(function (resp) {
          return resp.text().then(function (text) {
            var data = null;
            try {
              data = JSON.parse(text);
            } catch (e) {}
            return { ok: resp.ok, status: resp.status, data: data };
          });
        })
        .then(function (result) {
          if (result.ok && result.data && result.data.success) {
            showStatus("success", result.data.message);
            if (numberInput) {
              numberInput.value = "";
            }
          } else {
            var errMsg =
              (result.data && result.data.message) ||
              "Ошибка сервера (HTTP " + result.status + "). Попробуйте позже.";
            showStatus("error", errMsg);
          }
        })
        .catch(function () {
          showStatus("error", "Сетевая ошибка при обращении к серверу портала.");
        })
        .finally(function () {
          if (submitBtn) {
            submitBtn.disabled = false;
            submitBtn.textContent = defaultBtnText;
          }
        });
    });
  });
})();
