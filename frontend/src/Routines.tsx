import { useState } from 'react';
import { api } from './api';
import { Icon } from './Icon';
import { RoutineEditor } from './RoutineEditor';
import { describeSchedule, describeStep, emptyRoutine, templates, type Routine, type RoutineDraft } from './routineModel';

export function Routines({ routines, change, disabled, run, onError }: {
  routines: Routine[];
  change: (update: (previous: Routine[]) => Routine[]) => void;
  disabled: boolean;
  run: (routine: Routine) => void;
  onError: (message: string) => void;
}) {
  const [editing, setEditing] = useState<{ draft: RoutineDraft; id?: string } | null>(null);
  const [removing, setRemoving] = useState('');

  function store(routine: Routine) {
    change((previous) => previous.some((item) => item.id === routine.id)
      ? previous.map((item) => item.id === routine.id ? routine : item) : [...previous, routine]);
  }

  async function attempt(operation: () => Promise<void>) {
    onError('');
    try { await operation(); } catch (failure) {
      onError(failure instanceof Error ? failure.message : 'Não foi possível alterar a rotina.');
    }
  }

  return <>
    <section className="card">
      <div className="row spread">
        <p>Diga uma frase ao Atlas, ou deixe um horário disparar, e os passos rodam em ordem.</p>
        <button className="primary" onClick={() => setEditing({ draft: emptyRoutine })}><Icon name="add" />Nova rotina</button>
      </div>
      <div className="chips"><span className="muted">Começar de um modelo</span>{templates.map((template) =>
        <button className="chip dashed" key={template.name} onClick={() => setEditing({ draft: template })}>{template.name}</button>)}</div>
    </section>
    <div className="grid">{routines.map((routine) => <article className="card routine" key={routine.id} data-off={!routine.enabled}>
      <div className="row spread">
        <h2>{routine.name}</h2>
        <button className="chip power" aria-pressed={routine.enabled} onClick={() => void attempt(async () =>
          store(await api<Routine>(`/routines/${routine.id}`, { ...routine, enabled: !routine.enabled }, 'PUT')))}>
          <Icon name="power" />{routine.enabled ? 'Ligada' : 'Desligada'}</button>
      </div>
      <div className="chips">
        {routine.phrases.map((phrase) => <span className="chip phrase" key={phrase}><Icon name="mic" />“{phrase}”</span>)}
        {describeSchedule(routine).map((part) => <span className="chip" key={part}><Icon name="clock" />{part}</span>)}
      </div>
      <ol>{routine.steps.map((step, index) => <li key={index}>{describeStep(step)}</li>)}</ol>
      <p className="muted">{routine.last_run ? `Rodou em ${new Date(routine.last_run).toLocaleString('pt-BR')}` : 'Ainda não rodou'}</p>
      <div className="actions">
        <button disabled={disabled} onClick={() => run(routine)}><Icon name="play" />Testar</button>
        <button onClick={() => setEditing({ draft: routine, id: routine.id })}><Icon name="note" />Editar</button>
        {removing === routine.id ? <>
          <button className="danger" onClick={() => void attempt(async () => {
            await api(`/routines/${routine.id}`, undefined, 'DELETE');
            change((previous) => previous.filter((item) => item.id !== routine.id));
          })}>Excluir</button>
          <button onClick={() => setRemoving('')}>Manter</button>
        </> : <button className="icon-button" aria-label={`Excluir a rotina ${routine.name}`} onClick={() => setRemoving(routine.id)}><Icon name="trash" /></button>}
      </div>
    </article>)}</div>
    <p className="muted">As rotinas rodam com a janela do Atlas aberta. Um horário que passou há mais de 10 minutos é pulado.</p>
    {editing && <RoutineEditor initial={editing.draft} id={editing.id} close={() => setEditing(null)}
      saved={(routine) => { store(routine); setEditing(null); }} />}
  </>;
}
