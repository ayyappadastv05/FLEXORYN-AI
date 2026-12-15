import { Download, QrCode, RefreshCw } from 'lucide-react';
import { api } from '../../api/client.js';
import { useAction, useBlobUrl } from '../../hooks/useApi.js';
import { Button, Card, Spinner, useConfirm } from '../../components/ui.jsx';
import { useState } from 'react';

/** The QR sticker for a machine. The image needs the bearer token, so it is fetched as a blob. */
export default function QRCard({ equipment, canRegenerate, onChanged }) {
  const [rev, setRev] = useState(0);
  const url = useBlobUrl(`/api/equipment/${equipment.id}/qr/?v=${rev}`);
  const labelUrl = useBlobUrl(`/api/equipment/${equipment.id}/qr/?label=1&v=${rev}`);   // QR with the machine name and the 5-digit number underneath: the picture to print
  const [run, busy] = useAction();
  const [confirm, dialog] = useConfirm();
  const regen = async () => {
    if (!(await confirm({ title: 'Replace this QR code?', text: 'The printed QR on the machine will stop working. Print and stick the new one. The 5-digit number under it stays the same.', confirmLabel: 'Replace QR', danger: true }))) return;
    run(() => api.post(`/api/equipment/${equipment.id}/regenerate-qr/`), { success: 'New QR generated. Print it and replace the old sticker.', onDone: () => { setRev((n) => n + 1); onChanged?.(); } });
  };
  return (
    <Card title="QR identity" subtitle="Scanning opens this machine's live status." actions={canRegenerate && <Button size="sm" variant="secondary" icon={RefreshCw} onClick={regen} loading={busy}>Regenerate</Button>}>
      <div className="flex flex-col items-center gap-4">
        <div className="flex h-52 w-52 items-center justify-center rounded-2xl bg-white p-3">{url ? <img src={url} alt={`QR code for ${equipment.name}`} className="h-full w-full" /> : <Spinner />}</div>
        <p className="text-center font-mono text-sm text-ink-300">{equipment.code}</p>
        {equipment.backup_code_display && (
          <div className="w-full rounded-2xl border border-ink-700 bg-ink-900/40 px-4 py-3 text-center" data-testid="backup-code">
            <p className="text-xs text-ink-400">QR will not scan? Enter this number in the app</p>
            <p className="mt-1 font-mono text-3xl font-bold tracking-[0.2em] text-ink-100">{equipment.backup_code_display}</p>
          </div>
        )}
        {(labelUrl || url) && <Button as="a" variant="secondary" size="sm" icon={Download} href={labelUrl || url} download={`${equipment.code}-qr-label.png`}>Download sticker PNG (QR + number)</Button>}
        <p className="flex items-start gap-2 text-center text-xs text-ink-500"><QrCode className="mt-0.5 h-3.5 w-3.5 shrink-0" />The code holds a random token, never the machine's ID or any private data.</p>
      </div>
      {dialog}
    </Card>
  );
}
