const shot = document.querySelector("#torii-player");
const cues = document.querySelector(".shot-cues");

if (shot && cues && shot.canPlayType("video/mp4")) {
  let selectedTime;

  function showFrame() {
    if (selectedTime === undefined) return;
    shot.currentTime = selectedTime;
    selectedTime = undefined;
  }

  shot.addEventListener("loadedmetadata", showFrame);
  cues.addEventListener("click", (event) => {
    const cue = event.target.closest("a");
    if (!cue || event.button !== 0 || event.ctrlKey || event.metaKey || event.altKey || event.shiftKey || shot.error) return;
    event.preventDefault();
    selectedTime = Number(cue.hash.slice(3));
    shot.pause();
    if (shot.readyState >= HTMLMediaElement.HAVE_METADATA) {
      showFrame();
    } else {
      shot.preload = "auto";
      if (shot.networkState !== HTMLMediaElement.NETWORK_LOADING) shot.load();
    }
  });
}
