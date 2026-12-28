import { useEffect, useState } from 'react';
import { api } from './api';
import { Icon, type IconName } from './Icon';

interface Connection { id: string; name: string; connected: boolean; detail: string }

const icons: Record<string, IconName> = { ollama: 'command', voice: 'speech', hearing: 'mic', home: 'device' };

export function Connections({ openDevices }: { openDevices: () => void }) {
  const [connections, setConnections] = useState<Connection[] | null>(null);
  const [error, setError] = useState('');

  useEffect(() => {
    api<Connection[]>('/connections').then(setConnections).catch((failure: Error) => setError(failure.message));
  }, []);

  return <>
    {error && <p className="error" role="alert">{error}</p>}
    {!connections && !error && <p className="muted">Verificando conexões…</p>}
    <div className="grid">{connections?.map((item) => <article className="card connection-card" key={item.id}>
      <Icon name={icons[item.id] ?? 'link'} />
      <div><h2>{item.name}</h2><p className="muted">{item.detail}</p></div>
      {item.connected ? <span className="ok">Conectado</span>
        : item.id === 'home' ? <button onClick={openDevices}><Icon name="add" />Adicionar</button>
        : <span className="pending">Indisponível</span>}
    </article>)}</div>
  </>;
}
