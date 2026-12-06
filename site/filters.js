(() => {
  const rows = [...document.querySelectorAll("#results tbody tr")];
  if (!rows.length) return;

  const form = document.getElementById("filters");
  const input = document.getElementById("query");
  const count = document.getElementById("match-count");
  const profiles = rows.map((row) => {
    const values = Array.from(row.cells, (cell) => cell.textContent);
    return { row, text: [...values, row.dataset.format].join(" ").toLowerCase() };
  });

  form.hidden = false;
  form.addEventListener("submit", (event) => event.preventDefault());
  input.addEventListener("input", () => {
    const terms = input.value.toLowerCase().trim().split(/\s+/);
    let matches = 0;
    for (const { row, text } of profiles) {
      row.hidden = !terms.every((term) => text.includes(term));
      if (!row.hidden) matches++;
    }
    count.hidden = false;
    count.textContent = `${matches} of ${rows.length} profiles`;
  });
})();
