// One moment (ADR 0028). Everything is drawn from `moment-data.js` on `hf-seek`: the camera of
// each shot, the rig's parts, the particles and the light. GSAP plays the flashes and the
// discovery cut-in. Nothing reads the clock and nothing is random.
(function () {
  const C = window.MOMENT_DATA;
  const tl = gsap.timeline({ paused: true });
  const utils = window.GSAPSceneUtils.make(tl);
  const byId = (id) => document.getElementById(id);
  const W = C.width;
  const H = C.height;
  const make = (tag, className, parent) => {
    const el = document.createElement(tag);
    if (className) el.className = className;
    parent.appendChild(el);
    return el;
  };

  // One world per shot: its plate and its own copy of the actors, so a dissolve blends both.
  const worlds = C.plates.map((plate) => {
    const world = make("div", "world", byId("shots"));
    make("img", "", world).src = "assets/" + plate;
    const actors = C.actors.map((actor) => {
      const ground = make("div", "ground", world);
      const holder = make("div", "actor", world);
      const rig = make("div", "rig", holder);
      rig.style.width = actor.width + "px";
      rig.style.height = actor.height + "px";
      const parts = actor.sources.map((source) => {
        const img = make("img", "", rig);
        img.src = "assets/" + source;
        img.style.width = actor.width + "px";
        img.style.height = actor.height + "px";
        return img;
      });
      return { ground, rig, parts };
    });
    return { world, actors };
  });

  function drawActor(view, actor, state) {
    if (!state) {
      view.rig.style.display = view.ground.style.display = "none";
      return;
    }
    view.rig.style.display = view.ground.style.display = "block";
    const scale = actor.scale;
    const flip = actor.mirror ? -1 : 1;
    view.rig.style.opacity = state.o;
    view.rig.style.transform =
      "translate(" + (state.x - (flip * actor.width * scale) / 2) + "px," +
      (state.y - actor.height * scale) + "px) scale(" + flip * scale + "," + scale + ")";
    const reach = actor.width * scale * 0.42;
    Object.assign(view.ground.style, {
      left: state.x - reach + "px",
      top: state.ground - 26 + "px",
      width: reach * 2 + "px",
      height: "52px",
      opacity: state.o,
    });
    view.parts.forEach((part) => (part.style.display = "none"));
    state.p.forEach(([layer, matrix], order) => {
      const part = view.parts[layer];
      part.style.display = "block";
      part.style.zIndex = order;
      part.style.transform = "matrix(" + matrix.join(",") + ")";
    });
  }

  const canvas = byId("fx");
  const pen = canvas.getContext("2d");
  function drawParticles(time) {
    pen.clearRect(0, 0, W, H);
    const turn = (2 * Math.PI * time) / C.seconds;
    C.particles.forEach((dot) => {
      const drift = Math.sin(turn * dot.speed + dot.phase);
      let x = dot.x + 0.02 * drift;
      let y = dot.y + 0.015 * Math.cos(turn * dot.speed + dot.phase);
      if (dot.kind === "snow") y = dot.y + time * 0.07 * dot.speed;
      if (dot.kind === "rain") y = dot.y + time * 0.9;
      if (dot.kind === "smoke") y = dot.y - time * 0.04;
      x = ((x % 1) + 1) % 1;
      y = ((y % 1) + 1) % 1;
      pen.beginPath();
      if (dot.kind === "rain") {
        pen.strokeStyle = "rgba(200,215,235,0.45)";
        pen.moveTo(x * W, y * H);
        pen.lineTo(x * W - 6, y * H + 26);
        pen.stroke();
        return;
      }
      const radius = dot.kind === "smoke" ? 90 : dot.r;
      pen.fillStyle =
        dot.kind === "snow" ? "rgba(245,248,255,0.8)"
          : dot.kind === "smoke" ? "rgba(190,190,190,0.07)"
            : "rgba(255,240,205," + (0.35 + 0.3 * drift * drift) + ")";
      pen.arc(x * W, y * H, radius, 0, 2 * Math.PI);
      pen.fill();
    });
  }

  function drawLight(time) {
    const turn = (2 * Math.PI * time) / C.seconds;
    const effects = C.effects;
    const flicker = effects.flicker || 0;
    const level = 0.5 + 0.5 * Math.sin(turn * 7) * Math.sin(turn * 3 + 1);
    byId("dark").style.opacity = 0.35 * flicker * level;
    // A reaction: the candle light jumps and settles.
    const jump = C.reactions.reduce((best, at) => {
      const since = time - at;
      return since >= 0 && since < 1.2 ? Math.max(best, 1 - since / 1.2) : best;
    }, 0);
    byId("warm").style.opacity =
      0.25 + 0.2 * (effects.light_pool || 0) + 0.12 * Math.sin(time * 5.3) * Math.sin(time * 2.1) +
      0.5 * jump;
    byId("sweep").style.opacity = effects.lamp_swing || 0;
    byId("sweep").style.transform = "translateX(" + Math.sin(turn * 2) * W * 0.05 + "px)";
    byId("vignette").style.opacity = effects.vignette || 0;
    const shadow = byId("shadow");
    shadow.style.opacity = effects.shadow_cross || 0;
    shadow.style.transform = "translateX(" + (0.5 + 0.5 * Math.sin(turn)) * (W - 320) + "px)";
  }

  // The cut-in: a slanted panel slides in with the surprised face, holds, and leaves.
  if (C.cutIn) {
    const cut = byId("cut");
    const [safeX, safeY, safeW] = C.safe;
    const width = Math.round(safeW * 0.5);
    const height = 300;
    Object.assign(cut.style, {
      left: safeX + safeW - width + "px",
      top: safeY + 40 + "px",
      width: width + "px",
      height: height + "px",
      clipPath: "polygon(9% 0, 100% 0, 91% 100%, 0 100%)",
      background: "#fff",
      padding: "0",
    });
    const rays = cut.querySelector(".rays");
    rays.style.background =
      "repeating-conic-gradient(from 0deg, " + C.accent + " 0deg 7deg, #7d0a1e 7deg 14deg)";
    rays.style.inset = "8px";
    const face = cut.querySelector("img");
    face.src = "assets/cut-in.png";
    const at = C.cutIn.at - C.start;
    const end = at + C.cutIn.seconds;
    utils.at(cut, { display: "block" }, Math.max(0, at));
    utils.tween(cut, { x: 500, opacity: 0 },
      { x: 0, opacity: 1, duration: 0.22, ease: "power3.out" }, at);
    utils.tween(face, { scale: 1.0 }, { scale: 1.08, duration: C.cutIn.seconds, ease: "none" }, at);
    utils.tween(cut, { x: 0 }, { x: -60, duration: 0.2, ease: "power1.in" }, end - 0.2);
    utils.at(cut, { display: "none" }, end);
  }
  C.reactions.forEach((at) => utils.flashEffect(at - C.start, 0.06, 0.25, 0.4));
  C.transitions.forEach((kind, index) => {
    if (kind !== "flash") return;
    const end = C.shots.findIndex((frame) => frame.views[0][0] === index + 1);
    if (end > 0) utils.flashEffect(end / C.fps, 0.08, 0.2, 0.9);
  });

  function drawAt(time) {
    const index = Math.min(Math.max(Math.round(time * C.fps), 0), C.shots.length - 1);
    const shot = C.shots[index];
    worlds.forEach((entry) => (entry.world.style.display = "none"));
    shot.views.forEach(([number, zoom, cx, cy], order) => {
      const entry = worlds[number];
      entry.world.style.display = "block";
      entry.world.style.zIndex = order + 1;
      entry.world.style.opacity =
        order === 1 && C.transitions[shot.views[0][0]] === "dissolve" ? shot.mix
          : order === 1 ? (shot.mix > 0.5 ? 1 : 0) : 1;
      entry.world.style.transform =
        "translate(" + W / 2 + "px," + H / 2 + "px) scale(" + zoom + ") translate(" +
        -cx * W + "px," + -cy * H + "px)";
      entry.actors.forEach((view, actorIndex) => {
        drawActor(view, C.actors[actorIndex], C.actors[actorIndex].frames[index]);
      });
    });
    const at = C.start + index / C.fps;
    drawParticles(at);
    drawLight(at);
  }
  window.addEventListener("hf-seek", (event) => drawAt(event.detail.time));
  drawAt(0);

  window.__timelines = window.__timelines || {};
  window.__timelines["root"] = tl;
})();
