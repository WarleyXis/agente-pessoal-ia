import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { ConnectionSetup, type SetupId } from './ConnectionSetup';
import { Icon, type IconName } from './Icon';

interface Connection { id: string; name: string; connected: boolean; detail: string }

const icons: Record<string, IconName> = {
  calendar: 'calendar', github: 'branch', chrome: 'browser', files: 'folder',
  ollama: 'command', voice: 'speech', hearing: 'mic', home: 'device',
};
const examples: Record<SetupId, string> = {
  calendar: '“O que tenho na agenda amanhã?”',
  github: '“Quais pull requests estão abertos no GitHub?”',
  chrome: '“Resuma a aba que está aberta no Chrome.”',
  files: '“Procure o arquivo do contrato na pasta de downloads.”',
};

function isSetup(id: string): id is SetupId { return id in examples; }

export function Connections({ openDevices }: { openDevices: () => void }) {
  const [connections, setConnections] = useState<Connection[] | null>(null);
  const [error, setError] = useState('');
  const [open, setOpen] = useState<SetupId | null>(null);
  const setup = useRef<HTMLElement>(null);

  function refresh() {
    api<Connection[]>('/connections').then(setConnections).catch((failure: Error) => setError(failure.message));
  }
  useEffect(refresh, []);
  useEffect(() => { if (open) setup.current?.scrollIntoView({ block: 'nearest' }); }, [open]);

  function disconnect(id: SetupId) {
    setError('');
    api(`/connections/${id}`, undefined, 'DELETE').then(() => { setOpen(null); refresh(); })
      .catch((failure: Error) => setError(failure.message));
  }

  const selected = connections?.find((item) => item.id === open);
  return <>
    {error && <p className="error" role="alert">{error}</p>}
    {!connections && !error && <p className="muted">Verificando conexões…</p>}
    {selected && isSetup(selected.id) && <section ref={setup} className="card connection-setup" aria-label={`Configurar ${selected.name}`}>
      <div className="row spread"><h2>{selected.name}</h2>
        <button className="icon-button" aria-label="Fechar configuração" onClick={() => setOpen(null)}><Icon name="close" /></button></div>
      <ConnectionSetup key={selected.id} id={selected.id} connected={selected.connected} changed={refresh} />
      {selected.connected && <div className="row spread">
        <p>Peça, por exemplo: {examples[selected.id]}</p>
        <button className="danger" onClick={() => { if (isSetup(selected.id)) disconnect(selected.id); }}>Desconectar</button>
      </div>}
    </section>}
    <div className="grid">{connections?.map((item) => {
      const { id } = item;
      return <article className="card connection-card" key={id}>
        <Icon name={icons[id] ?? 'link'} />
        <div><h2>{item.name}</h2><p className="muted">{item.detail}</p></div>
        {item.connected && <span className="ok">Conectado</span>}
        {isSetup(id) ? <button aria-expanded={open === id} onClick={() => setOpen(open === id ? null : id)}>
          {!item.connected && <Icon name="add" />}{item.connected ? 'Configurar' : 'Adicionar'}</button>
          : !item.connected && (id === 'home' ? <button onClick={openDevices}><Icon name="add" />Adicionar</button>
            : <span className="pending">Indisponível</span>)}
      </article>;
    })}</div>
  </>;
}
