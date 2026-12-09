/*
  BookstoreGUI.js  (part of 4.1 BookstoreGUI)
  The screens of the bookstore. Each show...() function draws one screen.
  When the user clicks something, we send a request to BookstoreGUI.py with fetch(),
  and it calls the right class.
*/
"use strict";

const $ = (selector, parent = document) => parent.querySelector(selector);
const view = $("#view");                       // the main area where each screen is drawn
let ME = { userType: "VS", loggedIn: false };  // who is logged in (starts as a visitor)
let STATUS = { ollama: false, suSetupNeeded: [] };

/* small helpers */

// makes text safe to put inside HTML
function esc(text) {
  const replace = { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" };
  return String(text ?? "").replace(/[&<>"']/g, c => replace[c]);
}

function money(n) {
  return "$" + Number(n).toFixed(2);
}

function year(y) {
  return Number(y) < 0 ? `${-y} BC` : y;
}

function stars(rating) {
  const full = Math.round(rating);
  return "★".repeat(full) + "☆".repeat(5 - full);
}

function sleep(ms) {
  return new Promise(resolve => setTimeout(resolve, ms));
}

// sends a request to the server and returns its JSON answer
async function api(path, options = {}) {
  const request = { method: "GET", headers: {} };
  if (options.body) {                     // JSON data
    request.method = "POST";
    request.body = JSON.stringify(options.body);
    request.headers["Content-Type"] = "application/json";
  }
  if (options.form) {                     // a form with a file (cover picture, search picture)
    request.method = "POST";
    request.body = options.form;
  }

  let data;
  try {
    const response = await fetch(path, request);
    data = await response.json();
  } catch (e) {
    data = { ok: false, error: "Can't reach the bookstore server. Is BookstoreGUI.py still running?" };
  }

  // show which class methods ran in the bar at the bottom
  if (data.trace && data.trace.length) {
    $("#trace").textContent = data.trace.map(t => t + "()").join(" → ");
  }
  // every answer says who is logged in; redraw the top bar if that changed
  if (data.me) {
    const changed = data.me.userID !== ME.userID || data.me.userType !== ME.userType;
    ME = data.me;
    if (changed) drawNav();
  }
  // a fine or warning can suspend the account, which logs the user out
  if (data.loggedOut) {
    toast(data.error, "bad");
    location.hash = "#/";
  }
  return data;
}

// a small pop-up message at the bottom of the screen
let toastTimer;
function toast(text, kind = "good") {
  let box = $(".toast");
  if (!box) {
    box = document.createElement("div");
    document.body.appendChild(box);
  }
  box.className = `toast msg ${kind}`;
  box.textContent = text;
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => box.remove(), 5000);
}

function msgBox(text, kind) {
  return text ? `<div class="msg ${kind}">${esc(text)}</div>` : "";
}

const TYPE_NAME = { VS: "Visitor", RC: "Registered", VC: "VIP", SU: "Super-user" };

// the top bar: links change with the user type
function drawNav() {
  let html = `<a class="btn ghost" href="#/">Home</a>`;
  if (ME.userType === "RC" || ME.userType === "VC") html += `<a class="btn ghost" href="#/account">My account</a>`;
  if (ME.userType === "SU") html += `<a class="btn ghost" href="#/admin">Admin panel</a>`;

  if (ME.loggedIn) {
    const pillClass = ME.userType === "VC" ? "vc" : ME.userType === "SU" ? "su" : "";
    const balance = ME.userType === "RC" || ME.userType === "VC" ? `<span>${money(ME.balance)}</span>` : "";
    html += `<span class="who">${esc(ME.name)} <span class="pill ${pillClass}">${TYPE_NAME[ME.userType]}</span> ${balance}</span>
             <button class="btn" id="logout">Log out</button>`;
  } else {
    html += `<a class="btn" href="#/login">Log in</a><a class="btn primary" href="#/register">Register</a>`;
  }
  $("#nav").innerHTML = html;

  const logoutButton = $("#logout");
  if (logoutButton) {
    logoutButton.onclick = async () => {
      await api("/api/logout", { body: {} });
      toast("Logged out");
      location.hash = "#/";
      route();
    };
  }
  // underline the link of the page we are on
  document.querySelectorAll("#nav a.btn.ghost").forEach(link => {
    const here = link.getAttribute("href") === (location.hash || "#/");
    link.setAttribute("aria-current", here ? "page" : "false");
  });
}

// one book "card" (cover, title, author, price, stars)
function bookCard(b) {
  return `<a class="card" href="#/book/${b.bookID}" style="color:inherit;text-decoration:none">
    <img class="cover-img" src="${b.cover}" alt="Cover of ${esc(b.title)}" loading="lazy">
    <div class="meta">
      <span class="t">${esc(b.title)}</span>
      <span class="small muted">${esc(b.author)}, ${year(b.year)}</span>
      <span class="small">${money(b.price)} <span class="stars">${b.ratingCount ? stars(b.rating) : ""}</span></span>
    </div></a>`;
}

/* camera + face models
   The face models run here in the browser (face-api library). They find the face,
   its 68 landmark points, a 128-number "face fingerprint" and expression scores.
   Only those numbers are sent to the server, never the picture. */
let stream = null;        // the open camera
let modelsReady = null;   // the face models load once

function stopMedia() {
  if (stream) {
    stream.getTracks().forEach(track => track.stop());
    stream = null;
  }
}

function loadModels() {
  if (!modelsReady) {
    const nets = faceapi.nets;
    modelsReady = Promise.all([
      nets.ssdMobilenetv1.loadFromUri("/static/models"),      // finds the face
      nets.faceLandmark68Net.loadFromUri("/static/models"),   // 68 points (eyes, nose, mouth)
      nets.faceRecognitionNet.loadFromUri("/static/models"),  // 128-number fingerprint
      nets.faceExpressionNet.loadFromUri("/static/models"),   // happy / sad / angry / ...
    ]);
  }
  return modelsReady;
}

async function startCamera(video, hint) {
  hint.textContent = "Starting camera...";
  try {
    stream = await navigator.mediaDevices.getUserMedia({ video: { width: 640, height: 480 }, audio: false });
  } catch (e) {
    hint.textContent = "Camera blocked. Allow camera access for this page (or use voice).";
    return false;
  }
  video.srcObject = stream;
  await video.play();
  hint.textContent = "Loading face models...";
  await loadModels();
  hint.textContent = "Camera ready. Look at the camera.";
  return true;
}

// FaceRecognizer.detectFace() from the pseudocode, done in the browser
async function scanOnce(video) {
  const options = new faceapi.SsdMobilenetv1Options({ minConfidence: 0.5 });
  return faceapi.detectSingleFace(video, options)
    .withFaceLandmarks()
    .withFaceExpressions()
    .withFaceDescriptor();
}

// looks at a few frames and averages them, so one blurry frame doesn't matter
async function scanFace(video, framesWanted = 3) {
  const found = [];
  for (let tries = 0; tries < framesWanted * 3 && found.length < framesWanted; tries++) {
    const face = await scanOnce(video);
    if (face) found.push(face);
    await sleep(150);
  }
  if (found.length === 0) return null;

  const descriptor = new Array(128).fill(0);
  const expressions = {};
  for (const face of found) {
    for (let i = 0; i < 128; i++) descriptor[i] += face.descriptor[i] / found.length;
    for (const [name, score] of Object.entries(face.expressions)) {
      expressions[name] = (expressions[name] || 0) + score / found.length;
    }
  }
  return { descriptor, expressions };
}

// small picture shown under the camera after "Take picture" (only on screen, not sent)
function snapshot(video, canvas) {
  canvas.width = 160;
  canvas.height = 120;
  canvas.getContext("2d").drawImage(video, 0, 0, 160, 120);
}

/* microphone -> WAV file
   Records the microphone for a few seconds and turns it into a 16 kHz WAV file,
   which the server's VoiceRecognizer reads. */
async function recordWav(seconds, onTick, meter) {
  const mic = await navigator.mediaDevices.getUserMedia({ audio: { channelCount: 1 } });
  const audio = new AudioContext();
  const source = audio.createMediaStreamSource(mic);
  const recorder = audio.createScriptProcessor(4096, 1, 1);
  const pieces = [];

  recorder.onaudioprocess = event => {
    const sound = event.inputBuffer.getChannelData(0);
    pieces.push(new Float32Array(sound));
    if (meter) {                                   // the green loudness bar
      let loudest = 0;
      for (let i = 0; i < sound.length; i += 16) loudest = Math.max(loudest, Math.abs(sound[i]));
      meter.style.width = Math.min(100, loudest * 180) + "%";
    }
  };
  source.connect(recorder);
  recorder.connect(audio.destination);

  for (let s = seconds; s > 0; s--) {              // countdown
    if (onTick) onTick(s);
    await sleep(1000);
  }

  recorder.disconnect();
  source.disconnect();
  mic.getTracks().forEach(track => track.stop());
  const rate = audio.sampleRate;
  await audio.close();
  if (meter) meter.style.width = "0";

  // glue the pieces together into one long list of samples
  const length = pieces.reduce((total, p) => total + p.length, 0);
  const samples = new Float32Array(length);
  let offset = 0;
  for (const p of pieces) {
    samples.set(p, offset);
    offset += p.length;
  }
  return makeWav(toRate16k(samples, rate));
}

// the mic records at 44.1 or 48 kHz; we average groups of samples to get 16 kHz
function toRate16k(samples, rate) {
  const step = rate / 16000;
  const out = new Float32Array(Math.floor(samples.length / step));
  for (let i = 0; i < out.length; i++) {
    const start = Math.floor(i * step);
    const end = Math.min(samples.length, Math.floor((i + 1) * step));
    let sum = 0;
    for (let j = start; j < end; j++) sum += samples[j];
    out[i] = sum / Math.max(1, end - start);
  }
  return out;
}

// builds a standard WAV file: a 44-byte header, then each sample as a 16-bit number
function makeWav(samples) {
  const rate = 16000;
  const bytes = new DataView(new ArrayBuffer(44 + samples.length * 2));
  const text = (pos, str) => { for (let i = 0; i < str.length; i++) bytes.setUint8(pos + i, str.charCodeAt(i)); };

  text(0, "RIFF");  bytes.setUint32(4, 36 + samples.length * 2, true);
  text(8, "WAVE");  text(12, "fmt ");
  bytes.setUint32(16, 16, true);         // size of the format part
  bytes.setUint16(20, 1, true);          // plain PCM audio
  bytes.setUint16(22, 1, true);          // 1 channel (mono)
  bytes.setUint32(24, rate, true);       // samples per second
  bytes.setUint32(28, rate * 2, true);   // bytes per second
  bytes.setUint16(32, 2, true);          // bytes per sample
  bytes.setUint16(34, 16, true);         // bits per sample
  text(36, "data"); bytes.setUint32(40, samples.length * 2, true);

  for (let i = 0; i < samples.length; i++) {
    const s = Math.max(-1, Math.min(1, samples[i]));
    bytes.setInt16(44 + i * 2, s * 32767, true);
  }

  // turn the bytes into base64 text so we can send them inside JSON
  const raw = new Uint8Array(bytes.buffer);
  let binary = "";
  for (let i = 0; i < raw.length; i += 32768) {
    binary += String.fromCharCode.apply(null, raw.subarray(i, i + 32768));
  }
  return "data:audio/wav;base64," + btoa(binary);
}

const PHRASE = "“Hi, this is me, and I love reading books.”";

/* pages */
// showHomePage(): greeting for the mood, the top 3 books, search and browse (pseudocode 4.1)
async function showHomePage() {
  const d = await api("/api/home");
  const opts = (list, label) => `<option value="Any">${label}</option>` + list.map(x => `<option>${esc(x)}</option>`).join("");
  view.innerHTML = `
    ${d.greeting ? `<div class="greet">${esc(d.greeting)} <span class="pill">mood: ${esc(ME.emotion)}</span></div>` : ""}
    <section class="panel">
      <div class="section-h"><h2>${ME.loggedIn && ME.userType !== "SU" ? "Top 3 picks for you" : "Top 3 books"}</h2><span class="small muted">${esc(d.why)}</span></div>
      <div class="cards">${d.top3.map(bookCard).join("")}</div>
    </section>
    <section class="panel">
      <div class="section-h"><h2>Find a book</h2></div>
      <form class="row" id="kw"><input type="text" class="grow" id="q" placeholder="Search by keywords (title, author, topic...)" aria-label="Keywords">
        <button class="btn primary">Search</button>
        <label class="btn" style="display:inline-flex;gap:6px">Search by picture<input type="file" id="pic" accept="image/png,image/jpeg" hidden></label></form>
      <div class="filters" style="margin-top:10px">
        <select id="cat" aria-label="Category">${opts(d.categories, "Any category")}</select>
        <select id="auth" aria-label="Author">${opts(d.authors, "Any author")}</select>
        <input type="number" id="yf" placeholder="Year from" aria-label="Year from">
        <input type="number" id="yt" placeholder="Year to" aria-label="Year to">
        <button class="btn" id="browse">Browse</button>
      </div>
      <div id="results" style="margin-top:14px"></div>
    </section>`;
  const show = (r, title) => {
    $("#results").innerHTML = !r.ok ? msgBox(r.error, "bad")
      : r.books.length ? `<p class="small muted">${esc(title)}: ${r.books.length} book(s)</p><div class="cards many">${r.books.map(bookCard).join("")}</div>`
      : msgBox(r.message || "No books found", "warn");
  };
  $("#kw").onsubmit = async e => { e.preventDefault(); show(await api("/api/search?q=" + encodeURIComponent($("#q").value)), "Search results"); };
  $("#browse").onclick = async () => {
    const p = new URLSearchParams({ category: $("#cat").value, author: $("#auth").value, from: $("#yf").value, to: $("#yt").value });
    show(await api("/api/books?" + p), "Browse results");
  };
  $("#pic").onchange = async e => {
    const f = e.target.files[0]; if (!f) return;
    const fd = new FormData(); fd.append("image", f);
    $("#results").innerHTML = `<p class="muted small">Matching your picture...</p>`;
    show(await api("/api/search/image", { form: fd }), "Picture matches");
    e.target.value = "";
  };
  show(await api("/api/books?category=Any"), "All books");
}

// showBookPage(bookID): book info, weighted rating, Buy button, rating form, comments
async function showBookPage(id) {
  const d = await api("/api/book/" + id);
  if (!d.ok) { view.innerHTML = msgBox(d.error, "bad"); return; }
  const b = d.book;
  const listBadge = d.onList ? `<span class="badge-list ${d.onList}">${d.onList} list</span>` : "";
  let buy = "";
  if (d.canBuy) {
    buy = `<div class="row">
      ${ME.userType === "VC" ? `<span><s class="muted">${money(b.price)}</s> <b>${money(d.yourPrice)}</b> <span class="pill vc">VIP 10% off</span></span>` : `<b>${money(b.price)}</b>`}
      <button class="btn primary" id="buy">Buy</button><span class="small muted">Balance ${money(ME.balance)}</span></div>`;
  } else if (ME.userType === "SU") {
    buy = `<p class="small muted">${money(b.price)}. The super-user can't buy books.</p>`;
  } else {
    buy = `<p class="small">${money(b.price)}. <a href="#/login">Log in</a> or <a href="#/register">register</a> to buy.</p>`;
  }
  view.innerHTML = `
    <p><a href="#/" class="small">← Back</a></p>
    <section class="panel book">
      <img class="cover-img" src="${b.cover}" alt="Cover of ${esc(b.title)}">
      <div class="stack" style="gap:10px">
        <h2 style="font-size:26px">${esc(b.title)}</h2>
        <div class="muted">${esc(b.author)}, ${year(b.year)} · ${esc(b.category)}</div>
        <div><span class="stars">${stars(b.rating)}</span> <span class="small muted">${b.rating ? b.rating.toFixed(2) : "No ratings"} (${b.ratingCount} rating${b.ratingCount === 1 ? "" : "s"}, buyers count double)</span> ${listBadge}</div>
        <p>${esc(b.description)}</p>
        ${buy}
        ${d.owned && b.read ? `<a class="btn" href="${b.read}" target="_blank" rel="noopener">Read it free on Project Gutenberg ↗</a>` : ""}
        <div id="buyMsg"></div>
      </div>
    </section>
    <section class="panel">
      <div class="section-h"><h2>Rate this book</h2></div>
      <div class="starpick" id="pick">${[1, 2, 3, 4, 5].map(n => `<button type="button" data-n="${n}" aria-label="${n} stars">★</button>`).join("")}</div>
      <textarea id="comment" rows="3" style="width:100%;margin-top:8px" placeholder="Your comment (taboo words are replaced with *)"></textarea>
      <div class="row" style="margin-top:8px"><button class="btn primary" id="rate">Submit rating</button><span class="small muted">${ME.loggedIn ? "" : "Posting as a visitor"}</span></div>
      <div id="rateMsg" style="margin-top:8px"></div>
      <h3 style="margin-top:16px;font-size:17px">Comments</h3>
      ${d.comments.length ? d.comments.map(c => `<div class="comment"><span class="stars">${stars(c.stars)}</span>
        <b class="small">${esc(c.user)}</b> ${c.purchaser ? `<span class="pill">bought it</span>` : ""}<div>${esc(c.comment) || '<span class="muted small">(no comment)</span>'}</div></div>`).join("")
        : `<p class="muted small">No comments yet.</p>`}
    </section>`;
  let picked = 0;
  view.querySelectorAll("#pick button").forEach(btn => btn.onclick = () => {
    picked = +btn.dataset.n;
    view.querySelectorAll("#pick button").forEach(x => x.classList.toggle("on", +x.dataset.n <= picked));
  });
  $("#rate").onclick = async () => {
    const r = await api(`/api/book/${id}/rate`, { body: { stars: picked, comment: $("#comment").value } });
    if (r.ok) { toast(r.message); showBookPage(id); }
    else $("#rateMsg").innerHTML = msgBox(r.error, r.blocked ? "bad" : "warn");
  };
  const bb = $("#buy");
  if (bb) bb.onclick = async () => {
    bb.disabled = true;
    const r = await api(`/api/book/${id}/buy`, { body: {} });
    if (r.ok) { toast(r.message); drawNav(); showBookPage(id); }
    else { $("#buyMsg").innerHTML = msgBox(r.error, "bad"); bb.disabled = false; drawNav(); }
  };
}

// showLoginScreen(): log in with face or voice, then answer "Is this you?"
async function showLoginScreen() {
  view.innerHTML = `
    <section class="panel">
      <div class="section-h"><h2>Log in</h2><span class="small muted">Customers and the super-user log in with their face or voice</span></div>
      <div class="two">
        <div>
          <h3 style="font-size:17px;margin-bottom:8px">With your face</h3>
          <div class="video-box"><video id="vid" playsinline muted></video><div class="hint" id="hint">Camera off</div></div>
          <div class="row" style="margin-top:10px"><button class="btn primary" id="faceBtn" disabled>Log in with face</button></div>
          <p class="small muted">We also read your expression to pick books for your mood. The picture is never saved.</p>
        </div>
        <div>
          <h3 style="font-size:17px;margin-bottom:8px">With your voice</h3>
          <p class="small">Press the button and say: <b>${PHRASE}</b> (3 seconds)</p>
          <div class="level"><i id="lvl"></i></div>
          <div class="row" style="margin-top:10px"><button class="btn primary" id="voiceBtn">Log in with voice</button><span id="rec" class="rec"></span></div>
        </div>
      </div>
      <div id="loginMsg" style="margin-top:14px"></div>
      <p class="small muted">New here? <a href="#/register">Register</a> first.</p>
    </section>`;
  const vid = $("#vid"), hint = $("#hint"), out = $("#loginMsg");
  const confirmBox = r => {
    const extra = r.emotion && r.emotion !== "neutral" ? ` You look <b>${esc(r.emotion)}</b>.` : "";
    out.innerHTML = `<div class="confirm"><p style="margin:0 0 8px">Is this you, <b>${esc(r.candidate)}</b>? <span class="small muted">(match ${Math.round(r.confidence * 100)}%)</span>${extra}</p>
      <div class="row"><button class="btn primary" id="yes">Yes, that's me</button><button class="btn" id="no">No</button></div></div>`;
    const answer = async yes => {
      const c = await api("/api/login/confirm", { body: { yes } });
      if (c.ok) { stopMedia(); toast(c.message); location.hash = "#/"; }
      else out.innerHTML = msgBox(c.error, "bad");
    };
    $("#yes").onclick = () => answer(true);
    $("#no").onclick = () => answer(false);
  };
  startCamera(vid, hint).then(okCam => { if (okCam && $("#faceBtn")) $("#faceBtn").disabled = false; });
  $("#faceBtn").onclick = async () => {
    $("#faceBtn").disabled = true; hint.textContent = "Scanning your face...";
    const f = await scanFace(vid, 3);
    $("#faceBtn").disabled = false;
    if (!f) { hint.textContent = "No face found, try again"; out.innerHTML = msgBox("No face found, try again (face the camera, good light).", "bad"); return; }
    hint.textContent = "Face found";
    const r = await api("/api/login/face", { body: { descriptor: f.descriptor, expressions: f.expressions } });
    if (r.ok) confirmBox(r); else out.innerHTML = msgBox(r.error, "bad");
  };
  $("#voiceBtn").onclick = async () => {
    const btn = $("#voiceBtn"); btn.disabled = true;
    try {
      const clip = await recordWav(3, s => ($("#rec").textContent = `● Recording... ${s}`), $("#lvl"));
      $("#rec").textContent = "Checking...";
      const r = await api("/api/login/voice", { body: { clip } });
      if (r.ok) confirmBox(r); else out.innerHTML = msgBox(r.error, "bad");
    } catch (e) { out.innerHTML = msgBox("Microphone blocked. Allow microphone access for this page.", "bad"); }
    $("#rec").textContent = ""; btn.disabled = false;
  };
}

// showRegister(): username + 3 face pictures and/or 3 voice clips (Visitor.register)
async function showRegister() {
  const su = STATUS.suSetupNeeded || [];
  view.innerHTML = `
    <section class="panel">
      <div class="section-h"><h2>Register</h2><span class="small muted">Give at least 2 face pictures or 2 voice clips (both is best)</span></div>
      ${su.length ? `<div class="msg warn" style="margin-bottom:12px">First run: the super-user account <b>${esc(su[0])}</b> has no face or voice yet.
        <label class="chk" style="margin-top:6px"><input type="checkbox" id="asSU"> I'm setting up the super-user (uses username <b>${esc(su[0])}</b>)</label></div>` : ""}
      <div class="form" style="max-width:460px">
        <label for="un">Username</label><input type="text" id="un" placeholder="e.g. sharif" autocomplete="off">
        <label for="nm">Display name</label><input type="text" id="nm" placeholder="e.g. Sharif">
      </div>
      <div class="two" style="margin-top:16px">
        <div>
          <h3 style="font-size:17px;margin-bottom:8px">Face pictures</h3>
          <div class="video-box"><video id="vid" playsinline muted></video><div class="hint" id="hint">Camera off</div></div>
          <div class="shots" id="shots">${"<div class='empty'></div>".repeat(3)}</div>
          <div class="row" style="margin-top:8px"><button class="btn" id="snap" disabled>Take picture (0/3)</button><button class="btn ghost" id="clearFace">Reset</button></div>
          <p class="small muted">Turn your head a little between pictures.</p>
        </div>
        <div>
          <h3 style="font-size:17px;margin-bottom:8px">Voice clips</h3>
          <p class="small">Each clip is 3 seconds. Say: <b>${PHRASE}</b></p>
          <div class="level"><i id="lvl"></i></div>
          <div class="clips" id="clips" style="margin-top:8px"></div>
          <div class="row" style="margin-top:8px"><button class="btn" id="recBtn">Record clip 1/3</button><span id="rec" class="rec"></span><button class="btn ghost" id="clearVoice">Reset</button></div>
        </div>
      </div>
      <div class="row" style="margin-top:16px"><button class="btn primary" id="go">Create account</button></div>
      <div id="regMsg" style="margin-top:10px"></div>
    </section>`;
  const faces = [], voices = [];
  const vid = $("#vid"), hint = $("#hint");
  const drawClips = () => {
    $("#clips").innerHTML = [0, 1, 2].map(i => `<span class="clip ${voices[i] ? "done" : ""}">Clip ${i + 1} ${voices[i] ? "✓" : ""}</span>`).join("");
    $("#recBtn").textContent = voices.length >= 3 ? "3 clips recorded" : `Record clip ${voices.length + 1}/3`;
    $("#recBtn").disabled = voices.length >= 3;
  };
  drawClips();
  const asSU = $("#asSU");
  if (asSU) asSU.onchange = () => { $("#un").value = asSU.checked ? su[0] : ""; $("#un").disabled = asSU.checked; $("#nm").value = asSU.checked ? "Super User" : ""; };
  startCamera(vid, hint).then(okCam => { if (okCam && $("#snap")) $("#snap").disabled = false; });
  $("#snap").onclick = async () => {
    if (faces.length >= 3) return;
    $("#snap").disabled = true; hint.textContent = "Looking for your face...";
    const f = await scanFace(vid, 2);
    if (!f) hint.textContent = "No face found, try again";
    else {
      const cv = document.createElement("canvas"); snapshot(vid, cv);
      faces.push(f.descriptor);
      $("#shots").children[faces.length - 1].replaceWith(cv);
      hint.textContent = `Got picture ${faces.length} of 3`;
    }
    $("#snap").textContent = `Take picture (${faces.length}/3)`;
    $("#snap").disabled = faces.length >= 3;
  };
  $("#clearFace").onclick = () => { faces.length = 0; $("#shots").innerHTML = "<div class='empty'></div>".repeat(3); $("#snap").disabled = false; $("#snap").textContent = "Take picture (0/3)"; };
  $("#recBtn").onclick = async () => {
    $("#recBtn").disabled = true;
    try {
      const clip = await recordWav(3, s => ($("#rec").textContent = `● Recording... ${s}`), $("#lvl"));
      voices.push(clip);
    } catch (e) { $("#regMsg").innerHTML = msgBox("Microphone blocked. Allow microphone access for this page.", "bad"); }
    $("#rec").textContent = ""; drawClips();
  };
  $("#clearVoice").onclick = () => { voices.length = 0; drawClips(); };
  $("#go").onclick = async () => {
    $("#go").disabled = true; $("#regMsg").innerHTML = `<p class="small muted">Saving your samples...</p>`;
    const r = await api("/api/register", { body: { username: $("#un").value, name: $("#nm").value, faces, voices, superUser: asSU ? asSU.checked : false } });
    $("#go").disabled = false;
    if (r.ok) { stopMedia(); await loadStatus(); toast(r.message); location.hash = "#/login"; }
    else $("#regMsg").innerHTML = msgBox(r.error, "bad");
  };
}

// showAccount(): balance, VIP progress, deposit form, history of purchases/fines/deposits
async function showAccount() {
  const d = await api("/api/account");
  if (!d.ok) { view.innerHTML = msgBox(d.error, "bad"); return; }
  const u = ME;
  view.innerHTML = `
    <section class="panel">
      <div class="section-h"><h2>My account</h2><span class="pill ${u.userType === "VC" ? "vc" : ""}">${TYPE_NAME[u.userType]}</span></div>
      <div class="two">
        <div class="kv">
          <span>Balance</span><b>${money(u.balance)}</b>
          <span>Purchases</span><b>${u.purchaseCount}</b>
          <span>Total paid</span><b>${money(u.totalPaid)}</b>
          <span>Warnings</span><b>${u.warnings} ${u.warnings ? "(3 = suspended" + (u.userType === "VC" ? " / lose VIP" : "") + ")" : ""}</b>
          <span>Discount</span><b>${u.userType === "VC" ? "10% (VIP)" : "none"}</b>
          <span>Face login</span><b><span class="status-dot ${d.face ? "on" : ""}"></span> ${d.face ? "set up" : "not set up"}</b>
          <span>Voice login</span><b><span class="status-dot ${d.voice ? "on" : ""}"></span> ${d.voice ? "set up" : "not set up"}</b>
        </div>
        <div>
          <h3 style="font-size:17px;margin-bottom:8px">Deposit money</h3>
          <form class="row" id="dep"><input type="number" id="amt" min="0.01" step="0.01" placeholder="Amount" style="width:140px"><button class="btn primary">Deposit</button></form>
          ${u.userType === "RC" ? `<p class="small muted">Become a VIP after more than 3 purchases or more than $200 spent (now: ${u.purchaseCount} purchases, ${money(u.totalPaid)}).</p>` : ""}
        </div>
      </div>
    </section>
    <section class="panel">
      <div class="section-h"><h2>History</h2></div>
      ${d.transactions.length ? `<table><thead><tr><th>Date</th><th>Type</th><th>Book</th><th class="num">Amount</th></tr></thead><tbody>
        ${d.transactions.map(t => `<tr><td>${esc(t.date)}</td><td>${esc(t.type)}</td><td>${esc(t.title)}</td><td class="num">${t.type === "deposit" ? "+" : "-"}${money(t.amount)}</td></tr>`).join("")}</tbody></table>`
        : `<p class="muted small">Nothing yet.</p>`}
    </section>`;
  $("#dep").onsubmit = async e => {
    e.preventDefault();
    const r = await api("/api/deposit", { body: { amount: $("#amt").value } });
    if (r.ok) { toast(r.message); drawNav(); showAccount(); } else toast(r.error, "bad");
  };
}

// showAdminPanel(): SU only. Finance report, add a book, taboo words, reopen accounts
async function showAdminPanel() {
  const d = await api("/api/admin");
  if (!d.ok) { view.innerHTML = msgBox(d.error === "Access denied" ? "Access denied. Only the super-user can open this page." : d.error, "bad"); return; }
  const r = d.report, t = id => `${esc(d.titles[id] || id)} <span class="muted small">${id}</span>`;
  view.innerHTML = `
    <div class="admin">
      <section class="panel">
        <div class="section-h"><h2>Finance report</h2></div>
        <div class="kv">
          <span>Revenue from sales</span><b>${money(r.revenue)}</b>
          <span>Fines collected</span><b>${money(r.fines)}</b>
          <span>Deposits</span><b>${money(r.deposits)}</b>
          <span>Money in customer accounts</span><b>${money(r.balances)}</b>
          <span>Customers (VIP)</span><b>${r.customers} (${r.vips})</b>
        </div>
        <h3 style="font-size:16px;margin:14px 0 6px">To-order list</h3><div class="small">${r.toOrder.map(t).join("<br>") || "empty"}</div>
        <h3 style="font-size:16px;margin:14px 0 6px">No-order list</h3><div class="small">${r.noOrder.map(t).join("<br>") || "empty"}</div>
        <details style="margin-top:12px"><summary>Sales per book</summary><table><tbody>
          ${Object.entries(r.sales).map(([id, s]) => `<tr><td>${t(id)}</td><td class="num">${s.copies}</td><td class="num">${money(s.amount)}</td></tr>`).join("")}</tbody></table></details>
      </section>
      <section class="panel">
        <div class="section-h"><h2>Add a book</h2></div>
        <form class="form" id="addBook">
          <label>Title</label><input type="text" name="title">
          <label>Author</label><input type="text" name="author">
          <label>Category</label><select name="category">${d.categories.map(c => `<option>${esc(c)}</option>`).join("")}</select>
          <label>Year</label><input type="number" name="year">
          <label>Price ($)</label><input type="number" name="price" step="0.01" min="0">
          <label>Description</label><textarea name="description" rows="2"></textarea>
          <label>Mood tags</label><div class="row">${d.moods.map(m => `<label class="chk"><input type="checkbox" name="moods" value="${m}">${m}</label>`).join("")}</div>
          <label>Gutenberg #</label><input type="text" name="gutenbergID" placeholder="optional ebook number">
          <label>Cover</label><input type="file" name="cover" accept="image/png,image/jpeg">
          <span></span><button class="btn primary">Add book</button>
        </form>
        <div id="addMsg" style="margin-top:8px"></div>
      </section>
      <section class="panel">
        <div class="section-h"><h2>Taboo words</h2></div>
        <div class="tags">${d.taboo.map(w => `<span class="tag">${esc(w)}<button data-w="${esc(w)}" aria-label="Remove ${esc(w)}">×</button></span>`).join("")}</div>
        <form class="row" id="addWord" style="margin-top:10px"><input type="text" id="word" placeholder="New word"><button class="btn">Add</button></form>
      </section>
      <section class="panel">
        <div class="section-h"><h2>Accounts</h2></div>
        <table><thead><tr><th>User</th><th>Type</th><th class="num">Balance</th><th>Warn</th><th>Login</th><th>Status</th></tr></thead><tbody>
        ${d.users.map(u => `<tr><td>${esc(u.userID)}</td><td>${u.userType}</td><td class="num">${money(u.balance)}</td><td>${u.warnings}</td>
          <td class="small">${u.face ? "face " : ""}${u.voice ? "voice" : ""}${!u.face && !u.voice ? "-" : ""}</td>
          <td>${u.status === "suspended" ? `<span class="pill bad">suspended</span>
            <form class="row reopen" data-u="${esc(u.userID)}" style="margin-top:4px"><input type="number" step="0.01" placeholder="$" style="width:80px"><button class="btn">Reopen</button></form>` : "active"}</td></tr>`).join("")}
        </tbody></table>
      </section>
    </div>`;
  $("#addBook").onsubmit = async e => {
    e.preventDefault();
    const res = await api("/api/admin/book", { form: new FormData(e.target) });
    if (res.ok) { toast(res.message); showAdminPanel(); } else $("#addMsg").innerHTML = msgBox(res.error, "bad");
  };
  view.querySelectorAll(".tag button").forEach(b => b.onclick = async () => {
    const res = await api("/api/admin/taboo", { body: { action: "remove", word: b.dataset.w } });
    res.ok ? showAdminPanel() : toast(res.error, "bad");
  });
  $("#addWord").onsubmit = async e => {
    e.preventDefault();
    const res = await api("/api/admin/taboo", { body: { action: "add", word: $("#word").value } });
    res.ok ? showAdminPanel() : toast(res.error, "bad");
  };
  view.querySelectorAll("form.reopen").forEach(f => f.onsubmit = async e => {
    e.preventDefault();
    const res = await api("/api/admin/reopen", { body: { userID: f.dataset.u, amount: f.querySelector("input").value } });
    res.ok ? (toast(res.message), showAdminPanel()) : toast(res.error, "bad");
  });
}

/* chat
   showChatBox(): the question goes to ChatBot.answer() on the server */
$("#chatForm").onsubmit = async e => {
  e.preventDefault();
  const q = $("#chatInput").value.trim();
  if (!q) return;
  const log = $("#log");
  log.insertAdjacentHTML("beforeend", `<div class="q">${esc(q)}</div><div class="a muted" id="thinking">Thinking...</div>`);
  log.scrollTop = log.scrollHeight;
  $("#chatInput").value = "";
  const r = await api("/api/chat", { body: { question: q } });
  $("#thinking").remove();
  log.insertAdjacentHTML("beforeend", `<div class="a">${esc(r.ok ? r.answer : r.error)}${r.label ? `<span class="src">${esc(r.label)}</span>` : ""}</div>`);
  log.scrollTop = log.scrollHeight;
};

/* router
   The part after # in the address decides which screen to draw (#/book/B001, #/login, ...) */
async function loadStatus() {
  STATUS = await api("/api/status");
  $("#ollama").textContent = STATUS.ollama ? "Ollama on" : "Ollama off (local answers only)";
}
async function route() {
  stopMedia();
  const h = location.hash || "#/";
  drawNav();
  window.scrollTo(0, 0);
  if (h.startsWith("#/book/")) return showBookPage(h.slice(7));
  if (h === "#/login") return showLoginScreen();
  if (h === "#/register") return showRegister();
  if (h === "#/account") return showAccount();
  if (h === "#/admin") return showAdminPanel();
  return showHomePage();
}
window.addEventListener("hashchange", route);
loadStatus().then(route);
