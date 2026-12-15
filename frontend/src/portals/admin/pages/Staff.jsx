import { useState } from 'react';
import { Copy, Pencil, Plus, UserCog } from 'lucide-react';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useDebounced, useList } from '../../../hooks/useApi.js';
import { Badge, Button, Card, EmptyState, ErrorBox, Modal, Note, PageHeader, Pagination, SearchBox, Select, Table } from '../../../components/ui.jsx';
import { FormModal, patch, post } from '../../../components/forms.jsx';
import { useToast } from '../../../components/Toast.jsx';
import { fdate, titleCase } from '../../../lib/format.js';

const ROLES = [{ value: 'trainer', label: 'Trainer' }, { value: 'maintenance', label: 'Maintenance technician' }, { value: 'admin', label: 'Administrator' }];
const ROLE_TONE = { trainer: 'blue', maintenance: 'orange', admin: 'purple', client: 'gray' };
const PROFILE_KEYS = ['specialization', 'experience_years', 'certifications', 'bio', 'employee_id', 'skills'];

const fields = (editing) => [
  { name: 'full_name', label: 'Full name', required: true, span: 1 },
  { name: 'email', label: 'Email (used to sign in)', type: 'email', required: true, span: 1 },
  { name: 'phone', label: 'Phone', span: 1 },
  { name: 'role', label: 'Role', type: 'select', options: ROLES, required: true, span: 1, hint: editing ? 'A role cannot be changed after the account is created.' : undefined },
  { name: 'specialization', label: 'Specialization', show: (v) => v.role === 'trainer', span: 1 },
  { name: 'experience_years', label: 'Years of experience', type: 'number', min: 0, show: (v) => v.role === 'trainer', span: 1 },
  { name: 'certifications', label: 'Certifications', show: (v) => v.role === 'trainer' },
  { name: 'bio', label: 'Short bio', type: 'textarea', show: (v) => v.role === 'trainer' },
  { name: 'employee_id', label: 'Employee ID', show: (v) => v.role === 'maintenance', span: 1 },
  { name: 'skills', label: 'Skills', show: (v) => v.role === 'maintenance', span: 1 },
  { name: 'password', label: editing ? 'Set a new password' : 'Password', type: 'password', autoComplete: 'new-password',
    hint: editing ? 'Leave blank to keep the current password. A new one must be changed at the next sign in.' : 'Leave blank to generate a temporary password. The person must change it at first sign in.' },
  { name: 'is_active', label: 'Account active', type: 'checkbox', hint: 'Suspended people cannot sign in. Their history stays.' },
];

export default function Staff() {
  const { user } = useAuth();
  const toast = useToast();
  const [q, setQ] = useState('');
  const search = useDebounced(q);
  const [role, setRole] = useState('');
  const [active, setActive] = useState('');
  const list = useList('/api/users/', { filters: { search, role, is_active: active } });
  const [editing, setEditing] = useState(null);
  const [temp, setTemp] = useState(null);

  const save = async (values) => {
    const body = { ...values }; const profile = {};
    PROFILE_KEYS.forEach((k) => { if (k in body) { profile[k] = body[k]; delete body[k]; } });
    if (!body.password) delete body.password;
    if (editing?.id) delete body.role;
    if (Object.keys(profile).length) body.profile = profile;
    if (editing?.id) await patch(`/api/users/${editing.id}/`, body);
    else {
      const made = await post('/api/users/', { ...body, is_active: body.is_active ?? true });
      if (made.temporary_password) setTemp({ name: made.full_name, email: made.email, password: made.temporary_password });
    }
    list.reload();
  };

  return (
    <>
      <PageHeader title="Staff accounts" subtitle="Trainers, maintenance technicians and administrators. Suspend an account instead of deleting it so history stays intact."
        actions={<Button icon={Plus} onClick={() => setEditing({})}>Add staff member</Button>} />
      <Note tone="blue" icon={UserCog} title="Members register themselves">Member accounts are created on the sign-up page. Use this screen for people who work at the gym.</Note>
      <div className="mt-4">
        <Card padded={false} title="People" actions={
          <div className="flex flex-wrap items-center gap-2">
            <SearchBox value={q} onChange={setQ} placeholder="Search name or email" />
            <Select className="w-auto min-w-[9rem]" aria-label="Role" value={role} onChange={(e) => setRole(e.target.value)} placeholder="All roles" options={[...ROLES, { value: 'client', label: 'Member' }]} />
            <Select className="w-auto min-w-[9rem]" aria-label="Status" value={active} onChange={(e) => setActive(e.target.value)} placeholder="Any status" options={[{ value: 'true', label: 'Active' }, { value: 'false', label: 'Suspended' }]} />
          </div>}>
          {list.error ? <div className="p-5"><ErrorBox error={list.error} onRetry={list.reload} /></div> : <>
            <Table rows={list.rows} loading={list.loading} empty={<EmptyState title="No accounts match" />} columns={[
              { key: 'full_name', header: 'Name', render: (r) => <><span className="font-medium text-ink-100">{r.full_name}</span>{r.id === user.id && <Badge className="ml-2">You</Badge>}<span className="block text-xs text-ink-500">{r.email}</span></> },
              { key: 'role', header: 'Role', render: (r) => <Badge tone={ROLE_TONE[r.role]}>{r.role === 'client' ? 'Member' : titleCase(r.role)}</Badge> },
              { key: 'detail', header: 'Details', render: (r) => r.profile_data?.specialization || r.profile_data?.employee_id || r.profile_data?.skills || <span className="text-ink-500">-</span> },
              { key: 'is_active', header: 'Status', render: (r) => <Badge tone={r.is_active ? 'green' : 'red'} dot>{r.is_active ? 'Active' : 'Suspended'}</Badge> },
              { key: 'date_joined', header: 'Joined', render: (r) => fdate(r.date_joined) },
              { key: 'a', header: '', className: 'text-right', render: (r) => (r.role === 'client' ? null : <Button size="sm" variant="secondary" icon={Pencil} onClick={() => setEditing(r)}>Edit</Button>) },
            ]} />
            <Pagination page={list.page} count={list.count} pageSize={list.pageSize} onPage={list.setPage} />
          </>}
        </Card>
      </div>
      <FormModal open={Boolean(editing)} onClose={() => setEditing(null)} size="lg" title={editing?.id ? `Edit ${editing.full_name}` : 'Add staff member'} fields={fields(Boolean(editing?.id))}
        initial={editing?.id ? { ...editing, ...(editing.profile_data || {}), password: '' } : { role: 'trainer', is_active: true }} onSubmit={save} submitLabel={editing?.id ? 'Save changes' : 'Create account'} />
      {temp && (
        <Modal open onClose={() => setTemp(null)} title="Account created" footer={<Button onClick={() => setTemp(null)}>Done</Button>}>
          <p className="text-sm text-ink-300">Give {temp.name} these sign-in details. The password is shown only once and must be changed at first sign in.</p>
          <div className="mt-4 rounded-xl border border-navy-500 bg-navy-900 p-4 text-sm">
            <p className="text-ink-400">Email</p><p className="font-mono text-ink-100">{temp.email}</p>
            <p className="mt-3 text-ink-400">Temporary password</p>
            <p className="flex items-center gap-2 font-mono text-ink-100" data-testid="temp-password">{temp.password}
              <Button size="sm" variant="secondary" icon={Copy} onClick={() => navigator.clipboard?.writeText(temp.password).then(() => toast.success('Copied'), () => toast.error('Copy failed'))}>Copy</Button></p>
          </div>
        </Modal>
      )}
    </>
  );
}
