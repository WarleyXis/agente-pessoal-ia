import { useEffect, useRef, type RefObject } from 'react';

export type VoiceState = 'idle' | 'listening' | 'thinking' | 'speaking' | 'approval';

const TURN = Math.PI * 2;
const STEPS = 150;
const colors: Record<VoiceState, [number, number, number]> = {
  idle: [44, 150, 255],
  listening: [60, 240, 205],
  thinking: [118, 140, 255],
  speaking: [80, 215, 255],
  approval: [255, 122, 20],
};

// Whole-number frequencies keep every strand closed.
const strands = Array.from({ length: 22 }, (_, index) => {
  const random = (salt: number) => {
    const value = Math.sin((index + 1) * 127.1 + salt * 311.7) * 43758.5453;
    return value - Math.floor(value);
  };
  return {
    waves: [2, 3, 5].map((base, wave) => ({
      frequency: base + Math.floor(random(wave) * 2),
      size: [0.075, 0.05, 0.018][wave] * (0.5 + random(wave + 4)),
      phase: random(wave + 8) * TURN,
      speed: (random(wave + 12) - 0.5) * 0.9,
    })),
    offset: (random(16) - 0.5) * 0.09,
    spin: (random(17) - 0.35) * 0.16,
    bright: 0.22 + random(18) * 0.6,
    spark: index % 5 === 0 ? random(19) * TURN : null,
  };
});

export function VoiceOrb({ state, level }: { state: VoiceState; level: RefObject<number> }) {
  const canvas = useRef<HTMLCanvasElement>(null);
  const mode = useRef(state);

  useEffect(() => { mode.current = state; }, [state]);

  useEffect(() => {
    const output = canvas.current;
    const pen = output?.getContext('2d');
    if (!output || !pen) return;
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const color = [...colors.idle];
    let width = 0;
    let height = 0;
    let energy = 0;
    let time = 0;
    let last = 0;
    let frame = 0;

    const observer = new ResizeObserver(() => {
      const density = Math.min(window.devicePixelRatio || 1, 2);
      width = output.clientWidth;
      height = output.clientHeight;
      output.width = Math.round(width * density);
      output.height = Math.round(height * density);
      pen.setTransform(density, 0, 0, density, 0, 0);
    });
    observer.observe(output);

    function draw(now: number) {
      frame = window.requestAnimationFrame(draw);
      const elapsed = Math.min(0.05, (now - last) / 1000);
      last = now;
      if (!width || !height) return;
      const current = mode.current;
      const still = motion.matches;
      const live = current === 'listening' || current === 'speaking';
      const wanted = live ? 0.12 + level.current * 0.88 : current === 'thinking' ? 0.3 : 0;
      energy += (wanted - energy) * 0.14;
      if (!still) time += elapsed * (1 + energy * 2.2 + (current === 'thinking' ? 1.5 : 0));
      colors[current].forEach((channel, index) => { color[index] += (channel - color[index]) * 0.08; });
      const rgb = color.map(Math.round).join(',');
      const radius = Math.min(width, height) * 0.35 * (1 + energy * 0.06);
      const x = width / 2;
      const y = height / 2;

      pen!.globalCompositeOperation = 'source-over';
      pen!.clearRect(0, 0, width, height);
      const halo = pen!.createRadialGradient(x, y, radius * 0.55, x, y, radius * 1.45);
      halo.addColorStop(0, `rgba(${rgb},0)`);
      halo.addColorStop(0.42, `rgba(${rgb},${0.2 + energy * 0.22})`);
      halo.addColorStop(1, `rgba(${rgb},0)`);
      pen!.fillStyle = halo;
      pen!.fillRect(0, 0, width, height);

      pen!.globalCompositeOperation = 'lighter';
      for (const strand of strands) {
        const spin = time * strand.spin;
        const swell = 1 + energy * 1.3;
        const reach = (angle: number) => radius * (1 + strand.offset + swell * strand.waves.reduce(
          (sum, wave) => sum + wave.size * Math.sin(angle * wave.frequency + wave.phase + time * wave.speed), 0));
        pen!.beginPath();
        for (let step = 0; step < STEPS; step += 1) {
          const angle = step / STEPS * TURN;
          const length = reach(angle);
          pen!.lineTo(x + Math.cos(angle + spin) * length, y + Math.sin(angle + spin) * length);
        }
        pen!.closePath();
        pen!.strokeStyle = `rgba(${rgb},${strand.bright * 0.12})`;
        pen!.lineWidth = 6;
        pen!.stroke();
        pen!.strokeStyle = `rgba(${rgb},${Math.min(1, strand.bright + energy * 0.25)})`;
        pen!.lineWidth = 1.1;
        pen!.stroke();

        if (strand.spark !== null) {
          const angle = strand.spark + time * 0.22;
          const length = reach(angle);
          const sparkX = x + Math.cos(angle + spin) * length;
          const sparkY = y + Math.sin(angle + spin) * length;
          const size = radius * (0.1 + energy * 0.06);
          const glow = pen!.createRadialGradient(sparkX, sparkY, 0, sparkX, sparkY, size);
          glow.addColorStop(0, 'rgba(225,250,255,.95)');
          glow.addColorStop(0.18, `rgba(${rgb},.75)`);
          glow.addColorStop(1, `rgba(${rgb},0)`);
          pen!.fillStyle = glow;
          pen!.fillRect(sparkX - size, sparkY - size, size * 2, size * 2);
        }
      }
    }
    frame = window.requestAnimationFrame(draw);
    return () => {
      window.cancelAnimationFrame(frame);
      observer.disconnect();
    };
  }, [level]);

  return <canvas className="orb" ref={canvas} aria-hidden="true" />;
}
