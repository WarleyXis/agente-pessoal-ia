import { uploadMedia } from './media';

const RATE = 16000;
const FRAME = 1024; // 64 ms at 16 kHz.
const BEFORE = 6; // Frames kept from before the voice, so the name is not clipped.
const SILENCE = 11; // Quiet frames that end a sentence.
const SHORTEST = 4; // Loud frames below this are clicks and knocks.
const LONGEST = Math.round(15 * RATE / FRAME);
const ANSWER_TIME = 8000; // How long the name alone waits for a request.

const collector = `registerProcessor('collector', class extends AudioWorkletProcessor {
  constructor() { super(); this.frame = new Float32Array(${FRAME}); this.size = 0; }
  process([input]) {
    if (input[0]) for (const sample of input[0]) {
      this.frame[this.size++] = sample;
      if (this.size === ${FRAME}) { this.port.postMessage(this.frame); this.size = 0; }
    }
    return true;
  }
});`;

function wav(frames: Float32Array[]) {
  const size = frames.length * FRAME * 2;
  const view = new DataView(new ArrayBuffer(44 + size));
  const text = (offset: number, value: string) => {
    for (let index = 0; index < value.length; index += 1) view.setUint8(offset + index, value.charCodeAt(index));
  };
  text(0, 'RIFF'); view.setUint32(4, 36 + size, true); text(8, 'WAVEfmt '); view.setUint32(16, 16, true);
  view.setUint16(20, 1, true); view.setUint16(22, 1, true); view.setUint32(24, RATE, true);
  view.setUint32(28, RATE * 2, true); view.setUint16(32, 2, true); view.setUint16(34, 16, true);
  text(36, 'data'); view.setUint32(40, size, true);
  let offset = 44;
  for (const frame of frames) for (const sample of frame) {
    view.setInt16(offset, Math.max(-1, Math.min(1, sample)) * 32767, true);
    offset += 2;
  }
  return new Blob([view.buffer], { type: 'audio/wav' });
}

export interface WakeOptions {
  paused: () => boolean;
  onLevel: (level: number) => void;
  /** The name was heard alone (true), or the wait for a request ended (false). */
  onCalled: (waiting: boolean) => void;
  onCommand: (command: string, recognition: number) => void;
  onError: (message: string) => void;
  onLost: (message: string) => void;
}

/** Keeps the microphone open and sends each sentence to the local server. */
export async function listenForName(options: WakeOptions, signal: AbortSignal) {
  const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true } });
  const context = new AudioContext({ sampleRate: RATE });
  const wake = () => void context.resume().catch(() => {});
  let waitTimer = 0;
  const close = () => {
    window.clearTimeout(waitTimer);
    document.removeEventListener('pointerdown', wake);
    stream.getTracks().forEach((track) => track.stop());
    void context.close().catch(() => {});
  };
  if (signal.aborted) { close(); return; }
  signal.addEventListener('abort', close);
  // Without autoplay permission, the context starts at the first click.
  document.addEventListener('pointerdown', wake);
  stream.getAudioTracks()[0].onended = () => {
    if (!signal.aborted) options.onLost('O microfone foi desconectado. Ative de novo a opção de atender pelo nome.');
  };

  const module = URL.createObjectURL(new Blob([collector], { type: 'text/javascript' }));
  try {
    await context.audioWorklet.addModule(module);
  } finally {
    URL.revokeObjectURL(module);
  }
  if (signal.aborted) return;

  let recent: Float32Array[] = [];
  let sentence: Float32Array[] = [];
  let loud = 0;
  let quiet = 0;
  let floor = 0.004;
  let waitingUntil = 0;
  let queue: { audio: Blob; startedAt: number }[] = [];
  let checking = false;

  function wait(active: boolean) {
    window.clearTimeout(waitTimer);
    waitingUntil = active ? performance.now() + ANSWER_TIME : 0;
    options.onCalled(active);
    if (active) waitTimer = window.setTimeout(() => {
      // A request that is still being spoken or checked keeps the wait open.
      if (!sentence.length && !queue.length && !checking) options.onCalled(false);
    }, ANSWER_TIME);
  }

  async function check() {
    if (checking) return;
    checking = true;
    try {
      for (let next = queue.shift(); next && !signal.aborted; next = queue.shift()) {
        const started = performance.now();
        const called = next.startedAt < waitingUntil;
        const result = await uploadMedia<{ called: boolean; command: string }>(`/wake?called=${called}`, next.audio);
        if (signal.aborted || options.paused()) return;
        if (result.command) {
          wait(false);
          queue = [];
          options.onCommand(result.command, performance.now() - started);
          return;
        }
        if (result.called) wait(true);
        else if (called && performance.now() > waitingUntil) wait(false);
      }
    } catch (failure) {
      if (!signal.aborted) options.onError(failure instanceof Error ? failure.message : 'Não foi possível entender o microfone.');
    } finally {
      checking = false;
    }
  }

  const node = new AudioWorkletNode(context, 'collector', { numberOfOutputs: 0 });
  node.port.onmessage = ({ data }: MessageEvent<Float32Array>) => {
    if (options.paused()) {
      recent = []; sentence = []; queue = []; loud = 0; quiet = 0;
      return;
    }
    let energy = 0;
    for (const sample of data) energy += sample * sample;
    const level = Math.sqrt(energy / data.length);
    options.onLevel(Math.min(1, level * 8));
    const voice = level > Math.max(0.01, floor * 3);

    if (!sentence.length) {
      // The room noise is learned only between sentences.
      if (!voice) floor += (level - floor) * 0.05;
      recent.push(data);
      if (recent.length > BEFORE) recent.shift();
      if (voice) { sentence = recent; recent = []; loud = 1; quiet = 0; }
      return;
    }
    if (sentence.length <= LONGEST) sentence.push(data);
    // A noise that does not stop, like a fan, becomes part of the room.
    else floor += (level - floor) * 0.02;
    if (voice) { loud += 1; quiet = 0; } else quiet += 1;
    if (quiet < SILENCE) return;
    // Long stretches are television or conversation, not a request.
    if (loud >= SHORTEST && sentence.length <= LONGEST && queue.length < 3) {
      queue.push({ audio: wav(sentence), startedAt: performance.now() - sentence.length * FRAME / RATE * 1000 });
      void check();
    }
    sentence = []; loud = 0; quiet = 0;
  };
  context.createMediaStreamSource(stream).connect(node);
}
