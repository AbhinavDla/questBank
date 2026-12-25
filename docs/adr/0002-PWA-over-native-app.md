# 0002. Build a PWA instead of native apps

Date: 2026-12-23 · Status: Accepted

## Context
One developer, about 126 hours. Users are on both iPhone and Android. Check-ins need the camera and GPS, and the app must work on a phone from Jan 1. The screen-time stake would ideally block apps, which only native apps can do.

## Options
1. Native apps: Swift for iOS and Kotlin for Android.
2. Cross-platform native: React Native or Flutter, published to both app stores.
3. A progressive web app (PWA): the React web app, installable to the home screen, with camera and GPS through browser APIs.

## Decision
Option 3. One codebase that I already know (React and TypeScript), no app-store review, and every update ships with a deploy.

## Consequences
+ One codebase for phone and laptop; same-day fixes.
+ No app-store fees or review delays.
- Can't block other apps, so the screen-time stake is honor-based in v1 (see SCR). A native companion app is v2.
- iOS limits: web push only after installing to the home screen (iOS 16.4+), and camera and GPS behave differently in Safari. Mitigation: test on my real iPhone from Jan 1.
- Less discoverable than an app-store listing.