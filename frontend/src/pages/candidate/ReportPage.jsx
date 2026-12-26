import { useParams } from "react-router-dom";
import { interviewApi } from "../../api/endpoints";
import { Loadable, PageHeader } from "../../components/ui";
import { useLoad } from "../../hooks/useLoad";
import ReportView from "../shared/ReportView";

export default function ReportPage() {
  const { id } = useParams();
  const state = useLoad(() => interviewApi.report(id), [id]);
  return (
    <>
      <PageHeader title="Interview report" />
      <Loadable state={state}>{(r) => <ReportView report={r} onPdf={() => interviewApi.reportPdf(id)} />}</Loadable>
    </>
  );
}
