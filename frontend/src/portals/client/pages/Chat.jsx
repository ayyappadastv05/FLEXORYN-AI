import { Link } from 'react-router-dom';
import { UserRound } from 'lucide-react';
import { useAuth } from '../../../auth/AuthContext.jsx';
import { Card, EmptyState, PageHeader } from '../../../components/ui.jsx';
import ChatThread from '../../../components/ChatThread.jsx';

export default function Chat() {
  const { user } = useAuth();
  const p = user.profile || {};
  return (
    <>
      <PageHeader title="Messages" subtitle="Chat with your trainer. Ask about your plan, a missed session or how an exercise should feel." />
      {!p.assigned_trainer
        ? <Card><EmptyState icon={UserRound} title="No trainer assigned yet" text="Ask the front desk to assign a trainer. Then you can message them here." /></Card>
        : (
          <Card title={p.assigned_trainer_name} subtitle="Your trainer" padded={false} actions={<Link className="text-xs text-lime-300 hover:underline" to="/client/trainer">Availability and sessions</Link>}>
            <ChatThread className="h-[calc(100dvh-20rem)] min-h-[360px]" />
          </Card>
        )}
    </>
  );
}
