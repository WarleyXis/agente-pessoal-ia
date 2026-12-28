import { useEffect, useState } from 'react';
import { api } from './api';
import { Icon } from './Icon';
import type { Home } from './routineModel';

const states: Record<string, string> = { on: 'Ligado', off: 'Desligado', unavailable: 'Sem conexão', unknown: 'Estado desconhecido' };

export function Devices() {
  const [home, setHome] = useState<Home | null>(null);
  const [url, setUrl] = useState('http://homeassistant.local:8123');
  const [token, setToken] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api<Home>('/devices').then(setHome).catch((failure: Error) => setError(failure.message));
  }, []);

  async function attempt(operation: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try {
      await operation();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Não foi possível falar com o Home Assistant.');
    } finally {
      setBusy(false);
    }
  }

  async function refresh() { setHome(await api<Home>('/devices')); }

  const problem = error || home?.error;
  return <>
    {problem && <p className="error" role="alert">{problem}</p>}
    {home?.connected === false && <section className="card">
      <h2>Conectar a casa, quando quiser</h2>
      <p className="muted">O Atlas funciona normalmente sem isto. Luzes, tomadas, interruptores e ventiladores entram pelo Home Assistant,
        que reúne marcas como Sonoff, Tuya e Philips Hue na sua rede.</p>
      <form className="stack" onSubmit={(event) => {
        event.preventDefault();
        void attempt(async () => {
          await api('/home', { url, token }, 'PUT');
          setToken('');
          await refresh();
        });
      }}>
        <label htmlFor="home-url">Endereço do Home Assistant</label>
        <input id="home-url" required value={url} onChange={(event) => setUrl(event.target.value)} />
        <label htmlFor="home-token">Token de acesso de longa duração</label>
        <input id="home-token" type="password" autoComplete="off" required value={token} onChange={(event) => setToken(event.target.value)} />
        <p className="muted">No Home Assistant, abra seu perfil, vá em Segurança e crie o token. Ele fica salvo só neste computador.</p>
        <button className="primary" disabled={busy}>{busy ? 'Conectando…' : 'Conectar'}</button>
      </form>
    </section>}
    {home?.connected && <>
      <section className="card row spread">
        <p>Home Assistant em <code>{home.url}</code></p>
        <div className="actions">
          <button disabled={busy} onClick={() => void attempt(refresh)}>Atualizar</button>
          <button disabled={busy} onClick={() => void attempt(async () => { await api('/home', undefined, 'DELETE'); await refresh(); })}>Desconectar</button>
        </div>
      </section>
      {!home.devices.length && !home.error && <p className="muted">Nenhuma luz, tomada, interruptor ou ventilador encontrado.</p>}
      <div className="grid">{home.devices.map((device) => <button className="card device" key={device.id} aria-pressed={device.state === 'on'}
        disabled={busy || device.state === 'unavailable'} onClick={() => void attempt(async () => {
          const on = device.state !== 'on';
          await api(`/devices/${device.id}`, { on });
          setHome((previous) => previous && { ...previous, devices: previous.devices.map((item) =>
            item.id === device.id ? { ...item, state: on ? 'on' : 'off' } : item) });
        })}>
        <Icon name="device" />
        <span><strong>{device.name}</strong><small>{device.kind}</small></span>
        <small className="device-state">{states[device.state] ?? device.state}</small>
      </button>)}</div>
    </>}
  </>;
}
