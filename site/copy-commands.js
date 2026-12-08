(() => {
  const button = document.getElementById("copy-commands");
  const commands = document.getElementById("grtx-commands");
  const status = document.getElementById("copy-status");

  button.hidden = false;
  button.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(commands.textContent);
      status.textContent = "Both commands copied.";
    } catch {
      const range = document.createRange();
      range.selectNodeContents(commands);
      const selection = window.getSelection();
      selection.removeAllRanges();
      selection.addRange(range);
      status.textContent = "Commands selected. Use your device’s Copy action.";
    }
  });
})();
