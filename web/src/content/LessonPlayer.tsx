import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, api, post } from "../shared/api";
import { useSession } from "../shared/session";
import { Markdown } from "./Markdown";
import { Speak, type Audio } from "./Speak";
import "./strings";

// Lesson contract v2 (only the fields this player shows).
interface Target { text: string; stressed_text?: string | null; marked_text?: string | null; audio?: Audio | null }
interface Explain { text: string }
interface Picture { url: string; width?: number | null; height?: number | null; alt_explain?: string | null }
// A numbered point on a picture: x and y in percent from the top-left corner.
interface Spot { position: number; x: number; y: number }
interface SceneSpot extends Spot { form: string; stressed_form: string | null; explain: string | null }
interface Example { target: Target; explain: Explain | null }
interface Option { id: string; text_target: string | null; text_explain?: string | null; feedback_explain?: string | null }
// An option is Russian text, or a choice in the student's language.
const optionLabel = (o?: Option) => (o ? o.text_target ?? o.text_explain ?? null : null);
type Item =
  | { type: "vocabulary"; item_id: number; lexeme: { form: string; stressed_form: string | null; gender: string | null; plural_form: string | null; transliteration: Record<string, string>; audio?: Audio | null }; explanations: { form: string; note: string | null }[]; examples: Example[]; image?: Picture | null }
  | { type: "sentence"; item_id: number; target: Target; explain: Explain | null }
  | { type: "grammar"; item_id: number; title_target: string; title_explain: string | null; explanation_explain: string | null }
  | { type: "dialogue"; item_id: number; title_target: string; title_explain: string | null; lines: { speaker: string; target: Target; explain: Explain | null; image?: Picture | null }[] }
  | { type: "exercise"; item_id: number; exercise_id: number; exercise_type: string; prompt_target: string | null; prompt_explain: string | null; hint_explain: string | null; options: Option[]; validation: Record<string, unknown> | null; blank_feedback_explain?: Record<string, string>; image?: Picture | null; rows?: { text: string; image: Picture | null }[]; spots?: Spot[] }
  | { type: "verb"; item_id: number; lexeme: { form: string; stressed_form: string | null }; explanations: { form: string }[]; forms: { form: string; stressed_form: string | null; person: number | null; number: string; tense: string }[] }
  | { type: "scene"; item_id: number; image: Picture; spots: SceneSpot[] };
interface Lesson { lesson_id: number; title_target: string; title_explain: string | null; objective_explain: string | null; topic: { id: number }; items: Item[] }

// What the learner subsystem answers for one exercise (POST /me/attempts/{id}/answers).
interface Result { is_correct: boolean; error_code: string | null; feedback: string | null; expected: Record<string, unknown> | null; saved: boolean }

const Ru = ({ children }: { children: string }) => <bdi lang="ru" className="ru">{children}</bdi>;
const shown = (t: Target) => t.stressed_text || t.marked_text?.replace(/[[\]]/g, "") || t.text;

// Authored exercises often list the right answer first. The options are shown
// in an order fixed per exercise (the same on every visit), so it is not
// always the first one. Ids are unchanged, so checking is not affected.
function mixed<T>(items: T[], seed: number): T[] {
  const out = [...items];
  let s = (seed * 2654435761) >>> 0;
  for (let i = out.length - 1; i > 0; i--) {
    s = (s * 1664525 + 1013904223) >>> 0;
    const j = s % (i + 1);
    [out[i], out[j]] = [out[j], out[i]];
  }
  return out;
}

// Tiles to put in order, or meanings beside their words: a short list can come
// out of mixed() almost as authored, and then the answer is already on screen.
// Try other orders until at most a third of the tiles stay where they were.
function scrambled<T>(items: T[], seed: number): T[] {
  const fixed = (out: T[]) => out.filter((x, i) => x === items[i]).length;
  const limit = Math.floor(items.length / 3);
  for (let k = 0; k < 50; k++) {
    const out = mixed(items, seed + k * 7919);
    if (items.length < 2 || fixed(out) <= limit) return out;
  }
  return [...items.slice(1), items[0]];
}

function newToken(): string {
  return typeof crypto !== "undefined" && "randomUUID" in crypto
    ? crypto.randomUUID()
    : `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

// Without the learner API the lesson still works from the client validation,
// and says that nothing was saved.
function localCheck(item: Extract<Item, { type: "exercise" }>, answer: Record<string, unknown>): Result {
  const v = item.validation ?? {};
  const norm = (s: unknown) => String(Array.isArray(s) ? s[0] : s ?? "").trim().toLowerCase().replace(/ё/g, "е").replace(/́/g, "");
  let ok = false;
  // Why the answer is wrong, as the server would say it (Д-35, v2 only).
  let feedback: string | null = null;
  if ("pairs" in v) {
    const want = v.pairs as Record<string, string>;
    const given = (answer.pairs ?? {}) as Record<string, string>;
    ok = Object.keys(want).length === Object.keys(given).length && Object.entries(want).every(([k, m]) => given[k] === m);
  } else if ("order" in v) {
    const given = JSON.stringify(answer.order ?? []);
    ok = [v.order, ...((v.also ?? []) as unknown[])].some((o) => JSON.stringify(o) === given);
  } else if ("correct_spot" in v) {
    ok = answer.spot === v.correct_spot;
  } else if ("correct_option_id" in v) {
    ok = answer.id === v.correct_option_id;
    if (!ok) feedback = item.options.find((o) => o.id === answer.id)?.feedback_explain ?? null;
  } else if ("blanks" in v) {
    const blanks = v.blanks as Record<string, string[]>;
    const given = (answer.blanks ?? {}) as Record<string, string>;
    const wrong = Object.entries(blanks).find(([k, variants]) => !variants.map(norm).includes(norm(given[k])));
    ok = !wrong;
    if (wrong) feedback = item.blank_feedback_explain?.[wrong[0]] ?? null;
  }
  return { is_correct: ok, error_code: null, feedback, expected: v, saved: false };
}

function Exercise({ item, attemptId, ready, onAnswered }: { item: Extract<Item, { type: "exercise" }>; attemptId: number | null; ready: boolean; onAnswered: (r: Result) => void }) {
  const { t } = useSession();
  const [choice, setChoice] = useState<string | null>(null);
  const [blanks, setBlanks] = useState<Record<string, string>>({});
  const [result, setResult] = useState<Result | null>(null);
  const [token] = useState(newToken);
  // A conjugation is a fill-in laid out as a table: one person per row.
  const isConj = item.exercise_type === "conjugation";
  const isFill = item.exercise_type === "fill_blank" || isConj;
  const options = useMemo(
    () => (item.exercise_type === "order" ? scrambled : mixed)(item.options, item.exercise_id), [item]);
  // Locate: the answer is a numbered point on the picture.
  const isLocate = item.exercise_type === "locate";
  const [spot, setSpot] = useState<number | null>(null);
  // Match: tap a Russian word, then its meaning. Order: tap the words in turn.
  const isMatch = item.exercise_type === "match";
  const isOrder = item.exercise_type === "order";
  const [pairs, setPairs] = useState<Record<string, string>>({});
  const [picked, setPicked] = useState<string | null>(null);
  const [order, setOrder] = useState<string[]>([]);
  const words = item.options.filter((o) => o.text_target);
  const meanings = useMemo(() => scrambled(item.options.filter((o) => !o.text_target), item.exercise_id + 1), [item]);
  const answered = isFill ? Object.keys(blanks).length > 0 : isLocate ? spot !== null
    : isMatch ? words.length > 0 && Object.keys(pairs).length === words.length
    : isOrder ? order.length === item.options.length : !!choice;

  async function submit() {
    const answer = isFill ? { blanks } : isLocate ? { spot } : isMatch ? { pairs } : isOrder ? { order } : { id: choice };
    let r: Result;
    if (attemptId === null) r = localCheck(item, answer);
    else {
      try {
        r = await post<Result>(`/api/v1/me/attempts/${attemptId}/answers`, { client_token: token, exercise_id: item.exercise_id, answer });
        r.saved = true;
      } catch (e) {
        if (e instanceof ApiError && e.status !== 404) throw e;
        r = localCheck(item, answer);
      }
    }
    setResult(r);
    onAnswered(r);
  }

  // The server reveals `{spot}`, a local check `{correct_spot}`.
  const rightSpot = (result?.expected?.spot ?? result?.expected?.correct_spot ?? null) as number | null;
  const expectedOption = result && !result.is_correct && typeof result.expected?.id === "string"
    ? optionLabel(item.options.find((o) => o.id === result.expected!.id)) : null;

  const wantPairs = (result?.expected?.pairs ?? null) as Record<string, string> | null;
  const wantOrder = (result?.expected?.order ?? null) as string[] | null;
  // Tiles of one letter each build a word: no spaces between them.
  const letters = isOrder && item.options.every((o) => [...(o.text_target ?? "").replace(/́/g, "")].length === 1);
  const label = (id: string) => optionLabel(item.options.find((o) => o.id === id)) ?? "";

  // Tapping a word picks it; tapping a meaning then joins the two. A pair
  // already made comes apart when either side is tapped again.
  function tapWord(id: string) {
    if (pairs[id]) {
      const { [id]: _, ...rest } = pairs;
      setPairs(rest);
    }
    setPicked(picked === id ? null : id);
  }
  function tapMeaning(id: string) {
    const owner = Object.keys(pairs).find((w) => pairs[w] === id);
    const rest = Object.fromEntries(Object.entries(pairs).filter(([w]) => w !== owner && w !== picked));
    setPairs(picked ? { ...rest, [picked]: id } : rest);
    setPicked(null);
  }
  const pairNumber = (wordId: string) => words.findIndex((w) => w.id === wordId) + 1;

  const norm = (s: unknown) => String(s ?? "").trim().toLowerCase().replace(/ё/g, "е").replace(/́/g, "");
  const expectedBlanks = (result?.expected?.blanks ?? null) as Record<string, string[]> | null;

  // A text with {1}-style gaps, each gap an input. Once checked, a wrong gap
  // shows what was expected beside it.
  function gaps(text: string) {
    return (
      <p className="ru fill" dir="ltr">
        {text.split(/(\{\d+\})/).map((part, i) => {
          const m = part.match(/^\{(\d+)\}$/);
          if (!m) return <span key={i}>{part}</span>;
          const want = expectedBlanks?.[m[1]];
          const ok = want ? want.map(norm).includes(norm(blanks[m[1]])) : null;
          return (
            <span key={i}>
              <input className={`blank ${ok === true ? "right" : ok === false ? "wrong" : ""}`} aria-label={`${t("type_here")} ${m[1]}`} disabled={!!result}
                value={blanks[m[1]] ?? ""} onChange={(e) => setBlanks({ ...blanks, [m[1]]: e.target.value })} />
              {ok === false && <span className="blank-expected"> → {want![0]}</span>}
            </span>
          );
        })}
      </p>
    );
  }

  return (
    <div className="exercise">
      {/* The scene the question is about: a hint, not the answer itself. */}
      {item.image && !isLocate && <LessonPicture picture={item.image} className="scene-pic" />}
      {item.prompt_explain && <p className="muted"><Mixed text={item.prompt_explain} /></p>}
      {isLocate && item.image ? (
        <>
          {item.prompt_target && <p className="prompt"><Ru>{item.prompt_target}</Ru></p>}
          <SpotPicture picture={item.image} spots={item.spots ?? []} chosen={spot} disabled={!!result} onChoose={setSpot}
            right={result ? rightSpot : null} wrong={result && !result.is_correct ? spot : null} />
        </>
      ) : isConj ? (
        // The infinitive, then one row per person: pronoun, stem, the ending to type.
        <>
          {item.prompt_target && <p className="prompt"><Ru>{item.prompt_target}</Ru></p>}
          <table className="conj-table" dir="ltr">
            <tbody>
              {(item.rows ?? []).map((row, i) => {
                const [pronoun, ...rest] = row.text.split(/\s(?=\S*\{)/);
                return (
                  <tr key={i}>
                    <th scope="row"><Ru>{pronoun}</Ru></th>
                    <td>{gaps(rest.join(" "))}</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </>
      ) : isFill && item.rows?.length ? (
        // One word per line, with a picture of its meaning beside it.
        <ol className="fill-rows">
          {item.rows.map((row, i) => (
            <li key={i} className="fill-row">
              {row.image ? <LessonPicture picture={row.image} className="row-pic" /> : <span className="row-pic none" aria-hidden="true" />}
              {gaps(row.text)}
            </li>
          ))}
        </ol>
      ) : isMatch ? (
        // Russian words on the left, meanings in the student's language on the right.
        <div className="match">
          <div className="match-col" dir="ltr">
            {words.map((w) => {
              const ok = wantPairs ? wantPairs[w.id] === pairs[w.id] : null;
              return (
                <div key={w.id}>
                  <button type="button" disabled={!!result} onClick={() => tapWord(w.id)}
                    className={`option tile ${picked === w.id ? "chosen" : ""} ${pairs[w.id] ? "paired" : ""} ${ok === true ? "right" : ok === false ? "wrong" : ""}`}>
                    {pairs[w.id] && <span className="pair-num">{pairNumber(w.id)}</span>}
                    <Ru>{w.text_target!}</Ru>
                  </button>
                  {ok === false && <p className="small blank-expected">→ <Mixed text={label(wantPairs![w.id])} /></p>}
                </div>
              );
            })}
          </div>
          <div className="match-col">
            {meanings.map((m) => {
              const owner = Object.keys(pairs).find((w) => pairs[w] === m.id);
              return (
                <button key={m.id} type="button" disabled={!!result || (!picked && !owner)} onClick={() => tapMeaning(m.id)}
                  className={`option tile ${owner ? "paired" : ""}`}>
                  {owner && <span className="pair-num">{pairNumber(owner)}</span>}
                  <bdi><Mixed text={m.text_explain ?? ""} /></bdi>
                </button>
              );
            })}
          </div>
        </div>
      ) : isOrder ? (
        // The sentence being built, then the words still left to place.
        <>
          {item.prompt_target && <p className="prompt"><Ru>{item.prompt_target}</Ru></p>}
          <div className={`order-line ${result ? (result.is_correct ? "right" : "wrong") : ""}`} dir="ltr">
            {order.length === 0 && <span className="small muted">{t(letters ? "tap_letters" : "tap_words")}</span>}
            {order.map((id) => (
              <button key={id} type="button" className="option tile" disabled={!!result}
                onClick={() => setOrder(order.filter((o) => o !== id))}><Ru>{label(id)}</Ru></button>
            ))}
          </div>
          <div className="order-bank" dir="ltr">
            {options.filter((o) => !order.includes(o.id)).map((o) => (
              <button key={o.id} type="button" className="option tile" disabled={!!result}
                onClick={() => setOrder([...order, o.id])}><Ru>{o.text_target ?? ""}</Ru></button>
            ))}
          </div>
        </>
      ) : isFill ? gaps(item.prompt_target ?? "") : (
        <>
          {item.prompt_target && <p className="prompt"><Ru>{item.prompt_target}</Ru></p>}
          <div className="options">
            {options.map((o) => (
              <button key={o.id} type="button" disabled={!!result}
                className={`option ${choice === o.id ? "chosen" : ""} ${result && result.expected?.id === o.id ? "right" : ""}`}
                onClick={() => setChoice(o.id)}>
                {o.text_target ? <Ru>{o.text_target}</Ru> : <bdi><Mixed text={o.text_explain ?? ""} /></bdi>}
              </button>
            ))}
          </div>
        </>
      )}
      {item.hint_explain && !result && <p className="small muted"><Mixed text={item.hint_explain} /></p>}
      {!isFill && !isOrder && !answered && !result && <p className="small muted">{t(isMatch ? "match_first" : "choose_first")}</p>}
      {/* Until the attempt exists an answer could only be checked locally and would be lost. */}
      {!result && <button className="btn" disabled={!ready || !answered} onClick={submit}>{t("check")}</button>}
      {result && (
        <div className={`verdict ${result.is_correct ? "ok" : "bad"}`} role="status">
          <strong>{result.is_correct ? t("correct") : t("wrong")}</strong>
          {result.feedback && <p><Mixed text={result.feedback} /></p>}
          {expectedOption && <p>{t("expected")}: <bdi className="ru">{expectedOption}</bdi></p>}
          {isOrder && !result.is_correct && wantOrder && <p>{t("expected")}: <Ru>{wantOrder.map(label).join(letters ? "" : " ")}</Ru></p>}
          {!result.saved && <p className="small muted">{t("offline_check")}</p>}
        </div>
      )}
    </div>
  );
}

// Text in the student's language with Russian words in it. Each Russian run is
// isolated left to right, so «До́ма? Сейча́с?» keeps its order in an Arabic line.
const RUSSIAN_RUN = /([Ѐ-ӿ][Ѐ-ӿ̀-ͯ\s.,!?—–-]*[Ѐ-ӿ̀-ͯ.!?]|[Ѐ-ӿ])/;
function Mixed({ text }: { text: string }) {
  return <>{text.split(RUSSIAN_RUN).map((part, i) => (i % 2 ? <bdi key={i} dir="ltr">{part}</bdi> : part))}</>;
}

// A lesson picture: the alt text is in the student's language; the size, when
// known, keeps the page from jumping while it loads.
// A picture with numbered buttons on it. The picture is never mirrored, so
// neither are the points: the frame stays left to right in an Arabic page.
function SpotPicture({ picture, spots, chosen, right, wrong, disabled, onChoose }: {
  picture: Picture; spots: Spot[]; chosen: number | null; right?: number | null; wrong?: number | null; disabled?: boolean; onChoose: (n: number) => void;
}) {
  return (
    <div className="spot-pic" dir="ltr">
      <LessonPicture picture={picture} className="spot-img" />
      {spots.map((s) => (
        <button key={s.position} type="button" disabled={disabled} aria-pressed={chosen === s.position}
          className={`spot ${chosen === s.position ? "chosen" : ""} ${right === s.position ? "right" : ""} ${wrong === s.position ? "wrong" : ""}`}
          style={{ left: `${s.x}%`, top: `${s.y}%` }} onClick={() => onChoose(s.position)}>
          {s.position}
        </button>
      ))}
    </div>
  );
}

function Scene({ item }: { item: Extract<Item, { type: "scene" }> }) {
  const { t } = useSession();
  const [chosen, setChosen] = useState<number | null>(null);
  const spot = item.spots.find((s) => s.position === chosen);
  return (
    <div className="item">
      <div className="kind">{t("lesson_scene")}</div>
      <SpotPicture picture={item.image} spots={item.spots} chosen={chosen} onChoose={setChosen} />
      {spot ? (
        <p className="big"><span className="spot-num">{spot.position}</span> <Ru>{spot.stressed_form || spot.form}</Ru> <Speak text={spot.stressed_form || spot.form} />
          {spot.explain && <span className="meaning"> — {spot.explain}</span>}</p>
      ) : <p className="small muted">{t("tap_number")}</p>}
    </div>
  );
}

function LessonPicture({ picture, className }: { picture: Picture; className: string }) {
  return <img className={className} src={picture.url} alt={picture.alt_explain ?? ""} loading="lazy"
    width={picture.width ?? undefined} height={picture.height ?? undefined} />;
}

function ItemView({ item, attemptId, ready, onAnswered }: { item: Item; attemptId: number | null; ready: boolean; onAnswered: (r: Result) => void }) {
  const { t, lang } = useSession();
  const [reveal, setReveal] = useState(false);
  switch (item.type) {
    case "vocabulary": {
      const lex = item.lexeme;
      const translit = lex.transliteration[lang === "ar" ? "ar" : "lat"];
      return (
        <div className="item word">
          <div className="kind">{t("lesson_word")}</div>
          {item.image && <LessonPicture picture={item.image} className="word-pic" />}
          <div className="big"><Ru>{lex.stressed_form || lex.form}</Ru> <Speak text={lex.stressed_form || lex.form} audio={lex.audio} /></div>
          {translit && <div className="muted">{translit}</div>}
          <div className="meaning">{item.explanations.map((e) => e.form).join("، ")}</div>
          {item.explanations[0]?.note && <div className="small muted"><Markdown text={item.explanations[0].note} /></div>}
          {item.examples[0] && <p><Ru>{shown(item.examples[0].target)}</Ru> — {item.examples[0].explain?.text}</p>}
        </div>
      );
    }
    case "sentence":
      return (
        <div className="item">
          <div className="kind">{t("lesson_sentence")}</div>
          <p className="big"><Ru>{shown(item.target)}</Ru> <Speak text={shown(item.target)} audio={item.target.audio} /></p>
          {reveal ? <p className="meaning">{item.explain?.text}</p>
            : <button className="btn secondary" onClick={() => setReveal(true)}>{t("show_translation")}</button>}
        </div>
      );
    case "grammar":
      return (
        <div className="item">
          <div className="kind">{t("lesson_rule")}</div>
          <h2><Ru>{item.title_target}</Ru></h2>
          {item.title_explain && <p className="muted">{item.title_explain}</p>}
          {item.explanation_explain && <Markdown text={item.explanation_explain} />}
        </div>
      );
    case "dialogue":
      return (
        <div className="item">
          <div className="kind">{t("lesson_dialogue")}</div>
          <h2><Ru>{item.title_target}</Ru></h2>
          {item.lines.filter((l) => l.image).slice(0, 1).map((l, i) => <LessonPicture key={i} picture={l.image!} className="scene-pic" />)}
          <table className="dialogue"><tbody>
            {item.lines.map((l, i) => (
              <tr key={i}><th><Ru>{l.speaker}</Ru></th><td><Ru>{shown(l.target)}</Ru> <Speak text={shown(l.target)} audio={l.target.audio} /></td><td className="muted">{l.explain?.text}</td></tr>
            ))}
          </tbody></table>
        </div>
      );
    case "scene":
      return <Scene key={item.item_id} item={item} />;
    case "exercise":
      return (
        <div className="item">
          <div className="kind">{t("lesson_exercise")}</div>
          <Exercise key={item.item_id} item={item} attemptId={attemptId} ready={ready} onAnswered={onAnswered} />
        </div>
      );
    case "verb": {
      const pronoun: Record<string, string> = { "1sg": "я", "2sg": "ты", "3sg": "он / она", "1pl": "мы", "2pl": "вы", "3pl": "они" };
      return (
        <div className="item">
          <div className="kind">{t("lesson_word")}</div>
          <div className="big"><Ru>{item.lexeme.stressed_form || item.lexeme.form}</Ru></div>
          <div className="meaning">{item.explanations.map((e) => e.form).join("، ")}</div>
          <table className="dialogue"><tbody>
            {item.forms.map((f, i) => (
              <tr key={i}><th><Ru>{pronoun[`${f.person}${f.number}`] ?? f.number}</Ru></th><td><Ru>{f.stressed_form || f.form}</Ru></td></tr>
            ))}
          </tbody></table>
        </div>
      );
    }
    default:
      return null;
  }
}

export function LessonPlayer() {
  const { id } = useParams();
  const { t, lang } = useSession();
  const [lesson, setLesson] = useState<Lesson | null>(null);
  const [index, setIndex] = useState(0);
  const [attemptId, setAttemptId] = useState<number | null>(null);
  const [ready, setReady] = useState(false);
  const [answered, setAnswered] = useState<Record<number, boolean>>({});
  const [done, setDone] = useState<{ score: number; correct: number; total: number } | null>(null);
  const [error, setError] = useState(false);

  useEffect(() => {
    api<Lesson>(`/api/v2/content/lessons/${id}`)
      .then((l) => {
        setLesson(l);
        return post<{ attempt_id: number }>("/api/v1/me/attempts", { kind: "practice", lesson_id: l.lesson_id })
          .then((a) => setAttemptId(a.attempt_id))
          .catch(() => setAttemptId(null))
          .finally(() => setReady(true));
      })
      .catch(() => setError(true));
  }, [id]);

  // A language switch reloads the texts only: same items in the same order,
  // so the student keeps their place and the attempt goes on.
  const shownLang = useRef(lang);
  useEffect(() => {
    if (shownLang.current === lang) return;
    shownLang.current = lang;
    api<Lesson>(`/api/v2/content/lessons/${id}`)
      .then((l) => setLesson(l))
      .catch(() => { /* keep the texts already shown */ });
  }, [id, lang]);

  if (error) return <p className="pad">{t("error")}</p>;
  if (!lesson) return <p className="muted pad">{t("loading")}</p>;

  const items = lesson.items;
  const item = items[index];
  const exercises = items.filter((i) => i.type === "exercise");
  const blocked = item?.type === "exercise" && !(item.item_id in answered);

  async function finish() {
    const correct = Object.values(answered).filter(Boolean).length;
    let score = exercises.length ? Math.round((100 * correct) / exercises.length) : 100;
    if (attemptId !== null) {
      try { score = (await post<{ score: number }>(`/api/v1/me/attempts/${attemptId}/finish`, {})).score; } catch { /* keep local */ }
    }
    setDone({ score, correct, total: exercises.length });
  }

  if (done) {
    return (
      <div className="card center stack">
        <h1>{t("done_title")}</h1>
        <p className="big"><bdi dir="ltr">{done.correct} / {done.total}</bdi> <span className="muted small">{t("done_score")}</span></p>
        <Link className="btn" to="/learn">{t("to_map")}</Link>
      </div>
    );
  }

  return (
    <div className="stack player">
      <div>
        <h1><Ru>{lesson.title_target}</Ru></h1>
        {lesson.objective_explain && <p className="muted"><Mixed text={lesson.objective_explain} /></p>}
        <div className="progress" aria-hidden="true"><i style={{ width: `${(100 * index) / items.length}%` }} /></div>
      </div>
      <section className="card">
        <ItemView key={item.item_id} item={item} attemptId={attemptId} ready={ready}
          onAnswered={(r) => setAnswered((a) => ({ ...a, [item.item_id]: r.is_correct }))} />
      </section>
      <div className="nav">
        <button className="btn secondary" disabled={index === 0} onClick={() => setIndex(index - 1)}>{t("back")}</button>
        <span className="muted small">{index + 1} / {items.length}</span>
        {index < items.length - 1
          ? <button className="btn" disabled={blocked} onClick={() => setIndex(index + 1)}>{t("next")}</button>
          : <button className="btn" disabled={blocked} onClick={finish}>{t("finish")}</button>}
      </div>
    </div>
  );
}
