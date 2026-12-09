import { RequireRole } from "../shared/session";
import { LoginPage, RegisterPage, VerifyEmailPage } from "./AuthPages";
import { AccountPage } from "./AccountPage";
import { HomeworkPage } from "./HomeworkPage";
import { ProgressPage } from "./ProgressPage";
import { QuizPage } from "./QuizPage";
import { ReviewPage } from "./ReviewPage";
import { UnitTestPage } from "./UnitTestPage";
import { TeacherHome } from "./TeacherHome";
import { AdminPage } from "./AdminPage";
import "./learner.css";

// Routes of the learner subsystem, picked up by App.tsx.
export const routes = [
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/verify-email", element: <VerifyEmailPage /> },
  { path: "/progress", element: <RequireRole roles={["student"]}><ProgressPage /></RequireRole> },
  { path: "/homework", element: <RequireRole roles={["student"]}><HomeworkPage /></RequireRole> },
  { path: "/homework/:id/quiz", element: <RequireRole roles={["student"]}><QuizPage /></RequireRole> },
  { path: "/unit/:topicId", element: <RequireRole roles={["student"]}><UnitTestPage /></RequireRole> },
  { path: "/review", element: <RequireRole roles={["student"]}><ReviewPage /></RequireRole> },
  { path: "/account", element: <RequireRole roles={["student"]}><AccountPage /></RequireRole> },
  { path: "/teacher", element: <RequireRole roles={["teacher"]}><TeacherHome /></RequireRole> },
  { path: "/admin", element: <RequireRole roles={["admin"]}><AdminPage /></RequireRole> },
];
