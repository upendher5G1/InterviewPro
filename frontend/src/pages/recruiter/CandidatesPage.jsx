import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import { recruiterApi, unwrap } from "../../api/endpoints";
import { Button, Card, Empty, Loadable, PageHeader, TextField } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import { fmtDate } from "../../utils/format";

export function CandidatesPage() {
  const [q, setQ] = useState("");
  const [query, setQuery] = useState("");
  const state = useLoad(() => recruiterApi.candidates(query ? { q: query } : {}), [query]);
  return (
    <>
      <PageHeader title="Candidates" subtitle="Candidates who applied to your jobs, or chose to be discoverable." />
      <form onSubmit={(e) => { e.preventDefault(); setQuery(q); }} className="mb-4 flex gap-2">
        <div className="flex-1"><TextField label="Search by skill or name" value={q} onChange={(e) => setQ(e.target.value)} /></div>
        <div className="self-end"><Button type="submit">Search</Button></div>
      </form>
      <Loadable state={state}>
        {(data) => {
          const rows = unwrap(data);
          return rows.length === 0 ? <Empty>No candidates found.</Empty> : (
            <Card><ul className="divide-y divide-slate-100">
              {rows.map((c) => (
                <li key={c.id} className="py-3 text-sm">
                  <Link className="font-medium text-indigo-700" to={`/recruiter/candidates/${c.id}`}>{c.name}</Link>
                  <span className="text-slate-500"> - {c.headline || c.email} {c.location && `- ${c.location}`}</span>
                  <p className="text-xs text-slate-500">{c.experience_level?.toLowerCase()} - {c.skills?.slice(0, 8).join(", ")}</p>
                </li>
              ))}
            </ul></Card>
          );
        }}
      </Loadable>
    </>
  );
}

export function CandidateDetailPage() {
  const { id } = useParams();
  const state = useLoad(() => recruiterApi.candidate(id), [id]);
  return (
    <Loadable state={state}>
      {({ candidate: c, profile: p }) => (
        <>
          <PageHeader title={c.name} subtitle={p.headline} />
          <div className="space-y-4">
            <Card title="Overview">
              <dl className="grid grid-cols-2 gap-1 text-sm sm:grid-cols-4">
                <dt className="text-slate-500">Email</dt><dd>{c.email}</dd>
                <dt className="text-slate-500">Location</dt><dd>{p.location || "-"}</dd>
                <dt className="text-slate-500">Experience</dt><dd>{p.years_experience} years ({p.experience_level?.toLowerCase()})</dd>
              </dl>
              {p.summary && <p className="mt-2 text-sm">{p.summary}</p>}
              {p.skills?.length > 0 && <p className="mt-2 text-sm"><b>Skills:</b> {p.skills.join(", ")}</p>}
              <p className="mt-2 text-sm">{["linkedin_url", "github_url", "portfolio_url"].filter((k) => p[k]).map((k) => <a key={k} className="mr-3 text-indigo-600" href={p[k]} target="_blank" rel="noreferrer noopener">{k.replace("_url", "")}</a>)}</p>
            </Card>
            {p.education?.length > 0 && <Card title="Education"><ul className="text-sm">{p.education.map((e) => <li key={e.id}>{e.degree} - {e.institution} ({e.start_year}-{e.end_year})</li>)}</ul></Card>}
            {p.experience?.length > 0 && <Card title="Experience"><ul className="text-sm">{p.experience.map((e) => <li key={e.id}>{e.title} - {e.company_name} ({fmtDate(e.start_date)} to {e.is_current ? "present" : fmtDate(e.end_date)})</li>)}</ul></Card>}
          </div>
        </>
      )}
    </Loadable>
  );
}
