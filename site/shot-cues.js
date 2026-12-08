const shot = document.querySelector("#torii-player");
const cues = document.querySelector(".shot-cues");

if (shot && cues && shot.canPlayType("video/mp4")) {
  let selectedTime;
  let buffering = false;

  async function showFrame() {
    if (selectedTime === undefined || buffering) return;
    // A basic static server can return the whole MP4 without supporting byte ranges.
    if (!shot.currentSrc.startsWith("blob:") &&
        (!shot.seekable.length || shot.seekable.end(shot.seekable.length - 1) < selectedTime)) {
      buffering = true;
      try {
        const response = await fetch(shot.currentSrc);
        if (!response.ok) throw new Error("Film unavailable");
        shot.src = URL.createObjectURL(await response.blob());
      } catch {
        location.assign(cues.querySelector(`a[href$="#t=${selectedTime}"]`).href);
      } finally {
        buffering = false;
      }
      return;
    }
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
