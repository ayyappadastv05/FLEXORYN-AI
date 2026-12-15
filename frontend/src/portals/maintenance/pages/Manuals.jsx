import { useState } from 'react';
import { BookOpen, FileText, Search, Sparkles } from 'lucide-react';
import { api, errMsg } from '../../../api/client.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useFetch } from '../../../hooks/useApi.js';
import CrudPage from '../../../components/Crud.jsx';
import { Badge, Button, Card, EmptyState, Input, Note, PageHeader, Select, Spinner } from '../../../components/ui.jsx';
import { useToast } from '../../../components/Toast.jsx';

export default function Manuals() {
  const { role } = useAuth();
  const toast = useToast();
  const types = useFetch('/api/equipment/types/');
  const [text, setText] = useState('');
  const [type, setType] = useState('');
  const [mode, setMode] = useState('ask');
  const [busy, setBusy] = useState(false);
  const [res, setRes] = useState(null);

  const go = async (e) => {
    e.preventDefault(); if (!text.trim()) return;
    setBusy(true); setRes(null);
    try {
      if (mode === 'ask') setRes({ kind: 'ask', ...(await api.post('/api/manuals/ask/', { question: text, ...(type ? { equipment_type: type } : {}) })).data });
      else setRes({ kind: 'search', rows: (await api.get('/api/manuals/search/', { params: { q: text, ...(type ? { equipment_type: type } : {}) } })).data });
    } catch (x) { toast.error(errMsg(x)); } finally { setBusy(false); }
  };
  return (
    <>
      <PageHeader title="Equipment manuals" subtitle="Upload manuals and checklists, then search them or ask a question. Answers always cite the manual passages they came from." />
      <Card title="Ask the manuals" className="mb-6">
        <form onSubmit={go} className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <Button type="button" size="sm" variant={mode === 'ask' ? 'primary' : 'secondary'} icon={Sparkles} onClick={() => setMode('ask')}>Ask a question</Button>
            <Button type="button" size="sm" variant={mode === 'search' ? 'primary' : 'secondary'} icon={Search} onClick={() => setMode('search')}>Keyword search</Button>
          </div>
          <div className="flex flex-wrap gap-2">
            <Input className="min-w-[240px] flex-1" value={text} onChange={(e) => setText(e.target.value)} placeholder={mode === 'ask' ? 'For example: why is the treadmill belt slipping?' : 'belt tension'} aria-label="Question" />
            <Select className="w-auto" aria-label="Machine type" value={type} onChange={(e) => setType(e.target.value)} options={types.data || []} placeholder="Any machine type" />
            <Button type="submit" loading={busy} disabled={!text.trim()}>{mode === 'ask' ? 'Ask' : 'Search'}</Button>
          </div>
        </form>
        {busy && <div className="mt-4 flex items-center gap-2 text-sm text-ink-400"><Spinner className="h-4 w-4" />Searching the manuals...</div>}
        {res?.kind === 'ask' && (
          <div className="mt-5 space-y-3">
            <div className="flex items-center gap-2"><Badge tone={res.source === 'gemini' ? 'blue' : 'gray'}>{res.source === 'gemini' ? 'AI-assisted answer' : 'Manual excerpts (no AI summary)'}</Badge></div>
            <p className="whitespace-pre-wrap rounded-xl border border-navy-600/60 bg-navy-900/50 p-4 text-sm text-ink-100">{res.answer}</p>
            {res.citations?.length > 0 && <div className="flex flex-wrap gap-2">{res.citations.map((c, i) => <span key={i} className="inline-flex items-center gap-1 rounded-full bg-navy-700 px-3 py-1 text-xs text-ink-300"><BookOpen className="h-3 w-3" />[{i + 1}] {c.document}</span>)}</div>}
            <Note tone="orange">Check the answer against the manual before acting. Only qualified technicians should open motors or electronics.</Note>
          </div>
        )}
        {res?.kind === 'search' && (res.rows.length === 0 ? <EmptyState icon={FileText} title="No matching passages" text="Try different words, or upload the manual for this machine." /> : (
          <ul className="mt-5 space-y-3">{res.rows.map((r, i) => <li key={i} className="rounded-xl border border-navy-600/60 p-4"><p className="mb-1 text-xs font-semibold text-lime-300">{r.document}</p><p className="text-sm text-ink-200">{r.text}</p></li>)}</ul>
        ))}
      </Card>
      <CrudPage endpoint="/api/manuals/" title="Manual library" multipart canEdit={false} canDelete={role === 'admin'} createLabel="Upload manual" emptyText="No manuals uploaded yet."
        fields={[
          { name: 'title', label: 'Title', required: true, span: 1 }, { name: 'brand', label: 'Brand', span: 1 },
          { name: 'equipment_type', label: 'Machine type', type: 'select', options: types.data || [], required: true },
          { name: 'file', label: 'File (PDF or text)', type: 'file', accept: '.pdf,.txt,.md', required: true, hint: 'Text is extracted and indexed so it can be searched. Scanned images are not read.' },
        ]}
        columns={[
          { key: 'title', header: 'Manual', render: (r) => <span className="font-medium text-ink-100">{r.title}</span> }, { key: 'equipment_type_label', header: 'Machine type' }, { key: 'brand', header: 'Brand' },
          { key: 'chunk_count', header: 'Indexed passages', render: (r) => (r.chunk_count ? r.chunk_count : <Badge tone="orange">{r.status_note || 'Not indexed'}</Badge>) }, { key: 'uploaded_by_name', header: 'Uploaded by' },
        ]} />
    </>
  );
}
