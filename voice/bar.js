export default function ({ parentElement, data, setTriggerValue }) {
  const get = selector => parentElement.querySelector(selector);
  const mic = get("#mic"), cancel = get("#cancel"), listen = get("#listen");
  const voice = get("#voice"), status = get("#status");
  const synth = window.speechSynthesis;
  const canSpeak = !!synth && !!window.SpeechSynthesisUtterance;
  const playLabel = data.preview ? "Listen to excerpt" : data.followup ? "Listen to reply" : "Listen to summary";
  const message = (text, error = false) => {
    status.textContent = text;
    status.classList.toggle("error", error);
  };
  let active;
  function resetControls() {
    active = null;
    mic.hidden = voice.hidden = false;
    mic.disabled = voice.disabled = false;
    mic.classList.remove("live");
    voice.classList.remove("live");
    get("#mic span").textContent = "Dictate";
    get("#voice span").textContent = "Voice chat";
    listen.hidden = !data.reply || !canSpeak;
    cancel.hidden = true;
  }
  resetControls();
  get("#listen span").textContent = playLabel;
  if (data.auto && data.reply && !canSpeak)
    message("This browser can’t play speech. Your written answer is above.", true);

  // Queue short utterances so long answers can be stopped between sentences.
  let current;
  function stopSpeech() {
    if (!current) return;
    current = null;
    synth.cancel();
    get("#listen span").textContent = playLabel;
  }
  function speak() {
    if (current) return stopSpeech();
    message("");
    synth.cancel();
    const voiceChoice = synth.getVoices().find(v => v.voiceURI === data.speaker);
    const parts = data.reply.match(/.{1,180}(?:\s+|$)|\S+/gu) || [];
    function next() {
      if (!parts.length) {
        current = null;
        get("#listen span").textContent = playLabel;
        return;
      }
      const utterance = new SpeechSynthesisUtterance(parts.shift());
      if (voiceChoice) {
        utterance.voice = voiceChoice;
        utterance.lang = voiceChoice.lang;
      }
      current = utterance;
      utterance.onend = () => { if (current === utterance) next(); };
      utterance.onerror = e => {
        if (current !== utterance) return;
        current = null;
        get("#listen span").textContent = playLabel;
        if (["interrupted", "canceled"].includes(e.error)) return;
        message("Playback unavailable. Try Listen again or check your browser voice settings.", true);
      };
      get("#listen span").textContent = "Stop audio";
      synth.speak(utterance);
    }
    next();
  }
  listen.onclick = speak;
  if (data.auto && data.reply && canSpeak && listen.dataset.turn !== String(data.turn)) speak();
  listen.dataset.turn = String(data.turn);

  let stream, recorder, socket, timer, deadline;
  let generation = 0;
  function cleanup() {
    generation++;
    clearInterval(timer);
    clearTimeout(deadline);
    if (socket) {
      socket.onopen = socket.onmessage = socket.onerror = socket.onclose = null;
      socket.close();
      socket = null;
    }
    if (recorder) {
      recorder.ondataavailable = recorder.onstop = recorder.onerror = null;
      if (recorder.state === "recording") recorder.stop();
    }
    stream?.getTracks().forEach(track => track.stop());
    stream = recorder = null;
    resetControls();
  }
  function fail(text) {
    cleanup();
    message(text, true);
  }
  function finish() {
    if (recorder?.state !== "recording") return;
    clearInterval(timer);
    active.disabled = true;
    active.classList.remove("live");
    active.querySelector("span").textContent = "Processing…";
    cancel.hidden = true;
    recorder.stop();
    stream.getTracks().forEach(track => track.stop());
    message("Transcribing…");
    deadline = setTimeout(() => fail("Transcription timed out. Please try again."), 35000);
  }
  function record(mime) {
    // Without the custom route, send one completed turn over Streamlit.
    const chunks = [], request = generation;
    let bytes = 0;
    recorder.ondataavailable = e => {
      if (!e.data.size) return;
      bytes += e.data.size;
      if (bytes > data.maxBytes) return fail("Recording too large. Try a shorter question.");
      if (!data.token) chunks.push(e.data);
      else if (socket?.readyState === WebSocket.OPEN) socket.send(e.data);
    };
    recorder.onstop = () => {
      if (data.token) return socket?.send("finish");
      if (!bytes) return fail("No audio received. Please try again.");
      const reader = new FileReader();
      reader.onload = () => {
        if (request !== generation) return;
        const submit = active === voice;
        cleanup();
        setTriggerValue("transcript", {audio: reader.result.split(",")[1], mime, submit});
      };
      reader.onerror = () => { if (request === generation) fail("Couldn’t read audio. Try again."); };
      reader.readAsDataURL(new Blob(chunks, {type: mime}));
    };
    recorder.onerror = () => fail("Microphone interrupted. Please try again.");
    recorder.start(250);
    active.disabled = false;
    active.classList.add("live");
    active.querySelector("span").textContent = active === voice ? "Finish & send" : "Finish";
    const start = Date.now();
    const tick = () => {
      const left = data.maxSeconds - Math.floor((Date.now() - start) / 1000);
      if (left <= 0) return finish();
      message("Listening · " + left + "s left");
    };
    timer = setInterval(tick, 500);
    tick();
  }

  cancel.onclick = () => { cleanup(); message("Recording discarded."); };
  async function start(button) {
    if (recorder?.state === "recording") return finish();
    if (active) return;
    if (!data.configured) return fail("Transcription is unavailable. Type your question instead.");
    if (!navigator.mediaDevices?.getUserMedia || !window.MediaRecorder)
      return fail("Recording needs a supported browser on HTTPS or localhost.");
    const mime = ["audio/webm", "audio/mp4"].find(type => MediaRecorder.isTypeSupported(type));
    if (!mime) return fail("This browser cannot record WebM or MP4. You can still type.");
    stopSpeech();
    active = button;
    active.disabled = true;
    mic.hidden = active !== mic;
    voice.hidden = active !== voice;
    listen.hidden = true;
    cancel.hidden = false;
    message("Waiting for microphone access…");
    const request = generation;
    try {
      const input = await navigator.mediaDevices.getUserMedia({audio: true});
      if (generation !== request) return input.getTracks().forEach(track => track.stop());
      stream = input;
      recorder = new MediaRecorder(stream, {mimeType: mime, audioBitsPerSecond: 64000});
      if (!data.token) return record(mime);
      message("Connecting…");
      const url = new URL("/voice", window.location.href);
      url.protocol = location.protocol === "https:" ? "wss:" : "ws:";
      socket = new WebSocket(url);
      deadline = setTimeout(() => fail("Couldn’t connect. Try again."), 8000);
      socket.onopen = () => socket.send(JSON.stringify({token: data.token, mime}));
      socket.onmessage = e => {
        clearTimeout(deadline);
        const result = JSON.parse(e.data);
        if (result.error) return fail(result.error);
        if (result.ready) {
          try { record(mime); } catch { fail("Couldn’t start recording. Please try again."); }
          return;
        }
        const submit = active === voice;
        cleanup();
        message(submit ? "Question sent." : "Review your question, then send.");
        setTriggerValue("transcript", {text: result.transcript, submit});
      };
      socket.onerror = socket.onclose = () => fail("Voice connection lost. Please try again.");
    } catch (err) {
      if (generation !== request) return;
      if (err.name === "NotAllowedError")
        return fail("Microphone blocked. Allow microphone access for this site or open it in Chrome or Safari.");
      if (err.name === "NotFoundError")
        return fail("No microphone found. Connect one and try again.");
      fail("Couldn’t open the microphone. Check your audio input and try again.");
    }
  }
  mic.onclick = () => start(mic);
  voice.onclick = () => start(voice);

  const dispose = () => { cleanup(); stopSpeech(); };
  window.addEventListener("pagehide", dispose);
  return () => {
    window.removeEventListener("pagehide", dispose);
    dispose();
  };
}
