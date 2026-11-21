import { RequireRole } from "../shared/session";
import { LoginPage, RegisterPage } from "./AuthPages";
import { ProgressPage } from "./ProgressPage";
import { TeacherHome } from "./TeacherHome";
import "./learner.css";

// Routes of the learner subsystem, picked up by App.tsx.
export const routes = [
  { path: "/login", element: <LoginPage /> },
  { path: "/register", element: <RegisterPage /> },
  { path: "/progress", element: <RequireRole roles={["student"]}><ProgressPage /></RequireRole> },
  { path: "/teacher", element: <RequireRole roles={["teacher"]}><TeacherHome /></RequireRole> },
];
