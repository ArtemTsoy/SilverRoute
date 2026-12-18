(function () {
  const form = document.getElementById("filters");
  const results = document.getElementById("results");
  if (form && results) {
    let timer;
    const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;"}[c]));
    const render = (groups) => {
      if (!groups.length) { results.innerHTML = '<p class="empty">Занятий не найдено.</p>'; return; }
      results.innerHTML = groups.map((g) => `
        <article class="card group-card">
          <h2><a href="/groups/${g.id}/">${esc(g.title)}</a></h2>
          <ul class="meta">
            <li class="meta__place">${esc(g.district)}, ${esc(g.address)}</li>
            <li class="meta__time">${esc(g.weekday)}, ${g.date.split("-").reverse().join(".")}, ${esc(g.time)}</li>
            <li class="meta__age">Возраст: ${esc(g.age)} лет. ${Number(g.cost) === 0 ? "Бесплатно." : esc(g.cost) + " руб."}${g.benefits ? " Льготы: " + esc(g.benefits) + "." : ""}</li>
          </ul>
          <p class="seats${g.seats_free ? "" : " seats--none"}">Свободных мест: <strong>${g.seats_free}</strong></p>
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
