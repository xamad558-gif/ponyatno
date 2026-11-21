import { useSession } from "../shared/session";
import "./strings";

// The teacher lands here after signing in. Groups and reports come with the
// groups part; until then the page says so instead of showing nothing.
export function TeacherHome() {
  const { t } = useSession();
  return (
    <section className="stack">
      <h1>{t("teacher_home")}</h1>
      <p className="muted">{t("teacher_soon")}</p>
      <p>{t("teacher_note")}</p>
    </section>
  );
}
