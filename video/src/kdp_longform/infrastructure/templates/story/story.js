// One story screen (ADR 0028). Each layer is a piece of the composer's picture: GSAP brings it in
// at its time. The snow, the bar and the badge cover are drawn on `hf-seek` from Python's values.
(function () {
  const C = window.STORY_DATA;
  const tl = gsap.timeline({ paused: true });
  const utils = window.GSAPSceneUtils.make(tl);
  const byId = (id) => document.getElementById(id);

  const ENTRANCES = {
    rise: [{ opacity: 0, y: 26 }, { opacity: 1, y: 0, duration: 0.45, ease: "power3.out" }],
    pop: [{ opacity: 0, scale: 0.86 }, { opacity: 1, scale: 1, duration: 0.4, ease: "back.out(2)" }],
    wipe: [{ clipPath: "inset(0% 100% 0% 0%)" }, { clipPath: "inset(0% 0% 0% 0%)", duration: 0.5,
      ease: "power2.out" }],
  };
  C.layers.forEach((layer) => {
    const img = document.createElement("img");
    img.className = "part";
    img.src = "assets/" + layer.file;
    img.style.left = layer.x + "px";
    img.style.top = layer.y + "px";
    byId("parts").appendChild(img);
    const at = layer.at - C.start;
    const entrance = ENTRANCES[layer.enter];
    if (!entrance) {
      // A countdown second, or a layer that was there before this page starts.
      if (at > 0) {
        img.style.opacity = 0;
        utils.at(img, { opacity: 1 }, at);
      }
      return;
    }
    img.style.opacity = 0;
    utils.at(img, { opacity: 1 }, Math.max(0, at));
    utils.tween(img, entrance[0], entrance[1], Math.max(0, at));
  });

  // The vote and the reveal: two slanted bands swipe across, and burst lines glow behind.
  if (C.flourish) {
    // Only the first part of a long screen swipes.
    (C.start > 0 ? [] : [[C.accent, 0], ["#7d0a1e", 0.1]]).forEach(([colour, delay]) => {
      const band = document.createElement("div");
      band.className = "swipe";
      band.style.width = "700px";
      band.style.background = colour;
      byId("swipes").appendChild(band);
      utils.at(band, { display: "block" }, delay);
      utils.tween(band, { left: -1100 }, { left: 2300, duration: 0.6, ease: "power2.inOut" }, delay);
      utils.at(band, { display: "none" }, delay + 0.6);
    });
    const rays = byId("rays");
    rays.style.background = "repeating-conic-gradient(from 0deg at 50% 50%, " + C.accent +
      " 0deg 6deg, rgba(0,0,0,0) 6deg 16deg)";
    // A later part of a long screen goes on where the part before it stopped.
    if (C.start > 0) {
      rays.style.opacity = 0.16;
    } else {
      utils.tween(rays, { opacity: 0 }, { opacity: 0.16, duration: 0.6, ease: "power2.out" }, 0.3);
    }
    const turnAt = (time) => (14 * time) / C.screen;
    utils.tween(rays, { rotation: turnAt(C.start) },
      { rotation: turnAt(C.start + C.total), duration: C.total, ease: "none" }, 0);
  }

  const [barX, barY, barW, barH] = C.bar.box;
  Object.assign(byId("bar-back").style, {
    left: barX + "px", top: barY + "px", width: barW + "px", height: barH + "px",
    background: C.bar.back,
  });
  const fill = byId("bar-fill");
  Object.assign(fill.style, { left: barX + "px", top: barY + "px", height: barH + "px" });
  const cover = byId("badge-cover");
  if (C.badgeCover) {
    const [x, y, w, h] = C.badgeCover.box;
    cover.src = "assets/badge-cover.png";
    Object.assign(cover.style, {
      display: "block", left: x + "px", top: y + "px", width: w + "px", height: h + "px",
    });
  }

  const canvas = byId("fx");
  const pen = canvas.getContext("2d");
  function drawAt(time) {
    const index = Math.min(Math.max(Math.round(time * C.fps), 0), C.bar.shares.length - 1);
    const at = C.start + index / C.fps;
    pen.clearRect(0, 0, canvas.width, canvas.height);
    C.flakes.forEach(([x, y, radius, speed]) => {
      const px = ((((x + 0.012 * Math.sin(at * speed + y * 9)) % 1) + 1) % 1) * canvas.width;
      const py = ((y + at * 0.028 * speed) % 1) * canvas.height;
      pen.beginPath();
      pen.fillStyle = "rgba(245,248,255,0.4)";
      pen.arc(px, py, radius, 0, 2 * Math.PI);
      pen.fill();
    });
    byId("warm").style.opacity = 0.75 + 0.25 * Math.sin(at * 4.7) * Math.sin(at * 1.9);
    fill.style.width = Math.max(0, C.bar.shares[index]) * barW + "px";
    fill.style.background = C.bar.lows[index] ? C.bar.low : C.bar.fill;
    if (C.badgeCover) {
      cover.style.transform = "translateY(" + C.badgeCover.bob[index] + "px)";
    }
  }
  window.addEventListener("hf-seek", (event) => drawAt(event.detail.time));
  drawAt(0);

  window.__timelines = window.__timelines || {};
  window.__timelines["root"] = tl;
})();
