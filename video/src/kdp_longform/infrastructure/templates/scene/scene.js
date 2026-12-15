// One character scene (ADR 0024). GSAP moves the camera, the light pool, the dust, the flash
// and the title card. The pose of every rig part comes from Python (`scene-data.js`) and is
// drawn on `hf-seek`, so the scene past the first frame is exact, as before (ADR 0011).
(function () {
  const C = window.SCENE_DATA;
  const tl = gsap.timeline({ paused: true });
  const utils = window.GSAPSceneUtils.make(tl);
  const byId = (id) => document.getElementById(id);
  const cameraEl = byId("camera");

  byId("background").style.background = C.background;
  const rig = byId("rig");
  Object.assign(rig.style, {
    left: C.character.left + "px",
    top: C.character.top + "px",
    width: C.character.viewWidth + "px",
    height: C.character.viewHeight + "px",
    transform: "scale(" + C.character.scale + ")",
  });
  const parts = Array.from(rig.querySelectorAll("img"));

  const card = byId("card");
  if (C.card.box) {
    card.style.display = "block";
    Object.assign(card.style, utils.box(C.card.box), {
      background: C.card.background,
      color: C.card.color,
      borderLeft: "10px solid " + C.card.edge,
    });
    card.textContent = C.card.text;
    if (C.total > 0.6) {
      utils.tween(card, { opacity: 0, y: 24 },
        { opacity: 1, y: 0, duration: 0.5, ease: "back.out(1.7)" }, 0.05);
    }
  }

  const motif = byId("motif");
  const motifImgs = Array.from(motif.querySelectorAll("img"));
  if (C.motif.box) {
    motif.style.display = "block";
    Object.assign(motif.style, utils.box(C.motif.box));
  }
  // Every dog state is already in the page, so a state change is a display toggle, never a
  // new load the capture could race (ADR 0024 asks for identical frames across renders).
  function showMotif(state) {
    motifImgs.forEach((img) => {
      img.style.display = img.dataset.state === state ? "block" : "none";
    });
  }
  showMotif(C.dogFrames && C.dogFrames.length ? C.dogFrames[0] : "");

  if (C.camera.staticScale) {
    cameraEl.style.transform = "scale(" + C.camera.staticScale + ")";
  } else if (C.camera.push) {
    utils.cameraPush(C.camera.start, C.camera.end, C.camera.zoomFrom, C.camera.zoomTo, C.camera.ease);
  }
  C.lights.forEach((light) => {
    if (light.at !== undefined) {
      utils.lightPool(light.x, light.y, light.radius, 0, 0, light.intensity, light.at);
    } else {
      utils.lightPool(light.x, light.y, light.radius, light.start, light.end, light.intensity);
    }
  });
  const dust = byId("dust");
  C.dust.forEach((mote) => {
    const el = document.createElement("div");
    el.className = "mote";
    Object.assign(el.style, {
      left: mote.x + "px",
      top: mote.y + "px",
      width: mote.size + "px",
      height: mote.size + "px",
    });
    dust.appendChild(el);
    if (mote.opacity !== undefined) { // a still page: the mote stands where its moment puts it
      el.style.opacity = mote.opacity;
      return;
    }
    // The fades never overlap: two tweens on one property can settle differently when the
    // renderer seeks frames out of order, which would break identical frames (ADR 0024).
    const fadeIn = Math.min(0.5, mote.duration / 3);
    utils.tween(el, { x: 0, y: 0 }, { x: mote.dx, y: mote.dy, duration: mote.duration, ease: "power1.out" }, mote.start);
    utils.tween(el, { opacity: 0 }, { opacity: 0.8, duration: fadeIn, ease: "power1.out" }, mote.start);
    utils.tween(el, { opacity: 0.8 }, { opacity: 0, duration: fadeIn, ease: "power2.in" },
      mote.start + mote.duration - fadeIn);
  });
  if (C.flash > 0) {
    utils.flashEffect(C.flash, 0.1, 0.25, 0.45);
  }

  const walker = byId("walk");
  function drawAt(time) {
    const index = Math.min(Math.max(Math.round(time * C.fps), 0), C.frames.length - 1);
    const frame = C.frames[index];
    const shown = new Set(frame.s);
    if (C.dogFrames && C.dogFrames.length) {
      showMotif(C.dogFrames[Math.min(index, C.dogFrames.length - 1)]);
    }
    walker.style.transform = "translateX(" + C.walk[index] + "px)";
    parts.forEach((part, partIndex) => {
      part.style.display = shown.has(partIndex) ? "block" : "none";
      part.style.transform = "matrix(" + frame.m[partIndex].join(",") + ")";
    });
  }
  window.addEventListener("hf-seek", (event) => drawAt(event.detail.time));
  drawAt(0);

  window.__timelines = window.__timelines || {};
  window.__timelines["root"] = tl;
})();
