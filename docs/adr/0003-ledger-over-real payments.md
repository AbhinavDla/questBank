# 0003. Pledge ledger over real payments

Date: 2026-12-23 · Status: Accepted

## Context
QuestBank needs a real-feeling stake, but holding or moving users’ money makes you a regulated business (money transmitter licences, KYC, PCI rules for cards). One student developer can’t take that on, and a bug would lose real money.

## Options
1. Real payments with Stripe (charge on lock, refund on completion).
2. A bank-linked view with Plaid.
3. An internal double-entry ledger of money the user has set aside themselves, with no real transfers.

## Decision
Option 3, with the UI saying plainly that QuestBank doesn’t hold money and suggesting a savings account.

## Consequences
+ No legal or financial risk, and the ledger is still real, testable fintech engineering.
+ A later Stripe test-mode integration can reuse the same ledger.
+ The stake is weaker: users can ignore a number in an app.
+ You must make the “not real money” message impossible to miss (the roadmap’s legal risk).