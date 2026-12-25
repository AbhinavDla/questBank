## Sequence: locking a pledge (PL-2)

This diagram follows one request, POST /pledges, from the PWA to a saved pledge. Time runs top to bottom. The router only handles HTTP, the PledgeService holds the rules, the repositories are the only code that touches the database, and the Ledger builds the money movement. The request carries an Idempotency-Key. If that key was already used, the service returns the original pledge with the same 201 response, so a double tap or a retried request can't lock money twice. A new request runs inside one database transaction. The service checks that the user has no active pledge and has enough in their wallet. It finds the scheduled days for the chosen quests and asks the PayoutPolicy to split the pledge into one share per day. Then the Ledger moves the money from wallet to locked, and everything is saved together. Example: $60.00 over 6 gym days gives 6 shares of $10.00, plus one transaction with wallet -6000 and locked +6000. If any step fails, nothing is saved.

```mermaid
    sequenceDiagram
    participant App as React PWA
    participant R as Router
    participant S as VerificationService
    participant F as VerifierFactory
    participant V as PhotoVerifier
    participant L as LedgerService
    App->>R: POST /verifications (photo, code, GPS)
    R->>S: submit(user, data)
    S->>F: for_type("photo")
    F-->>S: PhotoVerifier
    S->>V: verify(occurrence, evidence)
    V-->>S: passed
    S->>L: QuestCompleted event releases this day's share
    S-->>R: result
    R-->>App: 200 completed
```

## Sequence: completing a check-in (VE-2)

This diagram follows a verified check-in from the moment the user opens the camera. The PWA first asks for a challenge code that expires in 2 minutes, and the photo must show it, so an old photo can't be reused. The photo is uploaded to S3 with a presigned URL, then the PWA submits the check-in with the photo's key. The VerifierFactory picks the verifier for the task's type, here the PhotoVerifier. That verifier checks the code, the photo and the time window, and returns a result. If the result is accepted, one database transaction marks the occurrence completed and asks the Ledger to release that day's share (locked -1000, earned_back +1000). The transaction's idempotency key is release:<occurrence_id>, so a duplicate submit changes nothing. If the result is rejected, the occurrence stays pending and the user sees why.

```mermaid
    sequenceDiagram
    participant App as React PWA
    participant R as Router
    participant S as PledgeService
    participant PR as PledgeRepository
    participant QR as QuestRepository
    participant P as EqualSplit (PayoutPolicy)
    participant L as Ledger
    App->>R: POST /pledges (money_cents, dates, quest_ids, Idempotency-Key)
    R->>S: lock(user, request, key)
    S->>PR: find_by_idempotency_key(key)
    alt key already used
        PR-->>S: existing pledge
        S-->>R: existing pledge
        R-->>App: 201 (same body as before)
    else new request
        Note over S,PR: begin database transaction
        S->>PR: active_pledge_for(user)
        PR-->>S: none
        S->>PR: wallet_balance(user)
        PR-->>S: Money(10000)
        S->>QR: scheduled_days(quest_ids, starts_on, ends_on)
        QR-->>S: 6 dates
        S->>P: shares(Money(6000), 6 occurrences)
        P-->>S: 6 x Money(1000)
        S->>L: lock(pledge)
        L-->>S: LedgerTransaction (wallet -6000, locked +6000)
        S->>PR: save pledge, pledge_quests, occurrences, transaction
        Note over S,PR: commit
        S-->>R: pledge
        R-->>App: 201 Created
    end
```