import { useEffect, useState, type ReactNode } from 'react';
import { api } from './api';
import { Icon } from './Icon';

export type SetupId = 'calendar' | 'github' | 'chrome' | 'files';

interface SetupProps { connected: boolean; changed: () => void }

const tokenPage = 'https://github.com/settings/personal-access-tokens/new?name=Atlas'
  + '&description=Assistente+pessoal+no+meu+computador&expires_in=90&contents=read&pull_requests=read&issues=write';

function useAttempt(changed: () => void) {
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState('');
  async function attempt(operation: () => Promise<unknown>) {
    setBusy(true);
    setError('');
    try {
      await operation();
      changed();
      return true;
    } catch (failure) {
      setError(failure instanceof Error ? failure.message : 'Não foi possível conectar.');
      return false;
    } finally {
      setBusy(false);
    }
  }
  return { busy, error, attempt };
}

function SecretForm({ id, field, label, connected, changed, children }: SetupProps & {
  id: 'calendar' | 'github'; field: 'url' | 'token'; label: string; children: ReactNode;
}) {
  const [secret, setSecret] = useState('');
  const { busy, error, attempt } = useAttempt(changed);
  return <>
    {children}
    <form className="stack" onSubmit={(event) => {
      event.preventDefault();
      void attempt(async () => {
        await api(`/connections/${id}`, { [field]: secret }, 'PUT');
        setSecret('');
      });
    }}>
      <label htmlFor={`${id}-secret`}>{label}</label>
      <input id={`${id}-secret`} type="password" autoComplete="off" required value={secret} onChange={(event) => setSecret(event.target.value)} />
      <button className="primary" disabled={busy}>{busy ? 'Conectando…' : connected ? 'Trocar' : 'Conectar'}</button>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
  </>;
}

function ChromeSetup({ changed }: SetupProps) {
  const { busy, error, attempt } = useAttempt(changed);
  return <>
    <ol>
      <li>No Chrome 144 ou mais novo, digite <code>chrome://inspect/#remote-debugging</code> na barra de endereço.</li>
      <li>Marque <strong>Allow remote debugging for this browser instance</strong>.</li>
      <li>Clique em <strong>Conectar</strong> aqui e em <strong>Permitir</strong> (Allow) na pergunta que aparece no Chrome.</li>
    </ol>
    <p className="muted">Essa opção do Chrome dá controle total do navegador, com os sites em que você está conectado, a qualquer programa que você permitir.
      O Atlas só lista abas, lê o texto de uma aba e abre páginas. Ler e abrir pedem sua aprovação. Se o Chrome perguntar sem você ter pedido nada ao Atlas, recuse.</p>
    <button className="primary" disabled={busy} onClick={() => void attempt(() => api('/connections/chrome', {}, 'PUT'))}>
      {busy ? 'Aguardando o Chrome…' : 'Conectar'}</button>
    {error && <p className="error" role="alert">{error}</p>}
  </>;
}

function FilesSetup({ changed }: SetupProps) {
  const [folders, setFolders] = useState<string[]>([]);
  const [suggestions, setSuggestions] = useState<string[]>([]);
  const [path, setPath] = useState('');
  const { busy, error, attempt } = useAttempt(changed);

  useEffect(() => {
    api<{ folders: string[]; suggestions: string[] }>('/connections/files').then((found) => {
      setFolders(found.folders);
      setSuggestions(found.suggestions);
    }).catch(() => undefined);
  }, []);

  function save(next: string[]) {
    return attempt(async () => {
      const saved = await api<{ folders: string[] }>('/connections/files', { folders: next }, 'PUT');
      setFolders(saved.folders);
    });
  }

  const missing = suggestions.filter((item) => !folders.includes(item));
  return <>
    <p className="muted">O Atlas procura e lê arquivos só nas pastas desta lista, com as subpastas. Abrir um arquivo na tela pede sua aprovação.</p>
    {folders.length > 0 && <ul className="folders">{folders.map((folder) => <li key={folder}>
      <code>{folder}</code>
      <button className="icon-button" aria-label={`Remover ${folder}`} disabled={busy} onClick={() => void save(folders.filter((item) => item !== folder))}><Icon name="trash" /></button>
    </li>)}</ul>}
    {missing.length > 0 && <div className="chips">{missing.map((folder) => <button className="chip dashed" key={folder} title={folder} disabled={busy}
      onClick={() => void save([...folders, folder])}><Icon name="add" />{folder.split(/[\\/]/).pop()}</button>)}</div>}
    <form className="stack" onSubmit={(event) => {
      event.preventDefault();
      void save([...folders, path]).then((saved) => { if (saved) setPath(''); });
    }}>
      <label htmlFor="folder-path">Outra pasta</label>
      <input id="folder-path" required placeholder="C:\Projetos" value={path} onChange={(event) => setPath(event.target.value)} />
      <button disabled={busy}>Adicionar pasta</button>
    </form>
    {error && <p className="error" role="alert">{error}</p>}
  </>;
}

export function ConnectionSetup({ id, ...props }: SetupProps & { id: SetupId }) {
  if (id === 'chrome') return <ChromeSetup {...props} />;
  if (id === 'files') return <FilesSetup {...props} />;
  if (id === 'github') return <SecretForm id="github" field="token" label="Token do GitHub" {...props}>
    <ol>
      <li>Abra <a href={tokenPage} target="_blank" rel="noreferrer">a página de novo token do GitHub</a>. As permissões já vêm marcadas.</li>
      <li>Em <strong>Repository access</strong>, escolha os repositórios que o Atlas pode ver.</li>
      <li>Gere o token e cole aqui.</li>
    </ol>
    <p className="muted">O Atlas consulta sem perguntar e só abre uma issue com a sua aprovação. O token vence em 90 dias e fica salvo sem criptografia, só neste computador.</p>
  </SecretForm>;
  return <SecretForm id="calendar" field="url" label="Endereço secreto no formato iCal" {...props}>
    <ol>
      <li>No computador, abra <a href="https://calendar.google.com/calendar/r/settings" target="_blank" rel="noreferrer">as configurações do Google Agenda</a>.</li>
      <li>À esquerda, em <strong>Configurações das minhas agendas</strong>, clique na sua agenda e em <strong>Integrar agenda</strong>.</li>
      <li>Copie o <strong>Endereço secreto no formato iCal</strong> e cole aqui.</li>
    </ol>
    <p className="muted">Outras agendas com endereço iCal também servem para consulta. Quem tem esse endereço lê sua agenda. Ele fica salvo sem criptografia, só neste computador.</p>
  </SecretForm>;
}
