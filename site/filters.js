(() => {
  const rows = [...document.querySelectorAll("#results tbody tr")];
  if (!rows.length) return;

  const form = document.getElementById("filters");
  const input = document.getElementById("query");
  const count = document.getElementById("match-count");
  const normalize = (text) => text.toLowerCase().replace(/(\d),(?=\d)/g, "$1");
  const profiles = rows.map((row) => {
    const values = Array.from(row.cells, (cell) => cell.textContent);
    return { row, text: normalize([...values, row.dataset.format, row.dataset.input].join(" ")) };
  });

  form.hidden = false;
  form.addEventListener("submit", (event) => event.preventDefault());
  input.addEventListener("input", () => {
    const terms = normalize(input.value).trim().split(/\s+/);
    let matches = 0;
    for (const { row, text } of profiles) {
      row.hidden = !terms.every((term) => text.includes(term));
      if (!row.hidden) matches++;
    }
    count.hidden = false;
    count.textContent = `${matches} of ${rows.length} profiles`;
  });
})();
