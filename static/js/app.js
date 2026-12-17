// Поиск занятий через JSON API без перезагрузки страницы и копирование ссылки.
// Без JavaScript всё работает через обычную отправку форм.
(function () {
  const form = document.getElementById("filters");
  const results = document.getElementById("results");
  if (form && results) {
    let timer;
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
    const render = (groups) => {
      if (!groups.length) { results.innerHTML = "<p>Занятий не найдено.</p>"; return; }
      results.innerHTML = groups.map((g) => `
        <article class="card">
          <h2><a href="/groups/${g.id}/">${esc(g.title)}</a></h2>
          <p>${esc(g.district)}, ${esc(g.address)}</p>
          <p>${esc(g.weekday)}, ${g.date.split("-").reverse().join(".")}, ${esc(g.time)}</p>
          <p>Возраст: ${esc(g.age)} лет. ${Number(g.cost) === 0 ? "Бесплатно." : esc(g.cost) + " руб."}${g.benefits ? " Льготы: " + esc(g.benefits) + "." : ""}</p>
          <p>Свободных мест: <strong>${g.seats_free}</strong></p>
        </article>`).join("");
    };
    const update = () => {
      const params = new URLSearchParams(new FormData(form));
      fetch("/api/groups/?" + params, {headers: {Accept: "application/json"}})
        .then((r) => r.json()).then((d) => render(d.groups));
      history.replaceState(null, "", "?" + params);
    };
    form.addEventListener("input", () => { clearTimeout(timer); timer = setTimeout(update, 300); });
  }
  document.querySelectorAll("button.copy").forEach((btn) => {
    btn.addEventListener("click", () => {
      const input = btn.previousElementSibling;
      input.select();
      navigator.clipboard && navigator.clipboard.writeText(input.value);
      btn.textContent = "Скопировано";
    });
  });
})();
