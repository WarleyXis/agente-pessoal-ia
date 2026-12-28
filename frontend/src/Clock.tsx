import { useEffect, useState } from 'react';

export function Clock() {
  const [now, setNow] = useState(() => new Date());
  useEffect(() => {
    const timer = window.setInterval(() => setNow(new Date()), 1000);
    return () => window.clearInterval(timer);
  }, []);
  return <time dateTime={now.toISOString()}>
    {now.toLocaleDateString('pt-BR', { weekday: 'short', day: '2-digit', month: 'short' })}
    <b>{now.toLocaleTimeString('pt-BR')}</b>
  </time>;
}
