// The killer's POV cold open (ADR 0023). Plays the numbers in case.js: it computes no times.
// One paused GSAP timeline holds every move. The puppet's pose per frame comes from Python and
// is drawn on `hf-seek`, like the character scenes (ADR 0011). No Math.random: the same case
// gives the same frames.
(function () {
  const C = window.CASE;
  const hf = window.__hyperframes;
  const vars = hf && hf.getVariables ? hf.getVariables() : {};
  const masked = (vars.mode || "masked") !== "unmasked";
  const still = (vars.qa || "off") === "on"; // the motion check: no camera, no grain
  const tl = gsap.timeline({ paused: true });
  const utils = window.GSAPSceneUtils.make(tl);
  const byId = (id) => document.getElementById(id);
  const at = utils.at;
  const tween = utils.tween;
  const [b0, b1, b2, b3, b4, b5, b6, b7] = C.beats;

  // ----- which beat shows -----
  at("#b0", { visibility: "hidden" }, b0[1]);
  [["#b1", b1], ["#b2", b2], ["#b3", b3], ["#b4", b4]].forEach(([id, beat]) => {
    at(id, { visibility: "visible" }, beat[0]);
    at(id, { visibility: "hidden" }, beat[1]);
  });
  at("#bv", { visibility: "visible" }, b5[0]);
  at("#bv", { visibility: "hidden" }, b7[1]);

  // ----- text: typed one character at a time -----
  const card = byId("card");
  Object.assign(card.style, utils.box(C.cardBox));
  utils.typed(card, C.card);
  at(card, { opacity: 0 }, C.card.end);
  // The card drifts while it is read, so the opening second is never a still (ADR 0008).
  tween(card, { x: 0 }, { x: 48, duration: b0[1] - b0[0], ease: "none" }, b0[0]);
  C.lines.forEach((line) => {
    const el = document.createElement("div");
    el.className = "mono";
    Object.assign(el.style, utils.box(C.textBox), {
      fontSize: C.textPx + "px",
      border: "2px solid " + C.accent,
    });
    byId("lines").appendChild(el);
    utils.typed(el, line);
    at(el, { visibility: "visible" }, line.start);
    at(el, { visibility: "hidden" }, line.end);
  });

  // ----- overlays -----
  C.heartbeats.forEach((time) => {
    tween("#pulse", { opacity: 0 }, { opacity: 0.45, duration: 0.07, ease: "power2.out" }, time);
    tween("#pulse", { opacity: 0.45 }, { opacity: 0, duration: 0.34, ease: "power2.in" }, time + 0.07);
  });
  if (still) {
    at("#grain", { display: "none" }, 0);
  } else {
    // Grain jumps 12 times a second, from a seeded tile.
    const jumps = Math.round(C.total * 12);
    tween("#grain", { x: 0, y: 0 }, { x: 61, y: -47, duration: C.total, ease: "steps(" + jumps + ")" }, 0);
  }
  [b2[0], b3[0]].forEach((cut) => {
    utils.flashEffect(cut, 0.12, 0.3);
  });
  at("#black", { opacity: 1 }, C.cut);
  const title = byId("title");
  Object.assign(title.style, utils.box(C.titleBox), { color: C.accent });
  title.textContent = C.title;
  tween(title, { opacity: 0, scale: 0.82 }, { opacity: 1, scale: 1, duration: 0.45, ease: "back.out(2)" }, C.sting);
  tween(title, { scale: 1 }, { scale: 1.1, duration: C.total - C.sting - 0.45, ease: "none" }, C.sting + 0.45);

  // ----- beat 1: down the hallway -----
  if (!still) {
    tween("#hall", { scale: 1 }, { scale: 1.08, duration: b1[1] - b1[0], ease: "power1.inOut" }, b1[0]);
    tween("#sconces", { scale: 1 }, { scale: 1.08, duration: b1[1] - b1[0], ease: "power1.inOut" }, b1[0]);
    tween("#far", { scale: 1 }, { scale: 1.16, duration: b1[1] - b1[0], ease: "power1.inOut" }, b1[0]);
  }
  C.flicker.forEach(([time, level], i) => {
    at(i % 2 ? "#sconceR" : "#sconceL", { opacity: level }, time);
  });
  const target = byId("target");
  Object.assign(target.style, { height: C.walk.height + "px", left: C.walk.from + "px", top: C.walk.top + "px" });
  tween(target, { x: 0 }, { x: C.walk.to - C.walk.from, duration: C.walk.duration, ease: "power1.inOut" }, b1[0] + 0.2);
  C.walk.bobs.forEach((time) => {
    tween(target, { y: 0 }, { y: -7, duration: 0.17, ease: "power2.out" }, time);
    tween(target, { y: -7 }, { y: 0, duration: 0.17, ease: "power2.in" }, time + 0.17);
  });
  tween(target, { opacity: 1 }, { opacity: 0, duration: 0.35, ease: "power2.in" }, b1[0] + 0.2 + C.walk.duration - 0.1);
  tween("#door", { scaleX: 0.14 }, { scaleX: 1, duration: 0.5, ease: "power3.in" }, C.doorShut - 0.5);
  document.querySelectorAll(masked ? ".colour" : ".dark").forEach((el) => {
    el.style.display = "none";
  });
  const pick = (id) => byId(masked ? id : id + "C");
  ["shoulder", "hands2", "handL4", "handR4"].forEach((id) => {
    [byId(id), byId(id + "C")].forEach((el) => Object.assign(el.style, place(C.layers[id])));
  });
  const shoulder = pick("shoulder");
  C.breaths.forEach((time) => {
    tween(shoulder, { y: 0 }, { y: -10, duration: 0.8, ease: "power2.inOut" }, time);
    tween(shoulder, { y: -10 }, { y: 0, duration: 0.8, ease: "power2.inOut" }, time + 0.8);
  });

  // ----- beat 2: caught in a bright doorway -----
  tween("#doorpanel", { scaleX: 1 }, { scaleX: 0.06, duration: 1.4, ease: "power2.inOut" }, b2[0] + 0.3);
  tween("#doorlight", { opacity: 0 }, { opacity: 1, duration: 1.4, ease: "power2.inOut" }, b2[0] + 0.3);
  // After the door opens, the outline steps into the light and the light breathes.
  tween("#visitor", { scale: 1 }, { scale: 1.14, transformOrigin: "50% 100%", duration: b2[1] - b2[0] - 1.7, ease: "power1.in" }, b2[0] + 1.7);
  [0, 1, 2].forEach((i) => {
    const start = b2[0] + 1.7 + i * 1.2;
    tween("#doorlight", { opacity: 1 }, { opacity: 0.72, duration: 0.6, ease: "sine.inOut" }, start);
    tween("#doorlight", { opacity: 0.72 }, { opacity: 1, duration: 0.6, ease: "sine.inOut" }, start + 0.6);
  });
  const hands2 = pick("hands2");
  tween(hands2, { y: 260 }, { y: 0, duration: 0.9, ease: "power3.out" }, b2[0] + 0.1);
  C.trembles2.forEach(([time, dx]) => {
    tween(hands2, { x: 0 }, { x: dx, duration: 0.05, ease: "none" }, time);
  });
  if (!still) {
    tween("#cam2", { scale: 1 }, { scale: 1 + C.snapZoom, duration: C.snapFrames / C.fps, ease: "power3.out" }, C.snap);
  }

  // ----- beat 3: the cut to colour -----
  if (!still) {
    C.shake.forEach(([dx, dy], i) => at("#cam3", { x: dx, y: dy }, b3[0] + i / C.fps));
    at("#cam3", { x: 0, y: 0 }, b3[0] + C.shake.length / C.fps);
    tween("#cam3", { rotation: 0, scale: 1.02 }, { rotation: C.dutch, scale: 1.06, duration: b3[1] - b3[0], ease: "power2.out" }, b3[0]);
  }
  tween("#bottle", { x: 0, rotation: 0 }, { x: 430, rotation: 600, duration: 1.9, ease: "power3.out" }, b3[0]);
  // The bottle rocks to rest after its roll.
  [10, -7, 5, -3].forEach((angle, i) => {
    tween("#bottle", { rotation: 600 + (i ? [10, -7, 5, -3][i - 1] : 0) }, { rotation: 600 + angle, duration: 0.4, ease: "sine.inOut" }, b3[0] + 1.9 + i * 0.4);
  });
  tween("#shadow3", { scaleX: 0.9, x: 0 }, { scaleX: 1.25, x: -60, duration: b3[1] - b3[0], ease: "power1.inOut" }, b3[0]);
  tween("#curtainL", { skewX: -2 }, { skewX: 2.5, duration: b3[1] - b3[0], ease: "sine.inOut" }, b3[0]);
  tween("#curtainR", { skewX: 2 }, { skewX: -2.5, duration: b3[1] - b3[0], ease: "sine.inOut" }, b3[0]);
  motes("dust3", C.dust3, b3);
  C.smoke.forEach(([time, x]) => {
    const puff = document.createElement("div");
    puff.className = "mote";
    Object.assign(puff.style, { left: "922px", top: "640px", width: "26px", height: "26px",
      background: "rgba(200, 200, 210, 0.5)", filter: "blur(6px)", opacity: 0 });
    byId("smoke").appendChild(puff);
    tween(puff, { x: 0, y: 0, opacity: 0.75, scale: 0.6 }, { x: x, y: -170, opacity: 0, scale: 2.4, duration: 1.4, ease: "power1.out" }, time);
  });

  // ----- beat 4: standing over what happened, a lamp swinging -----
  if (!still) {
    tween("#cam4", { y: -80, scale: 1.1 }, { y: 0, scale: 1.03, duration: b4[1] - b4[0], ease: "power2.inOut" }, b4[0]);
  }
  C.swings.forEach(([time, angle, length]) => {
    tween("#lamp", { rotation: -angle }, { rotation: angle, duration: length, ease: "sine.inOut" }, time);
    tween("#shadow4", { skewX: angle * 1.8 }, { skewX: -angle * 1.8, duration: length, ease: "sine.inOut" }, time);
  });
  motes("dust4", C.dust4, b4);
  const handL = pick("handL4");
  const handR = pick("handR4");
  // Masked, the arms are near-black on a dark room. A grey rim copy behind each, as in beats 5
  // to 7, lets them read as arms. saturate(0) keeps the sleeve colour hidden.
  const rimL = byId("handL4rim");
  const rimR = byId("handR4rim");
  Object.assign(rimL.style, place(C.layers.handL4));
  Object.assign(rimR.style, place(C.layers.handR4));
  [rimL, rimR].forEach((rim) => {
    Object.assign(rim.style, { filter: "blur(2px) saturate(0) brightness(1.7)", opacity: 0.55,
      display: masked ? "block" : "none" });
  });
  // Each rim leans toward its light: the lamp for the right-screen arm, the candle for the left.
  const rimMargin = { x: C.rimPx, y: -C.rimPx * 0.6 };
  rimL.style.translate = -rimMargin.x + "px " + rimMargin.y + "px";
  rimR.style.translate = rimMargin.x + "px " + rimMargin.y + "px";
  // The candle sits in the right hand's grip and swings with that hand's twitches.
  const candle = byId("candle4");
  const grip = C.layers.handR4.grip;
  const pivot = { x: C.layers.handR4.x + C.layers.handR4.w / 2, y: C.layers.handR4.y };
  Object.assign(candle.style, { left: grip.x + "px", top: grip.y + "px",
    transformOrigin: pivot.x - grip.x + "px " + (pivot.y - grip.y) + "px" });
  [handL, handR, rimL, rimR].forEach((hand) => { hand.style.transformOrigin = "50% 0"; });
  C.twitches.forEach(([time, angle], i) => {
    const moving = i % 2 ? [handR, rimR, candle] : [handL, rimL];
    tween(moving, { rotation: 0 }, { rotation: angle, duration: 0.09, ease: "power2.out" }, time);
    tween(moving, { rotation: angle }, { rotation: 0, duration: 0.22, ease: "power2.inOut" }, time + 0.09);
  });
  let shake = 0;
  C.candleTremble.forEach(([time, offset]) => {
    tween("#candle4shake", { x: shake }, { x: offset, duration: 0.06, ease: "sine.inOut" }, time);
    shake = offset;
  });
  C.candleFlicker.forEach(([time, level]) => {
    at("#flame4", { opacity: level, scaleY: 0.85 + 0.15 * level }, time);
    at("#candleGlow4", { opacity: level }, time);
    if (masked) at(rimR, { opacity: 0.4 + 0.25 * level }, time);
  });

  // ----- beats 5 to 7: the void -----
  const P = C.puppet;
  const holders = masked ? ["rimL", "rimR", "mainDark"] : ["rimL", "rimR", "mainColour"];
  byId(masked ? "mainColourw" : "mainDarkw").style.display = "none";
  const parts = {};
  holders.forEach((id) => {
    const holder = byId(id);
    Object.assign(holder.style, { left: P.box.x + "px", top: P.box.y + "px", transform: "scale(" + P.scale + ")" });
    parts[id] = Array.from(holder.querySelectorAll("img.part"));
  });
  const shade = byId("shade");
  Object.assign(shade.style, { left: P.shade.x + "px", top: P.shade.y + "px", zIndex: 999,
    transformOrigin: -P.shade.x + "px " + -P.shade.y + "px", display: masked ? "block" : "none" });
  byId("rimLw").style.transform = "translate(" + -C.rimPx + "px," + -C.rimPx * 0.6 + "px)";
  byId("rimRw").style.transform = "translate(" + C.rimPx + "px," + -C.rimPx * 0.6 + "px)";
  ["#rimLw", "#rimRw"].forEach((id) => {
    tween(id, { filter: "blur(2px) saturate(0) brightness(1.7)", opacity: 0.55 },
      { filter: "blur(2px) saturate(1) brightness(1)", opacity: 0.95, duration: b7[1] - C.grinStart, ease: "power2.in" }, C.grinStart);
  });
  at(["#rimLw", "#rimRw"], { filter: "blur(2px) saturate(0) brightness(1.7)", opacity: 0.55 }, b5[0]);
  const glint = byId("glint");
  Object.assign(glint.style, { left: P.glint.x - 20 + "px", top: P.glint.y - 20 + "px" });
  C.glints.forEach((time) => {
    tween(glint, { opacity: 0, scale: 0.2, rotation: 0 }, { opacity: 1, scale: 1, rotation: 45, duration: 0.18, ease: "power2.out" }, time);
    tween(glint, { opacity: 1, scale: 1 }, { opacity: 0, scale: 0.3, duration: 0.3, ease: "power2.in" }, time + 0.18);
  });
  if (!still) {
    tween("#camv", { scale: 1 }, { scale: 1 + C.pushIn, duration: b7[1] - C.grinStart, ease: "power2.in" }, C.grinStart);
  }
  const hidden = new Set(masked ? P.hidden : []);
  function drawPuppet(time) {
    const index = Math.min(Math.max(Math.round(time * C.fps) - P.first, 0), P.frames.length - 1);
    const frame = P.frames[index];
    Object.values(parts).forEach((imgs) => {
      imgs.forEach((img) => { img.style.display = "none"; });
      frame.s.forEach((part, order) => {
        if (hidden.has(part)) return;
        const img = imgs[part];
        img.style.display = "block";
        img.style.zIndex = order;
        img.style.transform = "matrix(" + frame.m[order].join(",") + ")";
      });
    });
    shade.style.transform = "matrix(" + frame.h.join(",") + ")";
  }
  window.addEventListener("hf-seek", (event) => drawPuppet(event.detail.time));
  drawPuppet(0);

  // ----- helpers -----
  function place(layer) {
    return { left: layer.x + "px", top: layer.y + "px", width: layer.w + "px", height: layer.h + "px" };
  }
  function motes(id, list, beat) {
    const holder = byId(id);
    list.forEach(([x, y, size, dx, dy]) => {
      const mote = document.createElement("div");
      mote.className = "mote";
      Object.assign(mote.style, { left: x + "px", top: y + "px", width: size + "px", height: size + "px" });
      holder.appendChild(mote);
      tween(mote, { x: 0, y: 0 }, { x: dx, y: dy, duration: beat[1] - beat[0], ease: "sine.inOut" }, beat[0]);
    });
  }

  window.__timelines = window.__timelines || {};
  window.__timelines["root"] = tl;
})();
