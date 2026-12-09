# Понятно — Database ER and UML Modeling Report

**Document status:** Design proposal v0.2 — coordinated review draft  
**Date:** 2026-10-19  
**Viewpoint:** Conceptual/logical data model and modular-monolith behavior  
**Implementation status:** Not implemented or verified  
**Change governance:** Shared branch; primary human owner must be named before merge; content/training reviewer re-reviews passed; final joint review review required after verification

## 1. Purpose and scope

This report translates the currently approved product scope into reviewable database and software models. It is suitable as a design chapter or appendix in the graduation report and as an input to later schema and implementation work.

The diagrams are deliberately **not** presented as the authoritative 29-table physical schema. The accepted `001_initial` migration, exact 29-table schema, 282-test suite, and detailed response contract for `GET /content/lessons/{id}` are not present in this repository. When those artifacts are recovered, this proposal must be reconciled against them before table or migration work begins.

The report covers:

- multilingual curriculum and content;
- users, roles, teacher groups, tests, and assignments;
- attempts, answers, progress, observed errors, and adaptive review;
- listening, shadowing, and learner recordings;
- modular-monolith responsibilities and two critical behavioral flows.

Russian Life is outside the runtime boundary. Its learning material may enter only through a validated, attributable content-import process.

## 2. Why these models were selected

| Model | Question answered | Why it is needed |
| --- | --- | --- |
| Logical ERD — curriculum | What persistent facts form multilingual lessons? | Makes content ownership, translations, and many-to-many lesson composition explicit. |
| Logical ERD — identity and teaching | Who may teach, join groups, create tests, and receive assignments? | Exposes authorization relationships that cannot safely be inferred from UI screens. |
| Logical ERD — learning and audio | How are attempts, progress, errors, review state, and recordings related? | Separates immutable learning events from derived/current learning state. |
| UML component/class view | Which module owns each responsibility? | Preserves the modular-monolith decision and academic ownership boundaries. |
| UML sequence | How does a submitted answer update learning state safely? | Shows transaction, idempotency, authorization, and cross-module contract order. |
| UML state machine | How does content move from draft to publication? | Prevents invalid publication and makes validation/audit responsibilities explicit. |

## 3. Requirements classification

### 3.1 Stated facts

- The backend uses FastAPI/Pydantic, SQLAlchemy 2.x, PostgreSQL 16, and Alembic.
- The application is a modular monolith with one shared PostgreSQL database.
- The content track owns levels, topics, lessons, vocabulary, grammar, multilingual explanations, exercises, content administration, and Russian Life imports.
- The training track owns listening, dialogues, podcasts, shadowing, recordings, attempts, answers, progress, errors, adaptive review, teacher groups, tests, assignments, dashboards, and analytics.
- The public route `GET /content/lessons/{id}` is frozen, although its exact response schema is currently unavailable.
- Arabic RTL, mixed Russian text, accessibility, privacy, authorization, migration safety, and rollback are quality requirements.

### 3.2 Reversible design assumptions

These assumptions allow modeling to proceed but are not frozen contracts:

1. A person is represented by one `User` and may hold more than one `Role`.
2. A curriculum follows `Level → Topic → Lesson`; ordering is a logical domain fact, while exact column names/types remain physical-design decisions.
3. Lessons may reuse vocabulary and grammar through associative entities.
4. Translations are stored per content entity and locale, avoiding an unenforced polymorphic foreign key.
5. `LearningUnit` is a conceptual reviewable item. Its physical representation must be reconciled with the missing baseline.
6. Each answer submission carries its own idempotency identity. Whether a later answer supersedes an earlier answer or represents a correction/regrade remains an open learning-state decision.
7. Audio metadata belongs in PostgreSQL; audio bytes may use object storage. The storage provider is intentionally unspecified.
8. Deletion defaults to restriction or archival for referenced academic evidence. Recording retention and deletion periods remain open privacy decisions.

### 3.3 Open questions

- Which locales are mandatory at launch, and which content fields require translation?
- What structured import provenance is required for Russian Life material: source identity/version, original record key, import batch, attribution/license, transformation history, reviewer, and validation result?
- Is a lesson owned by exactly one topic in the accepted schema, or can it be reused across topics?
- What is the exact learning target for SM-2: vocabulary, grammar, exercise item, lesson, or a dedicated review unit?
- Which SM-2 variant is approved, including rating scale, initial values, rounding, lapse behavior, interval/ease bounds, late-review policy, and due-time timezone convention? Implementation is blocked until this contract is recorded.
- Are answers immutable after submission? Can a learner answer the same item more than once, and how are supersession and teacher regrades represented?
- Are recordings stored locally, in object storage, or both? What are the retention period, withdrawal-of-consent effect, export rule, and access matrix for learner, assigned teacher, co-teacher, administrator, and support roles?
- Which recording lifecycle states are required (for example uploading, processing, ready, failed, deletion pending, deleted), and what retry/recovery events are legal?
- Can a group have multiple instructors and can a learner belong to multiple groups?
- Does an assignment snapshot its recipients at issue time, or follow later group-membership changes?
- What is the complete attempt lifecycle for exercise, test, and assignment contexts, including timeout, abandonment, scoring, regrade, and invalidation?
- On an adaptive-review version conflict, is the transaction returned as a retryable conflict or automatically recomputed? The proposal below chooses rollback plus explicit retry, pending approval.
- What are the exact table/column names and deletion rules in `001_initial`?

## 4. Compact glossary

| Term | Stable meaning |
| --- | --- |
| User | Authenticated person; learner, teacher, administrator, or a combination through roles. |
| Locale | Supported language/region identifier used for localized content and interface behavior. |
| Level | Curriculum proficiency level. |
| Topic | Thematic curriculum section within a level. |
| Lesson | Ordered learning unit exposed through the frozen lesson endpoint. |
| VocabularyItem | Russian lexical item with curated language facts and localized explanations. |
| GrammarRule | Curated grammar concept with localized explanations. |
| Exercise | Assessable activity containing one or more items when publishable. |
| LearningActivity | Conceptual FK-safe supertype for an attemptable/assignable exercise or test; physical realization is pending baseline recovery. |
| Attempt | One learner execution of an exercise, test, assignment, or practice activity. |
| Answer | Idempotently recorded learner submission to one exercise item within an attempt. |
| ErrorObservation | Classified learning error evidenced by an answer. |
| LearningProgress | Current or derived learner state for a lesson. |
| ReviewState | Current adaptive-review scheduling state for one learner and one learning unit. |
| AudioContent | Dialogue, mini-podcast, or listening asset and its metadata. |
| Recording | Learner-created audio associated with shadowing/listening practice. |
| TeacherGroup | Teacher-managed cohort of learners. |
| Assignment | Teacher-issued work for a group with dates and status. |
| AssignmentRecipient | Historical per-learner assignment eligibility and completion state, independent of later group membership changes. |

## 5. Logical ERD — multilingual curriculum

```mermaid
erDiagram
  LEVEL ||--o{ TOPIC : contains
  LEVEL ||--o{ LEVEL_TRANSLATION : localizes
  LOCALE ||--o{ LEVEL_TRANSLATION : identifies
  TOPIC ||--o{ LESSON : contains
  TOPIC ||--o{ TOPIC_TRANSLATION : localizes
  LOCALE ||--o{ TOPIC_TRANSLATION : identifies
  LESSON ||--o{ LESSON_TRANSLATION : localizes
  LOCALE ||--o{ LESSON_TRANSLATION : identifies

  LESSON ||--o{ LESSON_VOCABULARY : uses
  VOCABULARY_ITEM ||--o{ LESSON_VOCABULARY : appears_in
  VOCABULARY_ITEM ||--o{ LEXICAL_SENSE : has
  LEXICAL_SENSE ||--o{ VOCABULARY_TRANSLATION : localizes
  LOCALE ||--o{ VOCABULARY_TRANSLATION : identifies
  VOCABULARY_ITEM ||--o{ VOCABULARY_FEATURE : describes
  MORPHOLOGICAL_FEATURE ||--o{ VOCABULARY_FEATURE : classifies
  VOCABULARY_ITEM ||--o{ VOCABULARY_RELATION : source
  VOCABULARY_ITEM ||--o{ VOCABULARY_RELATION : target

  LESSON ||--o{ LESSON_GRAMMAR : teaches
  GRAMMAR_RULE ||--o{ LESSON_GRAMMAR : appears_in
  GRAMMAR_RULE ||--o{ GRAMMAR_TRANSLATION : localizes
  LOCALE ||--o{ GRAMMAR_TRANSLATION : identifies

  LESSON ||--o{ EXERCISE : provides
  EXERCISE ||--o{ EXERCISE_ITEM : contains
  EXERCISE_ITEM ||--o{ EXERCISE_ITEM_TRANSLATION : localizes
  LOCALE ||--o{ EXERCISE_ITEM_TRANSLATION : identifies
  EXERCISE_ITEM ||--o{ ANSWER_OPTION : offers
  ANSWER_OPTION ||--o{ ANSWER_OPTION_TRANSLATION : localizes
  LOCALE ||--o{ ANSWER_OPTION_TRANSLATION : identifies
  EXERCISE_ITEM ||--o{ ACCEPTED_ANSWER : accepts

  LEVEL {
    uuid level_id PK
    string code UK
    int display_order
  }
  LEVEL_TRANSLATION {
    uuid level_id PK, FK
    string locale_code PK, FK
    string name
  }
  TOPIC {
    uuid topic_id PK
    uuid level_id FK
    string code
    int display_order
  }
  TOPIC_TRANSLATION {
    uuid topic_id PK, FK
    string locale_code PK, FK
    string name
    text description
  }
  LESSON {
    uuid lesson_id PK
    uuid topic_id FK
    string code
    int display_order
    string publication_state
  }
  LOCALE {
    string locale_code PK
    string text_direction
  }
  LESSON_TRANSLATION {
    uuid lesson_id PK, FK
    string locale_code PK, FK
    string title
    text explanation
  }
  VOCABULARY_ITEM {
    uuid vocabulary_id PK
    string russian_lemma
    string stress_form
    string part_of_speech
    string provenance_ref
  }
  LEXICAL_SENSE {
    uuid sense_id PK
    uuid vocabulary_id FK
    int sense_order
    string register_code
  }
  VOCABULARY_TRANSLATION {
    uuid sense_id PK, FK
    string locale_code PK, FK
    string meaning
  }
  MORPHOLOGICAL_FEATURE {
    string feature_code PK
    string feature_kind
  }
  VOCABULARY_FEATURE {
    uuid vocabulary_id PK, FK
    string feature_code PK, FK
    string feature_value
  }
  VOCABULARY_RELATION {
    uuid source_vocabulary_id PK, FK
    uuid target_vocabulary_id PK, FK
    string relation_type PK
  }
  LESSON_VOCABULARY {
    uuid lesson_id PK, FK
    uuid vocabulary_id PK, FK
    int display_order
  }
  GRAMMAR_RULE {
    uuid grammar_id PK
    string code UK
  }
  GRAMMAR_TRANSLATION {
    uuid grammar_id PK, FK
    string locale_code PK, FK
    string title
    text explanation
  }
  LESSON_GRAMMAR {
    uuid lesson_id PK, FK
    uuid grammar_id PK, FK
    int display_order
  }
  EXERCISE {
    uuid exercise_id PK
    uuid lesson_id FK
    string exercise_type
    string publication_state
  }
  EXERCISE_ITEM {
    uuid item_id PK
    uuid exercise_id FK
    int display_order
    string response_kind
  }
  EXERCISE_ITEM_TRANSLATION {
    uuid item_id PK, FK
    string locale_code PK, FK
    text prompt
    text explanation
  }
  ANSWER_OPTION {
    uuid option_id PK
    uuid item_id FK
    int display_order
    boolean is_correct
  }
  ANSWER_OPTION_TRANSLATION {
    uuid option_id PK, FK
    string locale_code PK, FK
    text option_text
  }
  ACCEPTED_ANSWER {
    uuid accepted_answer_id PK
    uuid item_id FK
    string answer_value
    string normalization_rule
  }
```

### Why and how

- `LessonVocabulary` and `LessonGrammar` resolve reusable many-to-many relationships and carry lesson-specific ordering.
- Level, topic, lesson, lesson content, exercise items, and answer options carry explicit curricular/display order; the physical schema must enforce positive values and uniqueness within the owning parent where the product requires a strict order.
- Translation entities use composite uniqueness `(content_id, locale_code)`, which prevents duplicate translations without relying on a polymorphic `subject_type/subject_id` pair.
- Lexical senses prevent polysemous Russian lemmas from being forced into one translated meaning. Controlled morphology and typed vocabulary relations can represent facts such as aspect pairs without hiding them in prose.
- Russian spelling, stress, `е/ё`, morphology, and provenance belong to curated vocabulary facts, not presentation-only text.
- Exercise-item translations carry learner-facing prompts and explanations. Choice options and accepted open responses are separate because their validation and localization rules differ.
- The diagram is normalized around one source of truth for each content fact. Search indexes or denormalized read models should be added only after a measured query requirement.
- A published exercise requiring at least one complete item is a state-dependent cross-row rule. A foreign key alone cannot enforce it; publication must validate prompts, response configuration, answer keys, and required locales transactionally.
- The mandatory launch locales and fallback policy are unresolved. Publication code must not infer either from whichever translations happen to exist.

## 6. Logical ERD — identity, groups, tests, and assignments

```mermaid
erDiagram
  USER ||--o{ USER_ROLE : has
  ROLE ||--o{ USER_ROLE : grants

  USER ||--o{ GROUP_INSTRUCTOR : instructs
  TEACHER_GROUP ||--o{ GROUP_INSTRUCTOR : has
  USER ||--o{ GROUP_MEMBERSHIP : joins
  TEACHER_GROUP ||--o{ GROUP_MEMBERSHIP : contains

  USER ||--o{ TEST : authors
  TEST ||--o{ TEST_EXERCISE : contains
  EXERCISE ||--o{ TEST_EXERCISE : reused_by
  EXERCISE o|--|| LEARNING_ACTIVITY : exercise_subtype
  TEST o|--|| LEARNING_ACTIVITY : test_subtype

  USER ||--o{ ASSIGNMENT : creates
  TEACHER_GROUP ||--o{ ASSIGNMENT : receives
  LEARNING_ACTIVITY ||--o{ ASSIGNMENT : assigned_as
  ASSIGNMENT ||--o{ ASSIGNMENT_RECIPIENT : snapshots
  USER ||--o{ ASSIGNMENT_RECIPIENT : receives
  LEARNING_ACTIVITY ||--o{ ASSIGNMENT_RECIPIENT : snapshots_target

  USER {
    uuid user_id PK
    string account_status
  }
  ROLE {
    string role_code PK
  }
  USER_ROLE {
    uuid user_id PK, FK
    string role_code PK, FK
  }
  TEACHER_GROUP {
    uuid group_id PK
    string group_status
  }
  GROUP_INSTRUCTOR {
    uuid group_id PK, FK
    uuid user_id PK, FK
    string instructor_role
  }
  GROUP_MEMBERSHIP {
    uuid group_id PK, FK
    uuid user_id PK, FK
    string membership_status
    timestamp joined_at
  }
  TEST {
    uuid test_id PK
    uuid author_user_id FK
    string publication_state
  }
  TEST_EXERCISE {
    uuid test_id PK, FK
    uuid exercise_id PK, FK
    int display_order
  }
  LEARNING_ACTIVITY {
    uuid activity_id PK
    string activity_kind
  }
  ASSIGNMENT {
    uuid assignment_id PK
    uuid group_id FK
    uuid creator_user_id FK
    uuid activity_id FK
    timestamp issued_at
    timestamp due_at
    string assignment_status
  }
  ASSIGNMENT_RECIPIENT {
    uuid assignment_recipient_id PK
    uuid assignment_id FK
    uuid learner_user_id FK
    uuid activity_id FK
    string recipient_status
    timestamp assigned_at
    timestamp completed_at
  }
```

### Why and how

- Roles and group participation are explicit associative entities because they carry authorization and lifecycle facts.
- `GroupInstructor` permits reversible support for co-teaching without forcing every user with a teacher role to access every group.
- A test reuses exercises through `TestExercise`, preserving ordering without duplicating exercise content.
- `LearningActivity` is a conceptual FK-safe supertype for attemptable and assignable exercises/tests. Each exercise/test has one activity identity; each activity has **exactly one** subtype (`Exercise XOR Test`). The ER notation can show optional subtype ends but not the XOR itself, so a discriminator plus subtype constraint/trigger and negative tests must enforce total, disjoint specialization. Its physical form remains blocked on baseline reconciliation.
- `AssignmentRecipient` snapshots each learner who received an assignment and its status. Later group membership changes therefore do not rewrite historical assignment eligibility. The exact issue-time synchronization policy remains open.
- A unique constraint on `(assignment_id, learner_user_id)` prevents duplicate recipients. The recipient also snapshots the assigned activity; a composite FK/constraint must guarantee that `(assignment_id, activity_id)` matches the parent assignment. Recipient state transitions require service-level validation.
- Database relationships establish membership facts; the service layer must still verify that the acting teacher instructs the target group before reading learner attempts or creating assignments.

## 7. Logical ERD — attempts, learning state, adaptive review, and audio

```mermaid
erDiagram
  USER ||--o{ ATTEMPT : makes
  LEARNING_ACTIVITY ||--o{ ATTEMPT : attempted_as
  ASSIGNMENT_RECIPIENT o|--o{ ATTEMPT : contextualizes
  ATTEMPT ||--o{ ANSWER : contains
  EXERCISE_ITEM ||--o{ ANSWER : answered_by
  ANSWER ||--o{ ERROR_OBSERVATION : evidences
  ERROR_DEFINITION ||--o{ ERROR_OBSERVATION : classifies

  USER ||--o{ LEARNING_PROGRESS : owns
  LESSON ||--o{ LEARNING_PROGRESS : measures

  USER ||--o{ REVIEW_STATE : schedules
  LEARNING_UNIT ||--o{ REVIEW_STATE : reviewed_as

  AUDIO_CONTENT ||--o{ SHADOWING_PROMPT : contains
  SHADOWING_PROMPT ||--o{ RECORDING : prompts
  USER ||--o{ RECORDING : creates
  ATTEMPT o|--o{ RECORDING : includes

  ATTEMPT {
    uuid attempt_id PK
    uuid learner_user_id FK
    uuid activity_id FK
    uuid assignment_recipient_id FK
    string start_idempotency_key UK
    string attempt_state
    timestamp started_at
    timestamp submitted_at
  }
  ANSWER {
    uuid answer_id PK
    uuid attempt_id FK
    uuid item_id FK
    string submission_key UK
    json response_payload
    decimal awarded_score
    timestamp answered_at
  }
  ERROR_OBSERVATION {
    uuid error_id PK
    uuid answer_id FK
    string error_code
    string taxonomy_version
    timestamp observed_at
  }
  ERROR_DEFINITION {
    string error_code PK
    string taxonomy_version PK
    string error_category
  }
  LEARNING_PROGRESS {
    uuid progress_id PK
    uuid learner_user_id FK
    uuid lesson_id FK
    decimal completion_ratio
    timestamp updated_at
  }
  LEARNING_UNIT {
    uuid learning_unit_id PK
    string unit_kind
    string source_ref
  }
  REVIEW_STATE {
    uuid learner_user_id PK, FK
    uuid learning_unit_id PK, FK
    timestamp due_at
    decimal ease_factor
    int interval_days
    int repetition_count
    int version
  }
  AUDIO_CONTENT {
    uuid audio_content_id PK
    string audio_kind
    string storage_ref
  }
  SHADOWING_PROMPT {
    uuid prompt_id PK
    uuid audio_content_id FK
    int start_ms
    int end_ms
  }
  RECORDING {
    uuid recording_id PK
    uuid learner_user_id FK
    uuid prompt_id FK
    uuid attempt_id FK
    string storage_ref
    string recording_state
    string consent_version
    timestamp created_at
    timestamp delete_after
  }
```

### Why and how

- `Attempt` and `Answer` record what happened; `LearningProgress` and `ReviewState` represent derived/current state. This avoids rewriting historical evidence when the scheduling algorithm changes.
- Attempt start and answer submission have distinct idempotency identities. An answer-level unique key prevents a retried submission from appending a second answer; exact key scope and response replay storage remain physical-contract decisions.
- Attempts target a conceptual `LearningActivity`. When assignment context exists, two invariants are mandatory: `Attempt.learner_user_id = AssignmentRecipient.learner_user_id` and `Attempt.activity_id = AssignmentRecipient.activity_id`. The physical model should prefer a composite FK from the attempt to a unique recipient tuple; otherwise one transaction plus negative integrity/authorization tests must enforce both before insert.
- `(learner_user_id, lesson_id)` should be unique for current lesson progress, and `(learner_user_id, learning_unit_id)` is the identity of current review state.
- `version` supports optimistic concurrency so two answers cannot silently overwrite one review schedule.
- Error observations point to a versioned taxonomy so later classification changes do not make historical analytics ambiguous.
- `Recording` contains lifecycle, consent, and deletion metadata. Access authorization, consent withdrawal, secure object-store policy, deletion jobs, export rules, and audit events are required in addition to foreign keys; implementation is blocked until their policy is approved.
- `LearningUnit` is explicitly conceptual. The team must choose a FK-safe physical realization after recovering the accepted schema; `source_ref` must not become an unchecked polymorphic reference by accident.

## 8. UML component/class view — modular-monolith responsibilities

```mermaid
classDiagram
  class ContentModule {
    <<component>>
    +getLesson(lessonId, locale)
    +publishContent(command)
  }
  class TrainingModule {
    <<component>>
    +startAttempt(command)
    +submitAnswer(command)
  }
  class LearningStateModule {
    <<component>>
    +recordError(event)
    +updateProgress(event)
    +scheduleReview(event)
  }
  class TeachingModule {
    <<component>>
    +assignWork(command)
    +readGroupProgress(query)
  }
  class IdentityModule {
    <<component>>
    +authorize(actor, action, resource)
  }
  class AudioModule {
    <<component>>
    +issueUpload(command)
    +registerRecording(command)
  }
  class LessonContract {
    <<interface>>
    +getLesson(lessonId, locale)
  }
  class LearningEventContract {
    <<interface>>
    +answerSubmitted(event)
  }
  class Persistence {
    <<component>>
    +transaction(work)
  }

  ContentModule ..|> LessonContract : provides
  TrainingModule ..> LessonContract : consumes
  TrainingModule ..> LearningEventContract : publishes
  LearningStateModule ..> LearningEventContract : consumes
  TeachingModule ..> IdentityModule : authorizes through
  TrainingModule ..> IdentityModule : authorizes through
  AudioModule ..> IdentityModule : authorizes through
  ContentModule ..> Persistence : persists
  TrainingModule ..> Persistence : persists
  LearningStateModule ..> Persistence : persists
  TeachingModule ..> Persistence : persists
  AudioModule ..> Persistence : persists metadata
```

### Why and how

- The diagram models software responsibilities, not database foreign keys.
- Training consumes the frozen lesson contract; it must not import content-module persistence internals.
- Learning-state logic is separated from attempt capture so SM-2 behavior can be tested deterministically.
- All modules share one process and database transaction boundary, consistent with ADR 0001. This does not authorize uncontrolled cross-module table access.
- Identity is a shared service because group ownership, teacher access, recording access, and content administration all depend on it.

## 9. UML sequence — submit an answer and update learning state

**Scenario:** an authenticated learner submits one answer.  
**Preconditions:** the attempt is open; the activity/item contract is valid; the answer-submission key has not been used for a different command.

```mermaid
sequenceDiagram
  actor Learner
  participant API as FastAPI Boundary
  participant Identity as Identity Module
  participant Training as Training Module
  participant State as Learning State Module
  participant DB as PostgreSQL

  Learner->>API: Submit answer(attemptId, itemId, payload, submissionKey)
  API->>Identity: authorize(user, submit_answer, attemptId)
  alt Unauthorized or attempt not owned
    Identity-->>API: deny
    API-->>Learner: 403 without learner data leakage
  else Authorized
    Identity-->>API: allow
    API->>Training: submitAnswer(command)
    Training->>DB: begin transaction
    Training->>DB: lock attempt and check state/submissionKey
    alt Duplicate accepted submission
      DB-->>Training: existing result
      Training->>DB: close read-only transaction
      Training-->>API: same accepted result
      API-->>Learner: idempotent response
    else Attempt closed or payload invalid
      Training->>DB: rollback
      Training-->>API: domain validation error
      API-->>Learner: 409 or 422 contract response
    else New valid answer
      Training->>DB: append answer and score evidence
      Training->>State: applyAnswerSubmitted(event, clock)
      State->>DB: append error observations
      State->>DB: update progress and review state with version check
      alt Concurrent review-state update
        DB-->>State: version conflict
        State-->>Training: conflict
        Training->>DB: rollback entire transaction
        Training-->>API: retryable domain conflict
        API-->>Learner: retry with same submissionKey
      else State updated
        State-->>Training: learning-state result
        Training->>DB: commit
        Training-->>API: accepted result
        API-->>Learner: score/progress allowed by contract
      end
    end
  end
```

### Why and how

- Authorization happens before returning attempt data.
- Attempt, answer, errors, progress, and review-state changes must either commit consistently or follow an explicitly documented eventual-consistency design. The current modular-monolith baseline favors one transaction.
- Answer-level idempotency returns the same committed outcome for a repeated request instead of duplicating answers. Reusing a key with a different command must be rejected.
- A review-state version conflict rolls back the answer, error, progress, and review-state writes together. The client may retry the same submission key; no hidden automatic retry is claimed until the concurrency policy is approved.
- The clock is passed into adaptive logic so timezone and boundary tests are deterministic.
- The exact HTTP status/error envelope remains subject to the missing frozen contract and must not be finalized from this diagram alone.

## 10. UML state machine — content publication lifecycle

```mermaid
stateDiagram-v2
  [*] --> Draft : create
  Draft --> Draft : edit
  Draft --> Validating : requestValidation
  Validating --> Draft : validationFailed / recordIssues
  Validating --> Ready : validationPassed
  Ready --> Published : publish [authorized and dependenciesValid]
  Ready --> Draft : editRequested
  Published --> Archived : archive [authorized]
```

### Why and how

- This diagram governs publication state only. It does not claim that revision history or an audit-event persistence model already exists.
- Validation must cover required locales, Russian linguistic quality, references, exercises, accessibility-relevant text, and provenance where imported.
- `publish` and `archive` require authorization. Before implementation, the team must decide whether audit history is an append-only table, external event sink, or both, and define actor/time/reason fields and retention.
- Invalid transitions, such as `Draft → Published` without validation, are rejected by the content service and tested. A checked status column alone cannot validate cross-row translation or exercise completeness.
- Revision numbering is decided: a revision number is allocated when a new revision is created, either by an editor opening one (Д-18) or by importing a lesson file with a higher `lesson.revision` (Д-60), never at publish time. A newer file rebuilds a published lesson's items and keeps its id; exercises it drops are withdrawn (migration 004, Д-52) instead of being deleted, and `lesson_progress.lesson_revision` keeps the revision a result was earned on (Д-61). Archived-content restoration is still intentionally omitted.

## 11. Decision and enforcement log

| Rule or decision | Model element | Proposed enforcement | Status |
| --- | --- | --- | --- |
| One translation per content item and locale | Translation composite identities | Composite `PRIMARY KEY` or `UNIQUE` plus FKs | Proposed; reconcile with baseline |
| Reusable vocabulary and grammar preserve lesson order | `LessonVocabulary`, `LessonGrammar` | Association PK/UNIQUE plus positive/order uniqueness checks | Proposed |
| Russian Life is not a runtime dependency | `provenance_ref` placeholder and import boundary | Offline import, validation report, repository/runtime dependency tests | Stated rule; structured provenance schema open |
| Teacher access is group-scoped | `GroupInstructor`, `GroupMembership` | FKs plus service authorization and negative tests | Required; exact role matrix open |
| Every activity has exactly one subtype | `LearningActivity`, `Exercise`, `Test` | Discriminator plus total/disjoint subtype constraint or trigger and negative tests | Required; physical mechanism open |
| Assigned attempt matches recipient and target | `Attempt`, `AssignmentRecipient`, `Assignment` | Composite FK chain preferred; transaction guard plus negative tests otherwise | Required invariant |
| Repeated submission does not duplicate an attempt/answer | `start_idempotency_key`, `Answer.submission_key` | Separate unique scopes plus transaction and stored response policy | Required; exact scopes open |
| Learning history is not overwritten by current state | `Answer`/`ErrorObservation` vs `Progress`/`ReviewState` | Append events; update current state in transaction | Proposed |
| One current review state per learner/unit | `ReviewState` composite identity | Composite PK/UNIQUE; optimistic version check | Proposed |
| Concurrent adaptive updates are detected | `ReviewState.version` | Optimistic concurrency or row lock in transaction | Required behavior; mechanism reversible |
| Adaptive-review calculation is deterministic | `ReviewState` plus algorithm contract | Approved variant, rating/default/boundary/time rules, unit tests with injected clock | BLOCKED — algorithm contract absent |
| Recording access and deletion are controlled | `Recording` consent/deletion metadata | Authorization, object-store policy, scheduled deletion, audit | Required; retention period open |
| Only validated content is publishable | Publication state machine | Service transition guard, transaction, tests; audit persistence still open | Proposed from C-106 acceptance |
| Frozen lesson contract is preserved | `LessonContract` interface | Contract/OpenAPI tests after artifact recovery | Accepted contract; details blocked |

## 12. Privacy and lifecycle contracts that block recording implementation

The model deliberately does not invent policy answers. The following contracts require product/legal approval and executable authorization tests before learner recording storage is implemented.

| Contract | Minimum decision required | Current status |
| --- | --- | --- |
| Access matrix | Learner, assigned teacher, co-teacher, administrator, and support read/download/delete rights | OPEN — implementation blocked |
| Consent | Consent text/version, evidence time, withdrawal behavior, and treatment of already submitted assignments | OPEN — implementation blocked |
| Lifecycle | Legal states and transitions for upload, processing, ready, failure, retry, deletion pending, and deleted | OPEN — implementation blocked |
| Retention/deletion | Retention period, hold exceptions, deletion job SLA, backups, and proof of deletion | OPEN — implementation blocked |
| Export | Who may request/export audio and metadata; format, expiration, and audit | OPEN — implementation blocked |
| Storage security | Provider, encryption, signed URL lifetime, object key isolation, malware/content validation, and recovery | OPEN — implementation blocked |

Likewise, attempt states (`started`, `submitted`, `timed_out`, `abandoned`, `invalidated`, and regraded variants) are examples rather than an approved enum. Scoring, timeout, regrade, and analytics rules must be defined before persistence constraints are frozen. Dashboards must derive only from committed domain facts, never from rolled-back or partially uploaded activity.

## 13. Normalization and physical-design notes

- The proposed logical relations target at least third normal form: translations, memberships, reusable lesson content, and test composition are separate relationship facts.
- Derived dashboards and analytics are not modeled as sources of truth. Materialized views or summary tables require named queries, refresh rules, consistency windows, and reconciliation.
- PostgreSQL types, indexes, partial indexes, exclusion constraints, enum/domain choices, timestamps, tenant strategy, and deletion actions are intentionally deferred until the accepted migration is available.
- Sensitive fields, recording storage references, and audit events require a data-classification and threat-model decision before physical implementation.
- Alembic must evolve from the authoritative `001_initial`; this report does not authorize writing a replacement initial migration.

## 14. Review checklist outcome

| Check | Outcome |
| --- | --- |
| Scope, actors, glossary, rules, assumptions, and unknowns are explicit | PASS |
| Every diagram declares its logical/software viewpoint | PASS |
| Important M:N relationships use associative entities | PASS |
| Cardinality is readable in both directions | PASS with open questions recorded |
| Cross-row, authorization, temporal, privacy, and concurrency rules name an enforcement layer | PASS at proposal level |
| UML dependencies follow module responsibility rather than table access | PASS |
| Sequence includes authorization, validation, idempotency, failure, and concurrency alternatives | PASS |
| State machine uses triggers, guards, and observable states | PASS |
| Exact physical table count, names, types, and frozen API shape are claimed | NOT CLAIMED — correctly blocked |
| Mermaid source was rendered by a local renderer | PASS — Mermaid CLI found and rendered all six diagrams to temporary SVG files on 2026-10-19 |


## 15. Required reconciliation when the baseline arrives

1. Import and inspect the authoritative `001_initial` and SQLAlchemy models without rewriting them.
2. Map every physical table to the concepts and relationship facts in this report.
3. Record differences as: naming difference, intentional physical optimization, missing requirement, or proposal error.
4. Verify the exact table count and constraints through an empty PostgreSQL 16 migration run.
5. Replace inferred attributes/cardinalities in this report with evidence-backed values.
6. Add executable contract tests for `GET /content/lessons/{id}` and update component/sequence descriptions.
7. Name the human primary owner for this shared change in its issue/PR; both reviewer re-reviews are recorded as PASS.
8. Request final joint approval after the external baseline is recovered or explicitly preserve this document as a non-authoritative proposal.

