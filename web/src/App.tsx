import type { ReactNode } from "react";
import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AdminLessons } from "./content/AdminLessons";
import { Alphabet } from "./content/Alphabet";
import { CourseMap } from "./content/CourseMap";
import { LevelPage } from "./content/LevelPage";
import { LessonPlayer } from "./content/LessonPlayer";
import { Layout } from "./shared/Layout";
import { RequireRole, SessionProvider, homeOf, useSession, type Role } from "./shared/session";

// Who reads the course: students, and the language reviewer (an editor) who
// opens every lesson with nothing locked and nothing recorded.
const READERS: Role[] = ["student", "editor"];

// Each subsystem contributes its own routes. The learner part (sign-in,
// progress, teacher dashboard) lives in src/learner/routes.tsx; a build
// without it still compiles and says sign-in is not connected.
type RouteDef = { path: string; element: ReactNode };
const learnerModules = import.meta.glob<{ routes: RouteDef[] }>("./learner/routes.tsx", { eager: true });
const learnerRoutes: RouteDef[] = Object.values(learnerModules).flatMap((m) => m.routes);

function Home() {
  const { account, ready, t } = useSession();
  if (!ready) return <p className="muted pad">{t("loading")}</p>;
  if (account) return <Navigate to={homeOf(account.role)} replace />;
  if (learnerRoutes.length) return <Navigate to="/login" replace />;
  return <p className="pad">{t("login_missing")}</p>;
}

export function App() {
  return (
    <SessionProvider>
      <BrowserRouter>
        <Layout>
          <Routes>
            <Route path="/" element={<Home />} />
            <Route path="/learn" element={<RequireRole roles={READERS}><CourseMap /></RequireRole>} />
            <Route path="/learn/level/:code" element={<RequireRole roles={READERS}><LevelPage /></RequireRole>} />
            <Route path="/learn/level/:code/:unit" element={<RequireRole roles={READERS}><LevelPage /></RequireRole>} />
            <Route path="/learn/alphabet" element={<RequireRole roles={READERS}><Alphabet /></RequireRole>} />
            <Route path="/learn/alphabet/:view" element={<RequireRole roles={READERS}><Alphabet /></RequireRole>} />
            <Route path="/learn/lesson/:id" element={<RequireRole roles={READERS}><LessonPlayer /></RequireRole>} />
            <Route path="/admin/lessons" element={<RequireRole roles={["admin"]}><AdminLessons /></RequireRole>} />
            {learnerRoutes.map((r) => <Route key={r.path} path={r.path} element={r.element} />)}
            <Route path="*" element={<Navigate to="/" replace />} />
          </Routes>
        </Layout>
      </BrowserRouter>
    </SessionProvider>
  );
}
