import { z } from "zod";

// Zod speeds itself up with generated code, which our Content-Security-Policy
// forbids. This must run before any schema is made, so main.tsx imports it first.
z.config({ jitless: true });
