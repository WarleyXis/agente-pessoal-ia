import { useEffect, useRef, useState } from 'react';
import { api } from './api';
import { Icon, type IconName } from './Icon';
import { appNames, dayNames, type Device, type Home, type Routine, type RoutineDraft, type Step } from './routineModel';

interface Item { key: number; step: Step }

const additions: { icon: IconName; label: string; step: Step }[] = [
  { icon: 'speech', label: 'Falar', step: { type: 'say', text: '' } },
  { icon: 'command', label: 'Pedido ao Atlas', step: { type: 'command', text: '' } },
  { icon: 'app', label: 'Abrir programa', step: { type: 'app', name: appNames[0] } },
  { icon: 'clock', label: 'Esperar', step: { type: 'wait', seconds: 5 } },
  { icon: 'device', label: 'Aparelho', step: { type: 'device', entity_id: '', name: '', on: true } },
];

function StepFields({ step, devices, change }: { step: Step; devices: Device[]; change: (step: Step) => void }) {
  switch (step.type) {
    case 'say': return <input aria-label="O que o Atlas fala" placeholder="O que o Atlas fala" required maxLength={500}
      value={step.text} onChange={(event) => change({ ...step, text: event.target.value })} />;
    case 'command': return <input aria-label="Pedido ao Atlas" placeholder="Ex.: que horas são?" required maxLength={1000}
      value={step.text} onChange={(event) => change({ ...step, text: event.target.value })} />;
    case 'app': return <select aria-label="Programa" value={step.name} onChange={(event) => change({ ...step, name: event.target.value })}>
      {appNames.map((name) => <option key={name}>{name}</option>)}
    </select>;
    case 'wait': return <label className="inline"><input type="number" min={1} max={600} required value={step.seconds || ''}
      onChange={(event) => change({ ...step, seconds: Number(event.target.value) })} /> segundos</label>;
    case 'device': return <>
      <select aria-label="Aparelho" required value={step.entity_id} onChange={(event) => {
        const device = devices.find((item) => item.id === event.target.value);
        if (device) change({ ...step, entity_id: device.id, name: device.name });
      }}>
        <option value="" disabled>{devices.length ? 'Escolha o aparelho' : 'Nenhum aparelho disponível'}</option>
        {step.entity_id && !devices.some((item) => item.id === step.entity_id) && <option value={step.entity_id}>{step.name}</option>}
        {devices.map((device) => <option key={device.id} value={device.id}>{device.name}</option>)}
      </select>
      <select aria-label="Ação" value={String(step.on)} onChange={(event) => change({ ...step, on: event.target.value === 'true' })}>
        <option value="true">Ligar</option>
        <option value="false">Desligar</option>
      </select>
    </>;
  }
}

export function RoutineEditor({ initial, id, close, saved }: {
  initial: RoutineDraft;
  id?: string;
  close: () => void;
  saved: (routine: Routine) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const nextKey = useRef(initial.steps.length);
  const [draft, setDraft] = useState(initial);
  const [phrase, setPhrase] = useState('');
  const [items, setItems] = useState<Item[]>(() => initial.steps.map((step, key) => ({ key, step })));
  const [home, setHome] = useState<Home | null>(null);
  const [error, setError] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    dialog.current?.showModal();
    api<Home>('/devices').then(setHome).catch(() => setHome(null));
  }, []);

  function update(change: Partial<RoutineDraft>) { setDraft((previous) => ({ ...previous, ...change })); }

  function withPhrase() {
    const text = phrase.trim();
    return text && !draft.phrases.includes(text) ? [...draft.phrases, text] : draft.phrases;
  }

  function addPhrase() {
    update({ phrases: withPhrase() });
    setPhrase('');
  }

  function move(index: number, by: number) {
    setItems((previous) => {
      const next = [...previous];
      [next[index], next[index + by]] = [next[index + by], next[index]];
      return next;
    });
  }

  async function save() {
    if (!items.length) { setError('Adicione pelo menos um passo.'); return; }
    setSaving(true);
    setError('');
    try {
      const body: RoutineDraft = {
        name: draft.name, enabled: draft.enabled, phrases: withPhrase(), on_open: draft.on_open, at: draft.at,
        days: draft.days, start: draft.start, end: draft.end, steps: items.map((item) => item.step),
      };
      saved(await api<Routine>(id ? `/routines/${id}` : '/routines', body, id ? 'PUT' : 'POST'));
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Não foi possível salvar a rotina.');
      setSaving(false);
    }
  }

  return <dialog className="editor" ref={dialog} onClose={close} aria-labelledby="editor-title">
    <form onSubmit={(event) => { event.preventDefault(); void save(); }}>
      <header>
        <h2 id="editor-title">{id ? 'Editar rotina' : 'Nova rotina'}</h2>
        <button type="button" className="icon-button" aria-label="Fechar" onClick={() => dialog.current?.close()}><Icon name="close" /></button>
      </header>
      <div className="editor-body">
        <section>
          <label htmlFor="routine-name">Nome da rotina</label>
          <input id="routine-name" placeholder="Ex.: Chegada em casa" required maxLength={60} value={draft.name}
            onChange={(event) => update({ name: event.target.value })} />
        </section>
        <section>
          <label htmlFor="routine-phrase">Frases que disparam</label>
          <p className="muted">A frase inteira precisa bater: “Atlas, cheguei” dispara, “cheguei a pensar que…” não.</p>
          {!!draft.phrases.length && <div className="chips">{draft.phrases.map((item) =>
            <button type="button" className="chip" key={item} aria-label={`Remover a frase ${item}`}
              onClick={() => update({ phrases: draft.phrases.filter((other) => other !== item) })}>“{item}” <Icon name="close" /></button>)}</div>}
          <div className="row">
            <input id="routine-phrase" placeholder="Ex.: cheguei" maxLength={120} value={phrase}
              onChange={(event) => setPhrase(event.target.value)}
              onKeyDown={(event) => { if (event.key === 'Enter') { event.preventDefault(); addPhrase(); } }} />
            <button type="button" disabled={!phrase.trim() || draft.phrases.length >= 12} onClick={addPhrase}>Adicionar frase</button>
          </div>
        </section>
        <section>
          <h3>Início automático</h3>
          <label className="checkbox"><input type="checkbox" checked={draft.on_open}
            onChange={(event) => update({ on_open: event.target.checked })} /> Ao abrir o Atlas</label>
          <div className="row">
            <label className="checkbox"><input type="checkbox" checked={draft.at !== null}
              onChange={(event) => update({ at: event.target.checked ? '07:00' : null })} /> Em um horário</label>
            {draft.at !== null && <input type="time" aria-label="Horário" required value={draft.at}
              onChange={(event) => update({ at: event.target.value })} />}
          </div>
        </section>
        <section>
          <h3>Quando vale</h3>
          <div className="chips" role="group" aria-label="Dias da semana">{dayNames.map((name, day) => {
            const active = draft.days.includes(day);
            return <button type="button" className="chip" key={name} aria-pressed={active} disabled={active && draft.days.length === 1}
              onClick={() => update({ days: active ? draft.days.filter((item) => item !== day) : [...draft.days, day].sort() })}>{name}</button>;
          })}</div>
          <div className="row">
            <label className="checkbox"><input type="checkbox" checked={draft.start !== null}
              onChange={(event) => update(event.target.checked ? { start: '18:00', end: '23:00' } : { start: null, end: null })} /> Limitar frases e abertura a um período</label>
            {draft.start !== null && <>
              <input type="time" aria-label="Início do período" required value={draft.start} onChange={(event) => update({ start: event.target.value })} />
              <input type="time" aria-label="Fim do período" required value={draft.end ?? ''} onChange={(event) => update({ end: event.target.value })} />
            </>}
          </div>
        </section>
        <section>
          <h3>Passos</h3>
          <p className="muted">Rodam de cima para baixo. Abrir programas e outras ações sensíveis continuam pedindo sua aprovação.</p>
          <ol className="steps">{items.map(({ key, step }, index) => <li key={key}>
            <span className="step-kind">{additions.find((item) => item.step.type === step.type)?.label}</span>
            <StepFields step={step} devices={home?.devices ?? []}
              change={(changed) => setItems((previous) => previous.map((item) => item.key === key ? { key, step: changed } : item))} />
            <span className="step-tools">
              <button type="button" className="icon-button" aria-label="Mover para cima" disabled={!index} onClick={() => move(index, -1)}><Icon name="up" /></button>
              <button type="button" className="icon-button" aria-label="Mover para baixo" disabled={index === items.length - 1} onClick={() => move(index, 1)}><Icon name="down" /></button>
              <button type="button" className="icon-button" aria-label="Remover passo" onClick={() => setItems((previous) => previous.filter((item) => item.key !== key))}><Icon name="close" /></button>
            </span>
          </li>)}</ol>
          <div className="actions">{additions.map(({ icon, label, step }) => <button type="button" key={label} disabled={items.length >= 20}
            onClick={() => {
              const key = nextKey.current++;
              setItems((previous) => [...previous, { key, step }]);
            }}><Icon name={icon} />{label}</button>)}</div>
          {items.some((item) => item.step.type === 'device') && !home?.devices.length && <p className="muted">
            {home?.error || 'Conecte o Home Assistant na tela Aparelhos para escolher um aparelho.'}</p>}
        </section>
      </div>
      <footer>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" onClick={() => dialog.current?.close()}>Cancelar</button>
        <button className="primary" disabled={saving}>Salvar rotina</button>
      </footer>
    </form>
  </dialog>;
}
