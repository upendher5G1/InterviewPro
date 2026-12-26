import { Link } from "react-router-dom";
import { notificationApi, unwrap } from "../../api/endpoints";
import { Button, Card, Empty, Loadable, PageHeader } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtDateTime } from "../../utils/format";

export default function NotificationsPage() {
  const state = useLoad(() => notificationApi.list());
  return (
    <>
      <PageHeader title="Notifications" action={<Button variant="secondary" onClick={async () => { await notificationApi.readAll(); state.reload(); }}>Mark all read</Button>} />
      <Loadable state={state}>
        {(data) => {
          const rows = unwrap(data);
          return rows.length === 0 ? <Empty>Nothing here yet.</Empty> : (
            <Card>
              <ul className="divide-y divide-slate-100">
                {rows.map((n) => (
                  <li key={n.id} className={`py-3 text-sm ${n.is_read ? "text-slate-500" : "text-slate-900"}`}>
                    <div className="flex items-start justify-between gap-3">
                      <div>
                        <p className="font-medium">{n.title}</p>
                        {n.body && <p>{n.body}</p>}
                        <p className="text-xs text-slate-400">{fmtDateTime(n.created_at)}</p>
                      </div>
                      {!n.is_read && <button className="shrink-0 text-xs text-indigo-600" onClick={async () => { await notificationApi.read(n.id); state.reload(); }}>Mark read</button>}
                    </div>
                  </li>
                ))}
              </ul>
            </Card>
          );
        }}
      </Loadable>
    </>
  );
}
