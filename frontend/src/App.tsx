import { useEffect, useEffectEvent, useRef, useState, type FormEvent } from 'react';
import { api, getStatus, sendMessage, type ChatResult, type OllamaTiming, type Report } from './api';
import { Reports } from './Reports';
import { PersonalActions } from './PersonalActions';
import { Documents } from './Documents';
import { Microphone } from './Microphone';
import { captureWindow, uploadMedia } from './media';
import { chime } from './audio';
import { listenForName } from './wake';
import { useVoice } from './useVoice';
import { VoiceOrb, type VoiceState } from './VoiceOrb';
import { AudioMeter } from './AudioMeter';
import { Clock } from './Clock';
import { Connections } from './Connections';
import { Devices } from './Devices';
import { Icon, type IconName } from './Icon';
import { Routines } from './Routines';
import { describeStep, type Routine, type Step } from './routineModel';
import './App.css';

const actionLabels: Record<string, string> = {
  control_device: 'Controlar aparelho da casa',
  open_url: 'Consultar página pública',
  search_web: 'Pesquisar na web',
  save_note: 'Gravar nota no computador',
  open_application: 'Abrir aplicativo',
  click_at: 'Clicar no computador',
  type_text: 'Digitar no computador',
  describe_screen: 'Capturar a tela',
  run_tests: 'Executar testes',
  create_event: 'Preparar compromisso na agenda',
  create_github_issue: 'Abrir issue no GitHub',
  read_chrome_tab: 'Ler uma aba do Chrome',
  open_page: 'Abrir página no navegador',
  open_file: 'Abrir arquivo',
};

// These tools already send labels in Portuguese.
const labeledTools = new Set(['create_event', 'create_github_issue', 'read_chrome_tab']);

interface Message {
  role: 'user' | 'assistant' | 'routine';
  content: string;
}

type Approval = Extract<ChatResult, { approval: unknown }>['approval'];
type View = 'panel' | 'routines' | 'devices' | 'connections' | 'documents' | 'actions' | 'projects';

const views: { id: View; label: string; detail: string; icon: IconName; group: string }[] = [
  { id: 'panel', label: 'Painel', detail: 'Voz e conversa', icon: 'panel', group: 'Visão geral' },
  { id: 'routines', label: 'Rotinas', detail: 'Frases e horários que iniciam ações', icon: 'routine', group: 'Automação' },
  { id: 'devices', label: 'Aparelhos', detail: 'Luzes e tomadas da casa', icon: 'device', group: 'Automação' },
  { id: 'documents', label: 'Documentos', detail: 'Arquivos que o Atlas consulta', icon: 'document', group: 'Dados' },
  { id: 'actions', label: 'Web e notas', detail: 'Consultar páginas e gravar notas', icon: 'note', group: 'Dados' },
  { id: 'projects', label: 'Projetos', detail: 'Relatórios de Git e testes', icon: 'project', group: 'Dados' },
  { id: 'connections', label: 'Conexões', detail: 'Agenda, GitHub, Chrome, arquivos e serviços locais', icon: 'link', group: 'Sistema' },
];

function seconds(milliseconds?: number) {
  return milliseconds === undefined ? '–'
    : `${(milliseconds / 1000).toLocaleString('pt-BR', { maximumFractionDigits: 1 })} s`;
}

function pause(duration: number, signal: AbortSignal) {
  return new Promise<void>((resolve) => {
    const finish = () => {
      window.clearTimeout(timer);
      signal.removeEventListener('abort', finish);
      resolve();
    };
    const timer = window.setTimeout(finish, duration);
    signal.addEventListener('abort', finish);
  });
}

function App() {
  const [name, setName] = useState('Atlas');
  const [online, setOnline] = useState(false);
  const [model, setModel] = useState('');
  const [fastModel, setFastModel] = useState('');
  const [fastVoice, setFastVoice] = useState(() => localStorage.getItem('atlas-fast-voice') === 'true');
  const [messages, setMessages] = useState<Message[]>([]);
  const messageList = useRef<HTMLDivElement>(null);
  const [input, setInput] = useState('');
  const [busy, setBusy] = useState('');
  const [error, setError] = useState('');
  const voice = useVoice(setError);
  const spokenApproval = useRef(false);
  const [voiceTimes, setVoiceTimes] = useState<{ recognition: number; reply?: number; playback?: number; ollama?: OllamaTiming } | null>(null);
  const [listening, setListening] = useState(false);
  const [byName, setByName] = useState(() => localStorage.getItem('atlas-by-name') === 'true');
  const [called, setCalled] = useState(false);
  const [speak, setSpeak] = useState(false);
  const [approval, setApproval] = useState<Approval | null>(null);
  const [view, setView] = useState<View>('panel');
  const [menu, setMenu] = useState(true);
  const [routines, setRoutines] = useState<Routine[]>([]);
  const [routineRun, setRoutineRun] = useState<AbortController | null>(null);
  const routineDecision = useRef<((approved: boolean) => void) | null>(null);
  const opened = useRef(true);
  const [projects, setProjects] = useState<string[]>([]);
  const [project, setProject] = useState('');
  const [withTests, setWithTests] = useState(false);
  const [reports, setReports] = useState<Report[]>([]);

  useEffect(() => {
    getStatus().then((status) => {
      setName(status.agent_name);
      setModel(status.model);
      setFastModel(status.fast_model);
      setOnline(true);
    }).catch(() => setError('Backend indisponível. Inicie o Atlas e recarregue a página.'));
    api<string[]>('/projects').then((items) => {
      setProjects(items);
      setProject(items[0] || '');
    }).catch((failure: Error) => setError(failure.message));
    api<Routine[]>('/routines').then(setRoutines).catch((failure: Error) => setError(failure.message));
    api<Report[]>('/reports').then(setReports).catch((failure: Error) => setError(failure.message));
  }, []);

  useEffect(() => {
    if (messageList.current) messageList.current.scrollTop = messageList.current.scrollHeight;
  }, [messages, view]);

  function record(report: Report) {
    setReports((previous) => {
      const found = previous.some((item) => item.id === report.id);
      return found ? previous.map((item) => item.id === report.id ? report : item) : [report, ...previous];
    });
  }

  async function action(label: string, operation: () => Promise<void>) {
    setBusy(label);
    setError('');
    try {
      await operation();
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Ocorreu uma falha no Atlas.');
    } finally {
      setBusy('');
    }
  }

  function show(result: ChatResult, spoken = speak, reportPlayback?: (elapsed: number) => void) {
    setView('panel');
    if ('approval' in result) {
      setApproval(result.approval);
      spokenApproval.current = spoken;
      if (spoken) void voice.play('Preciso da sua autorização. Confira a ação no painel.', reportPlayback);
    } else {
      setMessages((previous) => [...previous, { role: 'assistant', content: result.response }]);
      if (spoken) void voice.play(result.response, reportPlayback);
    }
  }

  function log(content: string) {
    setMessages((previous) => [...previous, { role: 'routine', content }]);
  }

  // Follows every approval of a routine step. Returns null when the user declines.
  async function settle(first: ChatResult) {
    let result = first;
    while ('approval' in result) {
      const pending = result.approval;
      void voice.play('Preciso da sua autorização. Confira a ação no painel.');
      setApproval(pending);
      setBusy('');
      const approved = await new Promise<boolean>((resolve) => { routineDecision.current = resolve; });
      routineDecision.current = null;
      setBusy('Processando decisão');
      result = await api<ChatResult>(`/approvals/${pending.id}`, { approved });
      if (!approved) return null;
    }
    return result.response;
  }

  async function runStep(step: Step, signal: AbortSignal): Promise<boolean> {
    if (step.type === 'wait') await pause(step.seconds * 1000, signal);
    if (step.type === 'device') {
      await api(`/devices/${step.entity_id}`, { on: step.on });
      log(`${step.name} ${step.on ? 'ligado' : 'desligado'}.`);
    }
    let speech: string | null = step.type === 'say' ? step.text : null;
    if (step.type === 'app' || step.type === 'command') {
      speech = await settle(step.type === 'app'
        ? await api<ChatResult>('/actions', { tool: 'open_application', arguments: { app_name: step.name } })
        : await sendMessage(step.text, true, fastVoice));
      if (speech === null) return false;
    }
    if (speech !== null && !signal.aborted) {
      setMessages((previous) => [...previous, { role: 'assistant', content: speech }]);
      if (step.type !== 'app') await voice.play(speech);
    }
    return true;
  }

  async function runRoutine(routine: Routine) {
    const run = new AbortController();
    voice.prepare();
    setRoutineRun(run);
    setView('panel');
    log(`Rotina ${routine.name}`);
    try {
      for (const step of routine.steps) {
        if (run.signal.aborted) break;
        setBusy(describeStep(step));
        try {
          if (!await runStep(step, run.signal)) {
            log('Rotina interrompida, porque você recusou a ação.');
            return;
          }
        } catch (failure) {
          // One unavailable device or model should not stop the other steps.
          log(`${describeStep(step)}: ${failure instanceof Error ? failure.message : 'falhou.'}`);
        }
      }
      if (run.signal.aborted) { log('Rotina interrompida.'); return; }
      const finished = await api<Routine>(`/routines/${routine.id}/ran`, {});
      setRoutines((previous) => previous.map((item) => item.id === finished.id ? finished : item));
    } finally {
      setRoutineRun(null);
    }
  }

  const startDueRoutines = useEffectEvent(async () => {
    if (!online || busy || approval || listening || document.querySelector('dialog[open]')) return;
    try {
      const due = await api<Routine[]>('/routines/due', { opened: opened.current });
      opened.current = false;
      if (due.length) await action('Iniciando rotina', async () => { for (const routine of due) await runRoutine(routine); });
    } catch { /* The next check tries again. */ }
  });

  useEffect(() => {
    if (!online) return;
    void startDueRoutines();
    const timer = window.setInterval(() => void startDueRoutines(), 15000);
    return () => window.clearInterval(timer);
  }, [online]);

  function changeByName(active: boolean) {
    setByName(active);
    setCalled(false);
    voice.setLevel(0);
    localStorage.setItem('atlas-by-name', String(active));
  }

  const microphonePaused = useEffectEvent(() =>
    !online || !!busy || !!approval || listening || voice.speaking || voice.preparing);
  const hearLevel = useEffectEvent((level: number) => voice.setLevel(level));
  const hearName = useEffectEvent((waiting: boolean) => {
    setCalled(waiting);
    const audio = waiting ? voice.prepare() : null;
    if (audio?.state === 'running') chime(audio);
  });
  const hearCommand = useEffectEvent((command: string, recognition: number) => {
    voice.prepare();
    setVoiceTimes({ recognition });
    void action('Processando pedido', () => sendPrompt(command, true, recognition));
  });
  const loseMicrophone = useEffectEvent((message: string) => {
    changeByName(false);
    setError(message);
  });

  useEffect(() => {
    if (!byName) return;
    const session = new AbortController();
    listenForName({
      paused: () => microphonePaused(),
      onLevel: (level) => hearLevel(level),
      onCalled: (waiting) => hearName(waiting),
      onCommand: (command, recognition) => hearCommand(command, recognition),
      onError: setError,
      onLost: (message) => loseMicrophone(message),
    }, session.signal).catch(() => {
      if (!session.signal.aborted) loseMicrophone('Não consegui abrir o microfone. Confira a permissão no Windows e ative de novo.');
      session.abort();
    });
    return () => session.abort();
  }, [byName]);

  async function createReview(target: string, includeTests: boolean) {
    const report = await api<Report>('/reports', { project: target, include_tests: includeTests });
    record(report);
    return report;
  }

  async function sendPrompt(message: string, spoken: boolean, recognition?: number) {
    const started = performance.now();
    function deliver(result: ChatResult) {
      const reply = performance.now() - started;
      if (recognition !== undefined) {
        const timing = { recognition, reply, ollama: result.ollama_timing };
        setVoiceTimes(timing);
        show(result, spoken, (playback) => setVoiceTimes({ ...timing, playback }));
      } else {
        show(result, spoken);
      }
    }
    setMessages((previous) => [...previous, { role: 'user', content: message }]);
    setInput('');
    const { routine } = await api<{ routine: Routine | null }>('/routines/match', { text: message });
    if (routine) {
      await runRoutine(routine);
      return;
    }
    const lower = message.toLocaleLowerCase('pt-BR');
    const matches = projects.filter((item) => lower.includes(item.toLocaleLowerCase('pt-BR')));
    const target = matches.length === 1 && /revis|relat[oó]rio/.test(lower) ? matches[0] : '';
    setBusy(target ? 'Consultando projeto' : 'Processando pedido');
    if (target) {
      await createReview(target, /teste|pytest/.test(lower));
      deliver({ response: `Relatório de ${target} disponível na tela Projetos.` });
      return;
    }
    deliver(await sendMessage(message, spoken, recognition !== undefined && fastVoice));
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    const message = input.trim();
    if (!message || busy || approval || listening) return;
    voice.prepare();
    void action('Processando pedido', () => sendPrompt(message, speak));
  }

  const voiceState: VoiceState = listening || (called && !busy) ? 'listening' : approval ? 'approval' :
    voice.speaking ? 'speaking' : busy || voice.preparing ? 'thinking' : 'idle';
  const voiceStatus = !online ? 'Sem conexão' : listening || (called && !busy) ? 'Ouvindo' : approval ? 'Aguardando aprovação' :
    voice.speaking ? 'Falando' : busy || (voice.preparing ? 'Preparando áudio' : byName ? `Diga “${name}”` : 'Em espera');
  const blocked = !online || !!busy || !!approval || listening;
  const current = views.find((item) => item.id === view)!;
  const activeRoutines = routines.filter((routine) => routine.enabled);

  function startRoutine(routine: Routine) {
    voice.prepare();
    void action('Iniciando rotina', () => runRoutine(routine));
  }

  function decide(approved: boolean) {
    if (!approval) return;
    if (routineDecision.current) {
      voice.stop();
      setApproval(null);
      routineDecision.current(approved);
      return;
    }
    if (spokenApproval.current) voice.prepare();
    voice.stop();
    void action('Processando decisão', async () => {
      setApproval(null);
      show(await api<ChatResult>(`/approvals/${approval.id}`, { approved }), spokenApproval.current);
    });
  }

  return <div className="shell" data-menu={menu && view !== 'panel'}>
    <nav className="sidebar" aria-label="Telas do Atlas">
      <div className="wordmark">{name}</div>
      {views.map((item, index) => <div className="nav-item" key={item.id}>
        {views[index - 1]?.group !== item.group && <p className="eyebrow">{item.group}</p>}
        <button aria-current={view === item.id ? 'page' : undefined} aria-label={item.label} title={item.label} onClick={() => setView(item.id)}>
          <Icon name={item.icon} /><span>{item.label}</span></button>
      </div>)}
    </nav>
    <div className="workspace">
      <header className="topbar">
        {view === 'panel' ? <h1 className="wordmark">{name}</h1>
          : <button className="icon-button menu-toggle" aria-label="Mostrar ou recolher o menu" aria-expanded={menu} onClick={() => setMenu(!menu)}><Icon name="menu" /></button>}
        <span className="status" data-online={online}>{online ? 'Online' : 'Sem conexão'}</span>
        {view !== 'panel' && <span className="state-label" data-voice={voiceState}>{voiceStatus}</span>}
        <Clock />
      </header>
      {error && <div className="error banner" role="alert"><p>{error}</p>
        <button className="icon-button" aria-label="Fechar aviso" onClick={() => setError('')}><Icon name="close" /></button></div>}

      <main className="hud" hidden={view !== 'panel'}>
        <div className="hud-side">
          <section className="card"><h2>Áudio</h2><AudioMeter level={voice.level} /></section>
          <section className="card">
            <h2>Última resposta por voz</h2>
            <dl className="readout">
              <div><dt>Transcrição</dt><dd>{seconds(voiceTimes?.recognition)}</dd></div>
              <div><dt>Resposta</dt><dd>{seconds(voiceTimes?.reply)}</dd></div>
              <div><dt>Áudio</dt><dd>{seconds(voiceTimes?.playback)}</dd></div>
              {voiceTimes?.ollama && <>
                <div><dt>Carregar modelo</dt><dd>{seconds(voiceTimes.ollama.load_ms)}</dd></div>
                <div><dt>Ler contexto</dt><dd>{seconds(voiceTimes.ollama.prompt_ms)}</dd></div>
                <div><dt>Gerar texto</dt><dd>{seconds(voiceTimes.ollama.generation_ms)}</dd></div>
              </>}
            </dl>
            <p className="model">{voiceTimes?.ollama?.model ?? model}</p>
            {fastModel && <label className="checkbox">
              <input type="checkbox" checked={fastVoice} onChange={(event) => {
                setFastVoice(event.target.checked);
                localStorage.setItem('atlas-fast-voice', String(event.target.checked));
              }} disabled={listening || !!busy} /> Voz rápida ({fastModel})
            </label>}
          </section>
          <section className="card">
            <h2>Rotinas</h2>
            {activeRoutines.length ? <ul className="quick">{activeRoutines.slice(0, 5).map((routine) => <li key={routine.id}>
              <button disabled={blocked} onClick={() => startRoutine(routine)}><Icon name="play" />{routine.name}</button></li>)}</ul>
              : <button onClick={() => setView('routines')}><Icon name="add" />Criar a primeira</button>}
          </section>
        </div>

        <section className="core" aria-label="Conversa por voz">
          <p className="state-label" role="status" data-voice={voiceState}>{voiceStatus}</p>
          <VoiceOrb state={voiceState} level={voice.level} />
          <label className="checkbox by-name">
            <input type="checkbox" checked={byName} disabled={!online || listening} onChange={(event) => {
              voice.prepare();
              changeByName(event.target.checked);
            }} /> Atender quando eu disser “{name}”
          </label>
          <div className="actions voice-controls">
            <Microphone disabled={!online || !!busy || !!approval} onError={setError}
              audioContext={() => { voice.stop(); return voice.prepare(); }}
              onLevel={voice.setLevel} onState={setListening} onAudio={(blob) => {
                void action('Transcrevendo', async () => {
                  setVoiceTimes(null);
                  const started = performance.now();
                  const { text } = await uploadMedia<{ text: string }>('/transcribe', blob);
                  const recognition = performance.now() - started;
                  setVoiceTimes({ recognition });
                  await sendPrompt(text, true, recognition);
                });
              }} />
            {routineRun ? !approval && <button type="button" onClick={() => { routineRun.abort(); voice.stop(); }}>Parar rotina</button>
              : (voice.speaking || voice.preparing) && <button type="button" onClick={voice.stop}>Parar voz</button>}
          </div>
        </section>

        <section className="card chat" aria-label="Conversa">
          <h2>Conversa</h2>
          <div className="messages" ref={messageList} aria-live="polite">
            {!messages.length && <p className="muted">Fale com o Atlas ou escreva um pedido para começar.</p>}
            {messages.map((message, index) => message.role === 'routine'
              ? <p className="routine-log" key={index}>{message.content}</p>
              : <article key={index} className={message.role}>
                <strong>{message.role === 'user' ? 'Você' : name}</strong>
                <p>{message.content}</p>
              </article>)}
          </div>
          {approval && <section className="approval">
            <h3>{actionLabels[approval.tool] || approval.tool}</h3>
            {approval.tool === 'save_note' ? <>
              <p>{approval.arguments.mode === 'append' ? 'Acrescentar texto' : 'Criar arquivo'} em <strong>{String(approval.arguments.path)}</strong></p>
              <pre>{String(approval.arguments.content)}</pre>
            </> : labeledTools.has(approval.tool) ? <dl className="details">
              {Object.entries(approval.arguments).map(([label, value]) => <div key={label}><dt>{label}</dt><dd>{String(value)}</dd></div>)}
            </dl> : <pre>{approval.tool === 'open_file'
              ? String(approval.arguments.file) : approval.tool === 'open_url' || approval.tool === 'open_page'
              ? String(approval.arguments.url) : approval.tool === 'search_web'
              ? String(approval.arguments.query) : approval.tool === 'open_application'
              ? String(approval.arguments.app_name) : approval.tool === 'control_device'
              ? `${approval.arguments.action} ${approval.arguments.device}` : JSON.stringify(approval.arguments, null, 2)}</pre>}
            <div className="actions">
              <button className="primary" disabled={!!busy} onClick={() => decide(true)}>Aprovar</button>
              <button disabled={!!busy} onClick={() => decide(false)}>Recusar</button>
            </div>
          </section>}
          <form className="composer" onSubmit={submit}>
            <input aria-label="Pedido ao Atlas" placeholder={`Escreva para ${name}`} value={input} onChange={(event) => setInput(event.target.value)} />
            <button className="primary" disabled={!input.trim() || blocked}>Enviar</button>
          </form>
          <div className="media">
            <label className="checkbox"><input type="checkbox" checked={speak} onChange={(event) => {
              setSpeak(event.target.checked);
              if (event.target.checked) voice.prepare();
              else voice.stop();
            }} /> Ler também respostas digitadas</label>
            <button disabled={blocked} onClick={() => {
              const question = input.trim() || 'Descreva o que está visível nesta janela.';
              void action('Lendo janela', async () => {
                const image = await captureWindow();
                const result = await uploadMedia<{ response: string }>(`/vision?question=${encodeURIComponent(question)}`, image);
                setMessages((previous) => [...previous, { role: 'user', content: question }]);
                setInput('');
                show(result);
              });
            }}>Ler janela ou aba</button>
          </div>
        </section>
      </main>

      {view !== 'panel' && <main className="page">
        <header className="page-title"><Icon name={current.icon} /><div><h1>{current.label}</h1><p>{current.detail}</p></div></header>
        {view === 'routines' && <Routines routines={routines} change={setRoutines} disabled={blocked} run={startRoutine} onError={setError} />}
        {view === 'devices' && <Devices />}
        {view === 'connections' && <Connections openDevices={() => setView('devices')} />}
        {view === 'documents' && <Documents disabled={blocked} run={(operation) => {
          void action('Indexando documentos', operation);
        }} />}
        {view === 'actions' && <PersonalActions disabled={blocked} run={(request) => {
          void action('Preparando ação', async () => show(await api<ChatResult>('/actions', request)));
        }} />}
        {view === 'projects' && <section className="card">
          {projects.length > 0 ? <form className="stack" onSubmit={(event) => {
            event.preventDefault();
            void action('Consultando projeto', async () => { await createReview(project, withTests); });
          }}>
            <label htmlFor="project">Projeto</label>
            <select id="project" value={project} onChange={(event) => setProject(event.target.value)}>
              {projects.map((item) => <option key={item}>{item}</option>)}
            </select>
            <label className="checkbox"><input type="checkbox" checked={withTests} onChange={(event) => setWithTests(event.target.checked)} /> Incluir testes</label>
            <button className="primary" disabled={blocked}>Gerar relatório</button>
          </form> : <p className="muted">Cadastre seus projetos em <code>data/projects.json</code>.</p>}
          <Reports reports={reports} busy={busy || (approval || listening ? 'Aguardando' : '')} decide={(report, approved) => {
            void action(approved ? 'Executando testes' : 'Registrando recusa', async () => {
              record(await api<Report>(`/reports/${report.id}/decision`, { approved }));
            });
          }} />
        </section>}
      </main>}
    </div>
  </div>;
}

export default App;
