import { useState } from 'react';
import { Camera, Lock, Plus } from 'lucide-react';
import { api } from '../../../api/client.js';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { useAction, useFetch } from '../../../hooks/useApi.js';
import { Async, Button, Card, EmptyState, Note, PageHeader, Toggle, useConfirm } from '../../../components/ui.jsx';
import { FormModal, post } from '../../../components/forms.jsx';
import PhotoGallery from '../../../components/PhotoGallery.jsx';
import { toISODate } from '../../../lib/format.js';

const TYPES = [{ value: 'front', label: 'Front' }, { value: 'side', label: 'Side' }, { value: 'back', label: 'Back' }, { value: 'other', label: 'Other' }];

export default function Photos() {
  const { user, refreshUser } = useAuth();
  const q = useFetch('/api/progress-photos/timeline/');
  const [open, setOpen] = useState(false);
  const [confirm, dialog] = useConfirm();
  const [run] = useAction();
  const shared = Boolean(user.profile?.share_photos);
  const fields = [
    { name: 'image', label: 'Photo', type: 'file', accept: 'image/jpeg,image/png,image/webp', required: true, hint: 'JPG, PNG or WebP, up to 5 MB. Location and device details are removed when it is saved.' },
    { name: 'photo_type', label: 'View', type: 'select', options: TYPES, required: true, default: 'front', span: 1 },
    { name: 'captured_on', label: 'Date taken', type: 'date', required: true, default: toISODate(), max: toISODate(), span: 1 },
    { name: 'note', label: 'Note (optional)', type: 'text', maxLength: 200, placeholder: 'Same light, same spot, morning' },
  ];
  const setSharing = (on) => run(() => api.patch('/api/me/', { profile: { share_photos: on } }).then(refreshUser), { success: on ? 'Your trainer can now see your photos' : 'Photos are private again' });
  const remove = async (p) => {
    if (!(await confirm({ title: 'Delete this photo?', text: 'The picture is removed from storage and cannot be recovered.', danger: true, confirmLabel: 'Delete' }))) return;
    run(() => api.delete(`/api/progress-photos/${p.id}/`), { success: 'Photo deleted', onDone: q.reload });
  };
  return (
    <>
      <PageHeader title="Progress photos" subtitle="A private timeline of how you look over time." actions={<Button icon={Plus} onClick={() => setOpen(true)}>Add photo</Button>} />
      <div className="space-y-6">
        <Card title="Who can see these" subtitle="Your photos are private by default">
          <div className="grid gap-4 lg:grid-cols-2">
            <Toggle checked={shared} onChange={setSharing} label="Share my progress photos with my assigned trainer" hint="Off by default. Turn it off at any time and your trainer loses access straight away." />
            <div className="flex items-start gap-3 text-sm text-ink-300"><Lock className="mt-0.5 h-4 w-4 shrink-0 text-lime-400" /><p>Administrators and other trainers can never open your photos. Photos are kept in private storage, not on a public link.</p></div>
          </div>
        </Card>
        <Async q={q} isEmpty={(d) => !d.months.length} empty={<EmptyState icon={Camera} title="No photos yet" text="Take a photo every few weeks in the same light and pose. It shows change that the scale misses." action={<Button icon={Plus} onClick={() => setOpen(true)}>Add your first photo</Button>} />}>
          {(d) => <Card padded><PhotoGallery months={d.months} onDelete={remove} /></Card>}
        </Async>
        <Note tone="blue" title="Photos are for you to look back on">Flexoryn does not estimate body fat or judge your body from a photo. Pair them with the measurements on your Progress page.</Note>
      </div>
      <FormModal open={open} onClose={() => setOpen(false)} title="Add a progress photo" fields={fields} multipart submitLabel="Upload" onSubmit={(fd) => post('/api/progress-photos/', fd, { headers: { 'Content-Type': 'multipart/form-data' } }).then(() => q.reload())} />
      {dialog}
    </>
  );
}
