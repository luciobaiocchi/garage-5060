// Keep links to studies that moved off the original single-page site.
const studies = {
  results: "chat.html",
  profiles: "chat.html",
  voice: "speech.html",
  video: "video.html",
  torii: "video.html",
};

function followStudy() {
  const section = location.hash.slice(1);
  if (Object.hasOwn(studies, section)) location.replace(studies[section] + location.hash);
}

followStudy();
addEventListener("hashchange", followStudy);

const walkthrough = document.getElementById("grtx-walkthrough");
walkthrough.closest("details").addEventListener("toggle", (event) => {
  if (!event.currentTarget.open) walkthrough.pause();
});
