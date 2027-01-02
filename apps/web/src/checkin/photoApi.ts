import { api } from "../api/client";
import type { Place } from "../camera/position";
import type { components, paths } from "../api/schema";

export type Challenge = components["schemas"]["ChallengeOut"];
export type Verification = components["schemas"]["VerificationOut"];

type FormOf<Path extends keyof paths> = paths[Path] extends {
  post: { requestBody: { content: { "multipart/form-data": infer Body } } };
}
  ? Body
  : never;

/** Photos go as a form, because JSON can't hold bytes. */
function asForm(photo: Blob, place?: Place, rest: Record<string, string> = {}) {
  const form = new FormData();
  form.set("photo", photo, "photo.jpg");
  if (place) {
    form.set("latitude", String(place.latitude));
    form.set("longitude", String(place.longitude));
    form.set("accuracy", String(place.accuracy));
  }
  for (const [name, value] of Object.entries(rest)) form.set(name, value);
  return form as unknown;
}

export async function getCalibration(questId: string) {
  const params = { path: { quest_id: questId } };
  return (await api.GET("/quests/{quest_id}/calibration", { params })).data!;
}

export async function calibrate(questId: string, photo: Blob, place: Place) {
  const params = { path: { quest_id: questId } };
  const body = asForm(photo, place) as FormOf<"/quests/{quest_id}/calibration">;
  return (await api.POST("/quests/{quest_id}/calibration", { params, body })).data!;
}

export async function getCode(occurrenceId: string) {
  const body = { occurrence_id: occurrenceId };
  return (await api.POST("/verifications/challenges", { body })).data!;
}

export async function sendPhoto(challenge: Challenge, photo: Blob, place?: Place) {
  const rest = { challenge_id: challenge.id, code: challenge.code };
  const body = asForm(photo, place, rest) as FormOf<"/verifications">;
  return (await api.POST("/verifications", { body })).data!;
}

export async function getAttempts(occurrenceId: string) {
  const params = { path: { occurrence_id: occurrenceId } };
  return (await api.GET("/occurrences/{occurrence_id}/verifications", { params })).data!;
}

export async function sendTimerPhoto(occurrenceId: string, photo: Blob) {
  const params = { path: { occurrence_id: occurrenceId } };
  const body = asForm(photo) as FormOf<"/occurrences/{occurrence_id}/timer/photo">;
  const { data } = await api.POST("/occurrences/{occurrence_id}/timer/photo", {
    params,
    body,
  });
  return data!;
}
