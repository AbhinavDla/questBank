## Entity-relationship diagram (ERD)
 
Every v1 table with its types, keys and constraints. Postgres types: `uuid` keys made by the app, `text` for strings, `int` cents (a single pledge can't approach the 2.1 billion cent limit), `date` for a calendar day in the user's timezone, `timestamptz` for instants, `jsonb` for helper payloads. GitHub renders this diagram automatically.
 
```mermaid
erDiagram
    users ||--o{ sessions : "logs in with"
    users ||--o{ ledger_accounts : owns
    users ||--o{ ledger_transactions : "has history of"
    ledger_transactions ||--|{ ledger_entries : contains
    ledger_accounts ||--o{ ledger_entries : "changed by"
    users ||--o{ pledges : makes
    pledges ||--o| pledges : "rolls over into"
    pledges ||--|{ pledge_quests : covers
    quests ||--o{ pledge_quests : "is covered by"
    users ||--o{ quests : creates
    quests ||--o{ quest_occurrences : "happens as"
    pledges ||--o{ quest_occurrences : "puts a share on"
    quest_occurrences ||--o| makeups : "missed, creates"
    quest_occurrences ||--o{ makeups : "absorbs"
    users ||--o{ screen_time_days : "gets a limit on"
    users ||--o{ freeze_days : declares
    quests ||--o{ calibrations : "is calibrated by"
    quest_occurrences ||--o{ verification_challenges : "asks for"
    quest_occurrences ||--o{ verifications : "is checked by"
    verification_challenges ||--o| verifications : "is used by"
    verifications ||--o| appeals : "can be appealed"
    users ||--o{ workouts : logs
    quest_occurrences ||--o| workouts : "records"
    workouts ||--o{ workout_sets : contains
    exercises ||--o{ workout_sets : "is done in"
    users ||--o{ exercises : "adds custom"
    users ||--o{ applications : logs
    quest_occurrences ||--o{ applications : "counts"
    quest_occurrences ||--o{ helper_suggestions : caches
    users ||--o{ saved_recipes : saves
    users ||--o{ groups : owns
    groups ||--|{ memberships : has
    users ||--o{ memberships : joins
    memberships ||--o{ feed_entries : "shows up in"
    users ||--o{ account_tokens : "gets links"
    users ||--o| google_accounts : "signs in with"
    users ||--o{ push_devices : "is reminded on"
    users ||--o{ reminders : "was reminded"
    users ||--o{ workout_templates : saves
    users ||--o{ shopping_items : "has to buy"
    quest_occurrences ||--o| timer_runs : "is timed by"
 
    users {
        uuid id PK
        text email UK "stored lowercased"
        text password_hash "argon2id, never the password. Empty: only Google"
        timestamptz email_verified_at "nullable"
        time remind_at "default 20:00"
        text density "comfortable or compact"
        text display_name "NOT NULL, 1 to 40 chars"
        text avatar_key "nullable: the name of the photo in the private bucket"
        text timezone "NOT NULL, IANA name like America/Los_Angeles"
        text units "kg or lb"
        smallint week_start "1 is Monday, 7 is Sunday"
        bool money_stake_enabled "default true"
        bool hardcore_mode "default false"
        date practice_week_ends_on
        text_array equipment "barbell, dumbbells, machines, cables, bodyweight"
        text_array diet_prefs "vegetarian, vegan, halal, ..."
        text theme_preset
        text theme_mode
        timestamptz created_at
    }
    sessions {
        uuid id PK "the cookie holds a random token; this stores its hash"
        uuid user_id FK
        text token_hash UK
        timestamptz expires_at "sliding 30 days"
        timestamptz created_at
    }
    ledger_accounts {
        uuid id PK
        uuid user_id FK "null only for the shared external account"
        text kind "external, wallet, locked, at_risk, earned_back, forfeited, rollover_pending"
        uuid pledge_id FK "nullable; locked, at_risk, earned_back, forfeited are per pledge"
    }
    ledger_transactions {
        uuid id PK
        uuid user_id FK
        text kind "deposit, lock, release, hold, refund, forfeit, rollover, unlock_fee, close"
        text idempotency_key UK "stops double payouts"
        text description "Practice guitar, Wed Jan 7: earned back"
        uuid occurrence_id FK "nullable: which occurrence caused it"
        timestamptz created_at
    }
    ledger_entries {
        uuid id PK
        uuid transaction_id FK
        uuid account_id FK
        int amount_cents "signed, never 0; entries of one transaction sum to 0; no UPDATE or DELETE (trigger)"
    }
    pledges {
        uuid id PK
        uuid user_id FK
        int money_cents "nullable (screen-time only); CHECK above 0 when set"
        bool screen_time_enabled
        int rollover_cents "default 0, CHECK at least 0"
        uuid rolled_from_pledge_id FK "nullable"
        date starts_on
        date ends_on "CHECK 7 to 60 days after starts_on"
        text policy "equal (weighted is Should)"
        text status "active, closing, completed, unlocked_early"
        timestamptz unlock_requested_at "nullable; starts the 24-hour cooldown"
        text unlock_reason
        text idempotency_key UK
        timestamptz created_at
    }
    pledge_quests {
        uuid pledge_id PK, FK
        uuid quest_id PK, FK
        smallint weight "default 1, CHECK 1 to 5"
    }
    quests {
        uuid id PK
        uuid user_id FK
        text title "NOT NULL, 1 to 80 chars"
        text task_type "gym, internships, cooking, general"
        smallint_array days_of_week "1 is Monday; CHECK not empty and each 1 to 7"
        text verification_method "photo, leetcode, application_log, meal_photo, timer, honor"
        smallint target_count "nullable: applications per day, for example"
        smallint position "your order on Today"
        timestamptz archived_at "nullable; archived quests keep their history"
        timestamptz created_at
    }
    quest_occurrences {
        uuid id PK
        uuid quest_id FK
        uuid pledge_id FK "nullable: no pledge means no money on it"
        date local_date "UNIQUE with quest_id"
        text status "pending, completed, missed, excused, frozen"
        int share_cents "nullable; CHECK at least 0"
        text focus_note "nullable, like Chest + Back"
        text completed_via "nullable: verification, honor, auto_target, makeup_merge"
        timestamptz completed_at
    }
    makeups {
        uuid id PK
        uuid missed_occurrence_id FK, UK "a miss makes at most one makeup"
        date due_date "the next day"
        uuid merged_into_occurrence_id FK "nullable: tomorrow's occurrence of the same quest"
        jsonb merged_payload "from the helper's merge_makeup, like extra muscle groups"
        text status "pending, done, failed, forgiven"
        timestamptz resolved_at
    }
    screen_time_days {
        uuid id PK
        uuid user_id FK
        date local_date "UNIQUE with user_id"
        smallint completion_pct "of the day before"
        smallint limit_minutes "nullable means unlimited; 60, 30 or 15"
        timestamptz set_confirmed_at "I set it"
        timestamptz lifted_at
    }
    freeze_days {
        uuid id PK
        uuid user_id FK
        date local_date "UNIQUE with user_id"
        timestamptz declared_at "service checks it is before local_date starts"
    }
    calibrations {
        uuid id PK
        uuid quest_id FK
        text photo_key "S3 key of the reference photo"
        numeric lat "numeric 9,6"
        numeric lng "numeric 9,6"
        int radius_m "default 150"
        timestamptz active_from "recalibration waits 24 hours"
    }
    verification_challenges {
        uuid id PK
        uuid occurrence_id FK
        text code "4 characters, shown on screen"
        text instruction "like hold up 3 fingers"
        timestamptz expires_at "issued plus 2 minutes"
        timestamptz used_at "nullable; one use only"
    }
    verifications {
        uuid id PK
        uuid occurrence_id FK
        uuid challenge_id FK "nullable, UNIQUE"
        text method "same values as quests.verification_method"
        text status "checking, accepted, rejected, pending_review"
        jsonb checks "each check with passed and reason"
        text photo_key "nullable; deleted after 30 days"
        numeric lat
        numeric lng
        numeric ai_score "nullable"
        timestamptz created_at
    }
    appeals {
        uuid id PK
        uuid verification_id FK, UK
        timestamptz created_at
    }
    exercises {
        uuid id PK
        text name "UNIQUE with owner_id"
        text muscle "chest, back, shoulders, arms, legs, core"
        text equipment
        smallint rank "1 is a muscle's main lift"
        text_array cues "3 form cues"
        text youtube_id "nullable"
        uuid owner_id FK "nullable; set for your own exercises"
    }
    workouts {
        uuid id PK
        uuid user_id FK
        uuid occurrence_id FK, UK
        date done_on
        text_array muscles "the split, like chest and back"
        uuid_array exercise_ids "the plan, in order"
    }
    workout_sets {
        uuid id PK
        uuid workout_id FK
        uuid exercise_id FK
        numeric weight_kg "CHECK at least 0; shown in the user's units"
        smallint reps "CHECK 1 to 100"
        timestamptz created_at
    }
    applications {
        uuid id PK
        uuid user_id FK
        uuid occurrence_id FK
        text company
        text role
        text url "cleaned. UNIQUE with user_id and applied_on, for lines that aren't deleted"
        date applied_on
        text status "applied, interview, offer, rejected"
        bool resume_tailored
        bool referral_asked
        date follow_up_on "nullable"
        timestamptz created_at
        timestamptz deleted_at "soft delete: no clawback, but recorded"
    }
    helper_suggestions {
        uuid id PK
        uuid occurrence_id FK
        text kind "recipes or plan"
        text input_hash "what was asked, as SHA-256"
        jsonb payload "the answer, with the ticks of a plan"
        timestamptz created_at "newest first. Old answers stay"
    }
    saved_recipes {
        uuid id PK
        uuid user_id FK
        text title "UNIQUE with user_id"
        jsonb recipe
    }
    account_tokens {
        uuid id PK
        uuid user_id FK
        text kind "reset_password or change_email"
        text token_hash UK "the link holds the token, we hold its hash"
        text new_email "nullable"
        timestamptz expires_at
    }
    google_accounts {
        uuid user_id PK, FK
        text subject UK "Google's own ID. An address can change, this can't"
        text email "only to show it"
        text calendar_token "nullable, encrypted"
    }
    push_devices {
        uuid id PK
        uuid user_id FK
        text endpoint UK "where the browser's maker takes our message"
        text p256dh "the device's public key"
        text auth
    }
    reminders {
        uuid user_id PK, FK
        date local_date PK
        text kind PK "morning or evening. A second one is impossible"
    }
    timer_runs {
        uuid occurrence_id PK, FK
        timestamptz seen_at "the last time the phone said it's still there"
        int counted_seconds "by our clock"
        jsonb photo_moments "the seconds at which we ask for a photo"
        int photos_taken
        timestamptz photo_due_at "nullable"
    }
    workout_templates {
        uuid id PK
        uuid user_id FK
        text name "UNIQUE with user_id"
        text_array muscles
        uuid_array exercise_ids
    }
    shopping_items {
        uuid id PK
        uuid user_id FK
        text item "UNIQUE with user_id"
        bool bought
    }
    groups {
        uuid id PK
        text name
        uuid owner_id FK
        text invite_code UK
        timestamptz created_at
    }
    memberships {
        uuid group_id PK, FK
        uuid user_id PK, FK
        bool share_completion "default false"
        bool share_titles "default false"
        bool share_lifts "default false"
        timestamptz joined_at
    }
    feed_entries {
        uuid group_id PK, FK
        uuid user_id PK, FK
        date local_date PK
        int done
        int due
    }
```
 
The owner of a group is a column on `groups`, so there is exactly one. The job queue tables (`jobs`) come on Jan 12. Job sources are a short list in the code, and calendar links are never stored, so neither has a table.