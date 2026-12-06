(() => {
  const canvas = document.querySelector(".board-backdrop");
  const context = canvas?.getContext("2d");
  if (!context) return;

  const artwork = new Image();
  const metal = document.createElement("canvas");
  const reflection = document.createElement("canvas");
  const metalContext = metal.getContext("2d");
  const reflectionContext = reflection.getContext("2d");
  const motion = matchMedia("(prefers-reduced-motion: reduce)");
  if (!metalContext || !reflectionContext) return;

  // Extract the bright solder and exposed copper once. Black in this layer
  // contributes no light when screened over the original board.
  function prepareMetal() {
    const scale = Math.min(1, 620 / artwork.naturalHeight);
    metal.width = reflection.width = Math.max(1, Math.round(artwork.naturalWidth * scale));
    metal.height = reflection.height = Math.max(1, Math.round(artwork.naturalHeight * scale));
    metalContext.imageSmoothingEnabled = false;
    metalContext.filter = "grayscale(1) contrast(2.8)";
    metalContext.drawImage(artwork, 0, 0, metal.width, metal.height);
    metalContext.filter = "none";
    metalContext.globalCompositeOperation = "multiply";
    metalContext.fillStyle = "#ffdaac";
    metalContext.fillRect(0, 0, metal.width, metal.height);
  }

  function sweepLight(progress) {
    const { width, height } = metal;
    // The light traverses different pads and IC legs as the board tilts.
    const center = height * (0.20 + progress * 0.66);
    const radius = height * 0.21;
    const gradient = reflectionContext.createLinearGradient(0, center - radius, width * 0.27, center + radius);
    gradient.addColorStop(0, "#000");
    gradient.addColorStop(0.33, "#151515");
    gradient.addColorStop(0.52, "#fff");
    gradient.addColorStop(0.68, "#242424");
    gradient.addColorStop(1, "#000");
    reflectionContext.globalCompositeOperation = "copy";
    reflectionContext.drawImage(metal, 0, 0);
    reflectionContext.globalCompositeOperation = "multiply";
    reflectionContext.fillStyle = gradient;
    reflectionContext.fillRect(0, 0, width, height);
  }

  let frame = 0;
  function draw() {
    frame = 0;
    const bounds = canvas.getBoundingClientRect();
    if (!bounds.width || !bounds.height) return;
    const pixelSize = bounds.width < 600 ? 1.6 : 1.9;
    const width = Math.ceil(bounds.width / pixelSize);
    const height = Math.ceil(bounds.height / pixelSize);
    if (canvas.width !== width || canvas.height !== height) {
      canvas.width = width;
      canvas.height = height;
    }
    const page = document.documentElement;
    const distance = Math.max(1, page.scrollHeight - page.clientHeight);
    const progress = motion.matches ? 0 : Math.min(1, Math.max(0, page.scrollTop / distance));
    context.imageSmoothingEnabled = false;
    context.clearRect(0, 0, width, height);
    sweepLight(progress);

    // Overscan one continuous piece of artwork on each side so no tile seam
    // can enter the viewport. The CSS mask feathers both rails into the page.
    const aspect = artwork.naturalWidth / artwork.naturalHeight;
    const imageWidth = Math.max(width * 0.61, height * 1.32 * aspect);
    const imageHeight = imageWidth / aspect;
    for (const isRight of [false, true]) {
      const travel = isRight ? 1 - progress : progress;
      const x = isRight ? width - imageWidth * 0.81 : -imageWidth * 0.12;
      const y = -(imageHeight - height) * (0.22 + 0.48 * travel);
      context.save();
      context.beginPath();
      context.rect(isRight ? width / 2 : 0, 0, width / 2, height);
      context.clip();
      context.translate(isRight ? width : 0, height / 2);
      context.rotate((travel - 0.5) * 0.039);
      context.translate(isRight ? -width : 0, -height / 2);
      context.drawImage(artwork, x, y, imageWidth, imageHeight);
      context.globalCompositeOperation = "screen";
      context.globalAlpha = 0.52;
      context.drawImage(reflection, x, y, imageWidth, imageHeight);
      context.restore();
    }
  }

  function schedule() {
    if (!frame) frame = requestAnimationFrame(draw);
  }

  function configureMotion() {
    window.removeEventListener("scroll", schedule);
    if (!motion.matches) window.addEventListener("scroll", schedule, { passive: true });
    schedule();
  }

  artwork.addEventListener("load", () => {
    prepareMetal();
    configureMotion();
    window.addEventListener("resize", schedule);
    motion.addEventListener("change", configureMotion);
  }, { once: true });
  artwork.src = "pcb-macro.webp";
})();
