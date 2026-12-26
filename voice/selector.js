export default function ({ parentElement, data, setStateValue }) {
  const select = parentElement.querySelector("#speaker");
  const preview = parentElement.querySelector("#preview");
  const notice = parentElement.querySelector("#notice");
  const synth = window.speechSynthesis;
  if (!synth || !window.SpeechSynthesisUtterance) {
    select.disabled = preview.disabled = true;
    notice.textContent = "Speech playback is unavailable in this browser.";
    return;
  }

  let selected = data.selected, current = null;
  function refresh() {
    const voices = synth.getVoices().slice().sort((a,b) => a.name.localeCompare(b.name));
    const english = document.createElement("optgroup");
    const others = document.createElement("optgroup");
    english.label = "English";
    others.label = "Other languages";
    select.replaceChildren(new Option("Browser default", ""));
    for (const voice of voices) {
      const group = /^en([-_]|$)/i.test(voice.lang) ? english : others;
      group.append(new Option(voice.name + " · " + voice.lang, voice.voiceURI));
    }
    if (english.childElementCount) select.append(english);
    if (others.childElementCount) select.append(others);
    const available = voices.some(v => v.voiceURI === selected);
    select.value = available ? selected : "";
    notice.textContent = !voices.length ? "Only the browser default is available right now."
      : selected && !available ? "Your chosen voice is unavailable. Using the browser default." : "";
  }
  refresh();
  synth.addEventListener("voiceschanged", refresh);

  function reset() {
    current = null;
    preview.querySelector("span").textContent = "Preview";
    preview.setAttribute("aria-label", "Preview voice");
    preview.querySelector("path").setAttribute("d", "M4 2L14 8 4 14Z");
  }
  function stop() {
    if (!current) return;
    reset();
    synth.cancel();
  }
  select.onchange = () => {
    stop();
    selected = select.value;
    setStateValue("speaker", selected);
  };
  preview.onclick = () => {
    if (current) return stop();
    synth.cancel();
    const sample = new SpeechSynthesisUtterance("Hi, this is ResearchMind. What would you like to explore?");
    const voice = synth.getVoices().find(v => v.voiceURI === select.value);
    if (voice) {
      sample.voice = voice;
      sample.lang = voice.lang;
    }
    current = sample;
    sample.onend = () => { if (current === sample) reset(); };
    sample.onerror = e => {
      if (current !== sample) return;
      reset();
      if (!["canceled", "interrupted"].includes(e.error))
        notice.textContent = "Couldn’t play this voice. Try another one.";
    };
    preview.querySelector("span").textContent = "Stop";
    preview.setAttribute("aria-label", "Stop preview");
    preview.querySelector("path").setAttribute("d", "M3 3H13V13H3Z");
    synth.speak(sample);
  };
  return () => {
    synth.removeEventListener("voiceschanged", refresh);
    stop();
  };
}
