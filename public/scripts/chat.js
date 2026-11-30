(() => {
  const form = document.querySelector(".chat-form");
  const question = document.querySelector("#chat-question");
  const button = document.querySelector(".voice-button");
  const status = document.querySelector(".voice-status");
  if (!form || !question || !button || !status) return;

  const MAX_SECONDS = 25;
  let audioContext;
  let mediaStream;
  let processor;
  let silentGain;
  let chunks = [];
  let frameCount = 0;
  let recording = false;
  let sampleRate = 44100;

  function showStatus(message, isError = false) {
    status.textContent = message;
    status.dataset.error = String(isError);
  }

  function releaseAudio() {
    if (processor) {
      processor.disconnect();
      processor.onaudioprocess = null;
      processor = null;
    }
    if (silentGain) {
      silentGain.disconnect();
      silentGain = null;
    }
    if (mediaStream) {
      mediaStream.getTracks().forEach((track) => track.stop());
      mediaStream = null;
    }
    if (audioContext) {
      const context = audioContext;
      audioContext = null;
      context.close();
    }
  }

  function encodeWav(samples, rate) {
    const buffer = new ArrayBuffer(44 + samples.length * 2);
    const view = new DataView(buffer);
    const writeText = (offset, text) => {
      for (let i = 0; i < text.length; i += 1) {
        view.setUint8(offset + i, text.charCodeAt(i));
      }
    };
    writeText(0, "RIFF");
    view.setUint32(4, 36 + samples.length * 2, true);
    writeText(8, "WAVE");
    writeText(12, "fmt ");
    view.setUint32(16, 16, true);
    view.setUint16(20, 1, true);
    view.setUint16(22, 1, true);
    view.setUint32(24, rate, true);
    view.setUint32(28, rate * 2, true);
    view.setUint16(32, 2, true);
    view.setUint16(34, 16, true);
    writeText(36, "data");
    view.setUint32(40, samples.length * 2, true);

    let offset = 44;
    for (const sample of samples) {
      const clipped = Math.max(-1, Math.min(1, sample));
      view.setInt16(offset, clipped < 0 ? clipped * 0x8000 : clipped * 0x7fff, true);
      offset += 2;
    }
    return new Blob([buffer], { type: "application/octet-stream" });
  }

  async function sendRecording() {
    button.disabled = true;
    button.setAttribute("aria-pressed", "false");
    button.textContent = "…";
    showStatus("Яриаг текст болгож байна…");
    try {
      const samples = new Float32Array(frameCount);
      let offset = 0;
      for (const chunk of chunks) {
        samples.set(chunk, offset);
        offset += chunk.length;
      }
      const audio = encodeWav(samples, sampleRate);
      if (audio.size > 3 * 1024 * 1024) {
        throw new Error("Бичлэг хэт урт байна. 25 секундээс богино бичнэ үү.");
      }
      const response = await fetch("/transcribe", {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: audio,
      });
      const result = await response.json();
      if (!response.ok) throw new Error(result.error || "Яриаг текст болгож чадсангүй.");
      const recognized = String(result.text || "").trim();
      if (!recognized) throw new Error("Ярианаас текст таньсангүй.");
      const separator = question.value.trim() ? " " : "";
      question.value = `${question.value.trim()}${separator}${recognized}`.slice(0, question.maxLength);
      question.focus();
      showStatus("Яриаг текст болголоо. Илгээхийн өмнө засаж болно.");
    } catch (error) {
      showStatus(error.message || "Яриаг текст болгож чадсангүй.", true);
    } finally {
      chunks = [];
      frameCount = 0;
      button.textContent = "🎙";
      button.disabled = false;
    }
  }

  async function stopRecording() {
    if (!recording) return;
    recording = false;
    button.setAttribute("aria-pressed", "false");
    button.disabled = true;
    releaseAudio();
    await sendRecording();
  }

  button.addEventListener("click", async () => {
    if (recording) {
      await stopRecording();
      return;
    }
    if (!navigator.mediaDevices || !navigator.mediaDevices.getUserMedia) {
      showStatus("Энэ хөтөч микрофон ашиглах боломжгүй байна.", true);
      return;
    }
    button.disabled = true;
    showStatus("Микрофоны зөвшөөрөл хүлээж байна…");
    try {
      mediaStream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const AudioContextConstructor = window.AudioContext || window.webkitAudioContext;
      if (!AudioContextConstructor) throw new Error("Энэ хөтөч аудио бичлэг дэмжихгүй байна.");
      audioContext = new AudioContextConstructor();
      await audioContext.resume();
      sampleRate = audioContext.sampleRate;
      const source = audioContext.createMediaStreamSource(mediaStream);
      processor = audioContext.createScriptProcessor(4096, 1, 1);
      silentGain = audioContext.createGain();
      silentGain.gain.value = 0;
      processor.onaudioprocess = (event) => {
        if (!recording) return;
        const samples = new Float32Array(event.inputBuffer.getChannelData(0));
        chunks.push(samples);
        frameCount += samples.length;
        if (frameCount >= sampleRate * MAX_SECONDS) stopRecording();
      };
      source.connect(processor);
      processor.connect(silentGain);
      silentGain.connect(audioContext.destination);
      recording = true;
      button.disabled = false;
      button.setAttribute("aria-pressed", "true");
      button.textContent = "■";
      showStatus("Бичиж байна… дуусгахдаа микрофон товчийг дахин дарна уу.");
    } catch (error) {
      releaseAudio();
      button.disabled = false;
      showStatus(error.message || "Микрофон нээж чадсангүй. Зөвшөөрлөө шалгана уу.", true);
    }
  });
})();
