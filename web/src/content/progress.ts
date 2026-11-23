import { useEffect, useState } from "react";
import { api } from "../shared/api";

// Course progress from the learner subsystem. Without it (a build with the
// content part only) nothing is marked and every lesson is open.

export interface UnitTest { exists: boolean; available: boolean; passed: boolean; best_score: number | null }
export interface LessonState { status: string; open: boolean }

interface ProgressBody {
  levels: {
    code: string; total: number; completed: number;
    topics: { id: number; unit_test?: UnitTest; lessons: ({ id: number } & LessonState)[] }[];
  }[];
}

export interface CourseProgress {
  lessons: Record<number, LessonState>;
  tests: Record<number, UnitTest>;
  levels: Record<string, { total: number; completed: number }>;
  anyCompleted: boolean;
  // False until the answer (or its failure) arrives: the lock state is unknown before.
  ready: boolean;
}

const EMPTY: CourseProgress = { lessons: {}, tests: {}, levels: {}, anyCompleted: false, ready: false };

export function useCourseProgress(): CourseProgress {
  const [progress, setProgress] = useState<CourseProgress>(EMPTY);
  useEffect(() => {
    api<ProgressBody>("/api/v1/me/progress")
      .then((p) => {
        const next: CourseProgress = { lessons: {}, tests: {}, levels: {}, anyCompleted: false, ready: true };
        p.levels.forEach((lv) => {
          next.levels[lv.code] = { total: lv.total, completed: lv.completed };
          lv.topics.forEach((tp) => {
            tp.lessons.forEach((l) => {
              next.lessons[l.id] = { status: l.status, open: l.open };
              if (l.status === "completed") next.anyCompleted = true;
            });
            if (tp.unit_test) next.tests[tp.id] = tp.unit_test;
          });
        });
        setProgress(next);
      })
      .catch(() => setProgress({ ...EMPTY, ready: true }));
  }, []);
  return progress;
}
