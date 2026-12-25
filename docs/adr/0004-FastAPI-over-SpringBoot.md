# 0004. FastAPI over Spring Boot

Date: 2026-12-23 · Status: Accepted

## Context
One developer, a learning project aimed at internships, lots of AI work (Claude calls, evals), strict validation needs (money, dates), and a React frontend that benefits from an exact API contract.

## Options
1. Java with Spring Boot.
2. TypeScript with Node.js (Express or NestJS).
3. Python with FastAPI.

## Decision
FastAPI: Pydantic validates every request, OpenAPI docs and TypeScript types are generated for free, the Python AI ecosystem and Claude SDK are first-class, and it’s fast to write.

## Consequences
+ Quick to build, typed with mypy, automatic /docs.
+ Python is slower per request than Java or Go (fine at our scale; the scaling week proves it).
+ Spring Boot is more common at large enterprises, so some interviewers will ask why not Java; this ADR is your answer.
+ Two languages in one repo instead of one with Node.