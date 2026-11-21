import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api } from "../shared/api";
import { Cover } from "./LevelPage";
import { useSession } from "../shared/session";
import { ALPHABET, type Letter } from "./letters";
import { russianVoice, speak, useVoice } from "./Speak";
import "./strings";

// The alphabet before unit 1. /learn/alphabet shows two picture cards, like the
// levels: "listen" (one letter at a time, for recognition only, no exercises)
// and "all" (the 33 letters as a reference page the student can open at any
// time). A letter is marked once its unit 1 lesson is completed.

// One flag per account: several students may share a computer (a university lab).
const seenKey = (accountId: number | undefined) => `ponyatno.alphabet_seen.${accountId ?? "guest"}`;

// The browser voice reads a lone letter by its name; Й Ъ Ь need the full name.
const NAME: Record<string, string> = {
  А: "а", Б: "бэ", В: "вэ", Г: "гэ", Д: "дэ", Е: "е", Ё: "ё", Ж: "жэ", З: "зэ", И: "и", Й: "и краткое",
  К: "ка", Л: "эль", М: "эм", Н: "эн", О: "о", П: "пэ", Р: "эр", С: "эс", Т: "тэ", У: "у", Ф: "эф",
  Х: "ха", Ц: "цэ", Ч: "чэ", Ш: "ша", Щ: "ща", Ъ: "твёрдый знак", Ы: "ы", Ь: "мягкий знак", Э: "э", Ю: "ю", Я: "я",
};

const store = {
  get: (id?: number) => { try { return localStorage.getItem(seenKey(id)) === "1"; } catch { return false; } },
  set: (id?: number) => { try { localStorage.setItem(seenKey(id), "1"); } catch { /* private mode */ } },
};
export const alphabetSeen = store.get;

// The word with the letter highlighted where it first appears (stress marks kept).
function Word({ letter }: { letter: Letter }) {
  const chars = [...letter.word];
  const at = chars.findIndex((c) => c.toLowerCase() === letter.lower);
  return (
    <bdi lang="ru" className="ru alpha-word">
      {chars.map((c, i) => (i === at ? <mark key={i}>{c}</mark> : c))}
    </bdi>
  );
}

function Picture({ letter, big }: { letter: Letter; big?: boolean }) {
  const [ok, setOk] = useState(true);
  if (!ok) return <div className={`alpha-pic none ${big ? "big" : ""}`} aria-hidden="true">{letter.upper}</div>;
  return <img className={`alpha-pic ${big ? "big" : ""}`} src={`/alphabet/${letter.key}.jpg`} alt="" loading="lazy" onError={() => setOk(false)} />;
}

function LetterCard({ letter, big, learned }: { letter: Letter; big?: boolean; learned?: boolean }) {
  const { t, lang } = useSession();
  const voice = useVoice();
  const ex = lang === "ru" ? "ru" : lang;
  return (
    <article className={`alpha-card ${big ? "big" : ""} ${learned ? "learned" : ""}`} data-letter={letter.upper}>
      <div className="alpha-head">
        <bdi lang="ru" className="ru alpha-letter">{letter.upper} {letter.lower}</bdi>
        {voice && <button type="button" className="speak" aria-label={`${t("listen")}: ${letter.upper}`}
          onClick={() => speak(NAME[letter.upper], voice, 0.7)}><span aria-hidden="true">🔊</span></button>}
      </div>
      <Picture letter={letter} big={big} />
      <div className="alpha-row">
        <Word letter={letter} />
        {voice && <button type="button" className="speak" aria-label={`${t("listen")}: ${letter.word}`}
          onClick={() => speak(letter.word, voice)}><span aria-hidden="true">🔊</span></button>}
      </div>
      <div className="small">{letter.meaning[ex]}</div>
      {learned && <div className="muted small">✓ {t("alphabet_learned")}</div>}
    </article>
  );
}

// Completed unit 1 lessons, by slug. Without the learner subsystem nothing is marked.
function useLearnedLessons(): Set<number> {
  const [done, setDone] = useState<Set<number>>(new Set());
  useEffect(() => {
    (async () => {
      try {
        const levels = await api<{ levels: { topics: { id: number }[] }[] }>("/api/v1/content/levels");
        const first = levels.levels[0]?.topics[0];
        if (!first) return;
        const topic = await api<{ lessons: { id: number; slug: string }[] }>(`/api/v1/content/topics/${first.id}`);
        const progress = await api<{ levels: { topics: { lessons: { id: number; status: string }[] }[] }[] }>("/api/v1/me/progress");
        const completed = new Set<number>();
        progress.levels.forEach((lv) => lv.topics.forEach((tp) => tp.lessons.forEach((l) => { if (l.status === "completed") completed.add(l.id); })));
        const lessons = new Set<number>();
        topic.lessons.forEach((l) => {
          const m = /^bukvy_(\d)$/.exec(l.slug);
          if (m && completed.has(l.id)) lessons.add(Number(m[1]));
        });
        setDone(lessons);
      } catch { /* reference still works without progress */ }
    })();
  }, []);
  return done;
}

// Without a Russian voice in the browser the sound buttons cannot work; say so
// instead of leaving the student wondering. Voices load late in Chrome, so wait a moment.
function VoiceNotice() {
  const { t } = useSession();
  const [missing, setMissing] = useState(false);
  useEffect(() => {
    if (!("speechSynthesis" in window)) { setMissing(true); return; }
    const check = () => setMissing(!russianVoice());
    const timer = window.setTimeout(check, 1500);
    window.speechSynthesis.addEventListener("voiceschanged", check);
    return () => { window.clearTimeout(timer); window.speechSynthesis.removeEventListener("voiceschanged", check); };
  }, []);
  if (!missing) return null;
  return <p className="card alpha-notice" role="status">{t("alphabet_no_voice")}</p>;
}

// The two views of the alphabet: every letter at once, or one letter at a time to listen.
function Tabs({ intro }: { intro: boolean }) {
  const { t } = useSession();
  return (
    <nav className="alpha-tabs" aria-label={t("alphabet_title")}>
      <Link to="/learn/alphabet/all" className={intro ? "" : "active"} aria-current={intro ? undefined : "page"}>{t("alphabet_tab_all")}</Link>
      <Link to="/learn/alphabet/listen" className={intro ? "active" : ""} aria-current={intro ? "page" : undefined}>{t("alphabet_tab_listen")}</Link>
    </nav>
  );
}

function BackToAlphabet() {
  const { t, lang } = useSession();
  return <p><Link className="link" to="/learn/alphabet">{lang === "ar" ? "→" : "←"} {t("alphabet_title")}</Link></p>;
}

function Intro() {
  const { t, account } = useSession();
  const navigate = useNavigate();
  const [i, setI] = useState(0);
  const letter = ALPHABET[i];
  const last = i === ALPHABET.length - 1;
  function finish() { store.set(account?.id); navigate("/learn"); }
  return (
    <div className="stack alpha-intro">
      <BackToAlphabet />
      <h1>{t("alphabet_title")}</h1>
      <Tabs intro />
      <p className="muted">{t("alphabet_intro_text")}</p>
      <VoiceNotice />
      <div className="muted small" aria-live="polite">{i + 1} / {ALPHABET.length}</div>
      <LetterCard key={letter.upper} letter={letter} big />
      <div className="alpha-actions">
        <button type="button" className="btn secondary" disabled={i === 0} onClick={() => setI(i - 1)}>{t("back")}</button>
        {last
          ? <button type="button" className="btn" onClick={finish}>{t("alphabet_done")}</button>
          : <button type="button" className="btn" onClick={() => setI(i + 1)}>{t("next")}</button>}
      </div>
      <button type="button" className="link" onClick={finish}>{t("alphabet_skip")}</button>
    </div>
  );
}

function Reference() {
  const { t } = useSession();
  const learned = useLearnedLessons();
  return (
    <div className="stack">
      <BackToAlphabet />
      <h1>{t("alphabet_title")}</h1>
      <Tabs intro={false} />
      <p className="muted">{t("alphabet_note")}</p>
      <VoiceNotice />
      <div className="alpha-actions">
        <Link className="btn secondary" to="/learn">{t("to_map")}</Link>
      </div>
      <div className="alpha-grid">
        {ALPHABET.map((l) => <LetterCard key={l.upper} letter={l} learned={learned.has(l.lesson)} />)}
      </div>
    </div>
  );
}

// The alphabet's own page: one picture card per view.
function Hub() {
  const { t, lang } = useSession();
  const views = [
    { view: "all", title: t("alphabet_tab_all"), note: t("alphabet_all_note") },
    { view: "listen", title: t("alphabet_tab_listen"), note: t("alphabet_listen_note") },
  ];
  return (
    <div className="stack">
      <p><Link className="link" to="/learn">{lang === "ar" ? "→" : "←"} {t("my_course")}</Link></p>
      <h1>{t("alphabet_title")}</h1>
      <p className="muted">{t("alphabet_banner_note")}</p>
      <VoiceNotice />
      <div className="level-grid">
        {views.map((v) => (
          <Link key={v.view} to={`/learn/alphabet/${v.view}`} className="card level-card" data-view={v.view}>
            <Cover name={`alphabet_${v.view}`} label={v.title} />
            <div className="level-body">
              <h2>{v.title}</h2>
              <div className="muted small">{v.note}</div>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}

export function Alphabet() {
  const { view } = useParams();
  const [params] = useSearchParams();
  if (view === "listen") return <Intro />;
  if (view === "all") return <Reference />;
  if (view) return <Navigate to="/learn/alphabet" replace />;
  // Old links: ?intro=1 was the letter-by-letter view.
  if (params.get("intro")) return <Navigate to="/learn/alphabet/listen" replace />;
  return <Hub />;
}
