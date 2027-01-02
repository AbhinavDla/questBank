import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { CameraCapture } from "../camera/CameraCapture";
import { currentPlace } from "../camera/position";
import {
  calibrate,
  getCalibration,
  getCode,
  sendPhoto,
  type Challenge,
  type Verification,
} from "./photoApi";
import { isOpen, useAttempts } from "./useAttempts";
import { useCheckIn } from "./useCheckIn";
import { useNow } from "./useNow";

type Props = { questId: string; occurrenceId: string; meal?: boolean };

/** A photo of your place, or of your meal. A meal can be cooked anywhere. */
export function PhotoCheckIn({ questId, occurrenceId, meal = false }: Props) {
  const calibration = useQuery({
    queryKey: ["calibration", questId],
    queryFn: () => getCalibration(questId),
    enabled: !meal,
  });
  const code = useMutation({ mutationFn: () => getCode(occurrenceId) });
  const attempts = useAttempts(occurrenceId);
  const open = attempts.data?.find(isOpen);

  if (!meal) {
    if (calibration.isError) return <p role="alert">{calibration.error.message}</p>;
    if (!calibration.data) return <p role="status">Loading…</p>;
    if (!calibration.data.calibrated_at) return <Calibrate questId={questId} />;
  }
  // Read from the server, so it's still right after a reload
  if (open) return <Checking attempt={open} />;
  if (code.data) {
    return (
      <WithCode
        key={code.data.id}
        challenge={code.data}
        meal={meal}
        attempts={attempts.data ?? []}
        onAgain={() => code.mutate()}
      />
    );
  }
  return (
    <div className="grid gap-3">
      <p>
        {meal ? "Have your meal ready" : "Be at your place"}, with paper and a pen. You
        get a code to write down, and two minutes for the photo.
      </p>
      {code.isError && <p role="alert">{code.error.message}</p>}
      <button onClick={() => code.mutate()} disabled={code.isPending}>
        Get my code
      </button>
      {!meal && <Move questId={questId} waitsUntil={calibration.data?.next_from} />}
    </div>
  );
}

function Checking({ attempt }: { attempt: Verification }) {
  return (
    <div role="status">
      <p>
        {attempt.status === "checking"
          ? "Checking your photo…"
          : `${attempt.reasons.join(". ")}.`}
      </p>
      <p className="text-muted text-sm">
        You can close the app. It counts for the day you sent it.
      </p>
    </div>
  );
}

/** Once per quest: what the place looks like, and where it is. */
function Calibrate({ questId }: { questId: string }) {
  const queryClient = useQueryClient();
  const [open, setOpen] = useState(false);
  const save = useMutation({
    mutationFn: async (photo: Blob) =>
      calibrate(questId, photo, await currentPlace()),
    onSuccess: () =>
      queryClient.invalidateQueries({ queryKey: ["calibration", questId] }),
  });
  return (
    <div className="grid gap-3">
      <p>
        Once: go to your place and take a photo of something that never moves, like the
        entrance. We save the photo and the position, and compare later photos with them.
      </p>
      {save.isError && <p role="alert">{save.error.message}</p>}
      {open ? (
        <CameraCapture onPhoto={(photo) => save.mutate(photo)} busy={save.isPending} />
      ) : (
        <button onClick={() => setOpen(true)}>Open the camera</button>
      )}
    </div>
  );
}

/** A new gym, or another library. */
function Move({ questId, waitsUntil }: { questId: string; waitsUntil?: string | null }) {
  const [open, setOpen] = useState(false);
  if (waitsUntil) {
    const when = new Date(waitsUntil).toLocaleString(undefined, {
      weekday: "long",
      hour: "numeric",
      minute: "2-digit",
    });
    return (
      <p className="text-muted text-sm">
        Your new place counts from {when}. Until then, use the old one.
      </p>
    );
  }
  if (!open) {
    return (
      <button className="plain" onClick={() => setOpen(true)}>
        My place has changed
      </button>
    );
  }
  return (
    <div className="card">
      <p>The new place starts to count 24 hours from now. Until then, use the old one.</p>
      <Calibrate questId={questId} />
    </div>
  );
}

type WithCodeProps = {
  challenge: Challenge;
  meal: boolean;
  attempts: Verification[];
  onAgain: () => void;
};

function WithCode({ challenge, meal, attempts, onAgain }: WithCodeProps) {
  // Both run once, when the code appears. GPS can take ten seconds, so it starts
  // now. And we count from our own start: a phone's clock may be wrong.
  const [place] = useState(() => {
    const promise = meal ? Promise.resolve(undefined) : currentPlace();
    promise.catch(() => {}); // shown when the photo is sent
    return promise;
  });
  const [startedAt] = useState(() => Date.now());
  const now = useNow();
  const left = Math.max(
    0,
    challenge.expires_in_seconds - Math.floor((now - startedAt) / 1000),
  );
  const send = useCheckIn(async (photo: Blob) =>
    sendPhoto(challenge, photo, await place),
  );

  const answer = attempts.find((attempt) => attempt.id === send.data?.id) ?? send.data;
  if (answer?.status === "rejected" || send.isError) {
    return (
      <div className="grid gap-3">
        <p role="alert">{send.error?.message ?? answer?.reasons.join(". ")}</p>
        <button onClick={onAgain}>Try again with a new code</button>
      </div>
    );
  }
  if (send.isSuccess) return <p role="status">Done. Nice work.</p>;
  if (left === 0 && !send.isPending) {
    return (
      <div className="grid gap-3">
        <p>The code has expired.</p>
        <button onClick={onAgain}>Get a new code</button>
      </div>
    );
  }
  return (
    <div className="grid gap-3">
      <p>Write this on paper. {challenge.instruction}.</p>
      <p className="text-center text-5xl font-semibold tracking-widest">
        {challenge.code}
      </p>
      <p className="text-muted text-center text-sm">{left} seconds left</p>
      <CameraCapture onPhoto={(photo) => send.mutate(photo)} busy={send.isPending} />
    </div>
  );
}
