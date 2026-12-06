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
  const mobile = matchMedia("(max-width: 760px), (pointer: coarse)");
  const nativeScroll = CSS.supports("animation-timeline: scroll(root block)");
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

  function scrollProgress() {
    const page = document.documentElement;
    const distance = Math.max(1, page.scrollHeight - page.clientHeight);
    return Math.min(1, Math.max(0, page.scrollTop / distance));
  }

  function draw() {
    if (!canvas.clientWidth || !canvas.clientHeight) return;
    const pixelSize = canvas.clientWidth < 600 ? 1.6 : 1.9;
    const width = Math.ceil(canvas.clientWidth / pixelSize);
    const height = Math.ceil(canvas.clientHeight / pixelSize);
    if (canvas.width !== width) canvas.width = width;
    if (canvas.height !== height) canvas.height = height;
    const progress = mobile.matches || motion.matches ? 0 : scrollProgress();
    context.imageSmoothingEnabled = mobile.matches;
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

  let frame = 0;
  function onScroll() {
    if (frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      if (mobile.matches) {
        // Older mobile browsers can move the painted layer without repainting the PCB.
        canvas.style.setProperty("--board-progress", scrollProgress());
      } else {
        draw();
      }
    });
  }

  function configureMotion() {
    cancelAnimationFrame(frame);
    frame = 0;
    window.removeEventListener("scroll", onScroll);
    canvas.style.removeProperty("--board-progress");
    if (!motion.matches && !(mobile.matches && nativeScroll)) {
      window.addEventListener("scroll", onScroll, { passive: true });
      if (mobile.matches) canvas.style.setProperty("--board-progress", scrollProgress());
    }
    draw();
  }

  artwork.addEventListener("load", () => {
    prepareMetal();
    configureMotion();
    new ResizeObserver(draw).observe(canvas);
    motion.addEventListener("change", configureMotion);
    mobile.addEventListener("change", configureMotion);
  }, { once: true });
  artwork.src = "pcb-macro.webp";
})();
