import { useEffect, useState } from 'react';
import { api, type IndexSummary, type KnowledgeBase } from './api';

function describe({ indexed, unchanged, removed, failed }: IndexSummary) {
  return [
    `Indexados: ${indexed.length}. Sem alteração: ${unchanged}. Removidos: ${removed.length}.`,
    ...failed.map((item) => `${item.name}: ${item.reason}.`),
  ].join(' ');
}

export function Documents({ disabled, run }: {
  disabled: boolean;
  run: (operation: () => Promise<void>) => void;
}) {
  const [base, setBase] = useState<KnowledgeBase | null>(null);
  const [summary, setSummary] = useState('');

  useEffect(() => {
    api<KnowledgeBase>('/documents').then(setBase).catch(() => setBase(null));
  }, []);

  return <section className="card documents" aria-label="Documentos">
    <h2>Documentos</h2>
    {base && <p className="muted">Coloque PDFs e textos em <code>{base.folder}</code> e atualize. Suas notas também entram.</p>}
    <button type="button" disabled={disabled} onClick={() => run(async () => {
      setSummary('');
      setSummary(describe(await api<IndexSummary>('/documents/index', {})));
      setBase(await api<KnowledgeBase>('/documents'));
    })}>Atualizar documentos</button>
    {summary && <p role="status">{summary}</p>}
    {!!base?.documents.length && <ul>
      {base.documents.map((item) => <li key={item.path} title={item.path}>{item.name}</li>)}
    </ul>}
  </section>;
}
