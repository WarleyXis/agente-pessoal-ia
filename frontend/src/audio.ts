export function measureLevel(analyser: AnalyserNode) {
  const samples = new Float32Array(analyser.fftSize);
  return () => {
    analyser.getFloatTimeDomainData(samples);
    let energy = 0;
    for (const sample of samples) energy += sample * sample;
    return Math.sqrt(energy / samples.length);
  };
}

export function prepareAudio(context: { current: AudioContext | null }) {
  if (!window.AudioContext) return;
  if (!context.current || context.current.state === 'closed') context.current = new AudioContext();
  void context.current.resume().catch(() => {});
}

/** A short tone that tells the user the name was heard. */
export function chime(context: AudioContext) {
  const tone = context.createOscillator();
  const volume = context.createGain();
  const now = context.currentTime;
  tone.frequency.setValueAtTime(660, now);
  tone.frequency.setValueAtTime(880, now + 0.07);
  volume.gain.setValueAtTime(0.08, now);
  volume.gain.exponentialRampToValueAtTime(0.001, now + 0.18);
  tone.connect(volume).connect(context.destination);
  tone.start(now);
  tone.stop(now + 0.18);
}

export async function spokenAudio(text: string, signal: AbortSignal) {
  const response = await fetch('/api/speak', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ text }),
    signal,
  });
  if (!response.ok) {
    const payload = await response.json().catch(() => null);
    throw new Error(typeof payload?.detail === 'string' ? payload.detail : 'A voz local está indisponível.');
  }
  return response.arrayBuffer();
}
