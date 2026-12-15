import { useMemo, useState } from 'react';
import { Pencil, Plus, Trash2 } from 'lucide-react';
import { Button, Card, EmptyState, ErrorBox, Pagination, SearchBox, Select, Table, useConfirm } from './ui.jsx';
import { FormModal, del, patch, post } from './forms.jsx';
import { useAction, useDebounced, useList } from '../hooks/useApi.js';

/**
 * A complete list + create + edit + delete screen from a config, so most admin and staff screens need no custom code.
 *
 * <CrudPage title endpoint columns fields
 *   filters={[{ name:'status', label:'Status', options:[...] }]}  search="search"
 *   canCreate canEdit canDelete rowActions={[{ label, icon, show(row), onClick(row, reload), variant }]}
 *   toBody(values, editing) transformInitial(row) createLabel emptyText pageSize extraHeader />
 */
export default function CrudPage({
  title, subtitle, endpoint, columns, fields, filters = [], search, canCreate = true, canEdit = true, canDelete = false, rowActions = [],
  createLabel = 'Add', editTitle, newTitle, emptyText = 'Nothing here yet.', pageSize = 25, transformInitial, toBody, headerExtra, card = true, multipart, size = 'md', onChanged, onRowClick,
}) {
  const [filterValues, setFilterValues] = useState({});
  const [q, setQ] = useState('');
  const dq = useDebounced(q);
  const params = useMemo(() => ({ ...filterValues, ...(search ? { [search]: dq } : {}) }), [filterValues, dq, search]);
  const list = useList(endpoint, { pageSize, filters: params });
  const [editing, setEditing] = useState(null);   // null closed, {} new, row = edit
  const [confirm, dialog] = useConfirm();
  const [run] = useAction();

  const save = async (values) => {
    const body = toBody ? toBody(values, editing?.id ? editing : null) : values;
    if (editing?.id) await patch(`${endpoint}${editing.id}/`, body); else await post(endpoint, body, multipart ? { headers: { 'Content-Type': 'multipart/form-data' } } : undefined);
    list.reload(); onChanged?.();
  };
  const remove = async (row) => {
    if (!(await confirm({ title: 'Delete this record?', text: 'This cannot be undone.', danger: true, confirmLabel: 'Delete' }))) return;
    run(() => del(`${endpoint}${row.id}/`), { success: 'Deleted', onDone: () => { list.reload(); onChanged?.(); } });
  };
  const cols = [...columns];
  if (canEdit || canDelete || rowActions.length) {
    cols.push({
      key: '_actions', header: '', className: 'text-right', render: (r) => (
        <div className="flex justify-end gap-1.5" onClick={(e) => e.stopPropagation()}>
          {rowActions.filter((a) => !a.show || a.show(r)).map((a) => <Button key={a.label} size="sm" variant={a.variant || 'secondary'} icon={a.icon} onClick={() => a.onClick(r, () => { list.reload(); onChanged?.(); })}>{a.label}</Button>)}
          {canEdit && (!canEdit.call || canEdit(r)) && <Button size="sm" variant="secondary" icon={Pencil} onClick={() => setEditing(r)} aria-label="Edit">Edit</Button>}
          {canDelete && <Button size="sm" variant="ghost" icon={Trash2} onClick={() => remove(r)} aria-label="Delete" className="text-bad-400 hover:text-bad-400" />}
        </div>
      ),
    });
  }

  const toolbar = (
    <div className="flex flex-wrap items-center gap-2">
      {search && <SearchBox value={q} onChange={setQ} placeholder="Search..." />}
      {filters.map((f) => (
        <Select key={f.name} className="w-auto min-w-[9rem]" aria-label={f.label} value={filterValues[f.name] ?? ''} onChange={(e) => setFilterValues((v) => ({ ...v, [f.name]: e.target.value }))} options={f.options} placeholder={f.label} />
      ))}
      {headerExtra}
      {canCreate && <Button icon={Plus} onClick={() => setEditing({})}>{createLabel}</Button>}
    </div>
  );
  const body = list.error ? <ErrorBox error={list.error} onRetry={list.reload} /> : (
    <>
      <Table columns={cols} rows={list.rows} loading={list.loading} onRowClick={onRowClick} empty={<EmptyState title={emptyText} action={canCreate && <Button icon={Plus} onClick={() => setEditing({})}>{createLabel}</Button>} />} />
      <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
    </>
  );
  return (
    <>
      {card ? <Card title={title} subtitle={subtitle} actions={toolbar} padded={false}>{body}</Card> : <>{toolbar}<div className="mt-4">{body}</div></>}
      <FormModal open={Boolean(editing)} onClose={() => setEditing(null)} title={editing?.id ? editTitle || `Edit ${title?.toLowerCase?.() || 'record'}` : newTitle || createLabel} fields={fields}
        initial={editing?.id ? (transformInitial ? transformInitial(editing) : editing) : {}} onSubmit={save} multipart={multipart} size={size} submitLabel={editing?.id ? 'Save changes' : 'Create'} />
      {dialog}
    </>
  );
}
