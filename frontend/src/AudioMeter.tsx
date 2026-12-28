import { useEffect, useRef, type RefObject } from 'react';

const BARS = 40;

export function AudioMeter({ level }: { level: RefObject<number> }) {
  const canvas = useRef<HTMLCanvasElement>(null);

  useEffect(() => {
    const output = canvas.current;
    const pen = output?.getContext('2d');
    if (!output || !pen) return;
    const history = new Array<number>(BARS).fill(0);
    const timer = window.setInterval(() => {
      history.push(level.current);
      history.shift();
      pen.clearRect(0, 0, output.width, output.height);
      const slot = output.width / BARS;
      history.forEach((value, index) => {
        const height = Math.max(3, value * output.height);
        pen.fillStyle = value > 0.02 ? '#4fd8ff' : '#1d4fb8';
        pen.fillRect(index * slot, output.height - height, slot * 0.6, height);
      });
    }, 60);
    return () => window.clearInterval(timer);
  }, [level]);

  return <canvas className="audio-meter" ref={canvas} width={400} height={88} aria-hidden="true" />;
}
