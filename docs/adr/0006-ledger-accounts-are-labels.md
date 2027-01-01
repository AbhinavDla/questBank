# 0006: Ledger accounts are labels, and a transaction names its pledge

## Status
Accepted, Jan 9, 2027. Changes the data model of Day 4.

## Context
The ERD has a `ledger_accounts` table: one row per user, kind and pledge. Every
entry would point to a row there, and the rows must exist before money can move.
Two pledges can overlap for a day: one is `closing` while the next is `active`.
So "how much is locked" has to be answerable per pledge.

## Options
1. `ledger_accounts` as designed
2. The account's name as text on each entry, and `pledge_id` on the transaction

## Decision
Option 2. Accounts hold no facts of their own: no name to edit, no settings. A
table of them would only be a list of labels to create, join and keep in step.
One movement is always about one pledge at most, so the pledge belongs on the
transaction.

## Consequences
- A balance is one query with one join: sum by user, account and, if needed, pledge.
- A misspelled account would be accepted by the database. The `Account` enum is
  the only way to write one in our code, and a test adds up every transaction.
- If accounts ever get facts of their own (a limit, a currency), we add the table
  then.
