# 0001. Use a modular monolith

Date: 2026-12-23 · Status: Accepted

## Context
One developer, about 126 hours. Ledger, quests, verification, fitness and groups share users and data, and the ledger and quests need database transactions together.

## Options
1. Microservices: one service per feature.
2. Modular monolith: one app, one folder per feature, with clear boundaries.
3. Backend-as-a-service (Supabase or Firebase) with logic in the frontend.

## Decision
Option 2. Modules talk through service interfaces and events, never by reading each other's tables.

## Consequences
+ One deploy, one database, real transactions, simple local setup.
+ Clean boundaries mean a module could be split out later.
- One bad deploy takes everything down.
- I have to enforce the boundaries myself in review.