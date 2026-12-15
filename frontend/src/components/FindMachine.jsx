import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { ScanLine } from 'lucide-react';
import QRScanner, { machineTargetFrom } from './QRScanner.jsx';
import { Button, Modal } from './ui.jsx';
import { useToast } from './Toast.jsx';

/** "Scan or type the number" button + dialog. Opens the machine page from a camera scan of the QR or from the 5-digit number printed under it. */
export default function FindMachine({ label = 'Scan machine QR or enter number' }) {
  const [open, setOpen] = useState(false);
  const nav = useNavigate();
  const toast = useToast();
  return (
    <>
      <Button icon={ScanLine} onClick={() => setOpen(true)} data-testid="find-machine">{label}</Button>
      <Modal open={open} onClose={() => setOpen(false)} title="Find a machine" size="sm">
        <QRScanner label="Scan the QR sticker on the machine" manualPlaceholder="Type the 5-digit number under the QR"
          slowHint="Not scanning? Type the 5-digit number printed under the QR code on the machine and press Go."
          onResult={(text) => { const to = machineTargetFrom(text); if (!to) { toast.error('That is not a machine QR code or a 5-digit machine number.'); return; } setOpen(false); nav(to); }} />
      </Modal>
    </>
  );
}
