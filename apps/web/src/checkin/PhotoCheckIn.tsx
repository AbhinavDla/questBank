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
} from "./photoApi";
import { useCheckIn } from "./useCheckIn";
import { useNow } from "./useNow";

type Props = { questId: string; occurrenceId: string };

export function PhotoCheckIn({ questId, occurrenceId }: Props) {
  const calibration = useQuery({
    queryKey: ["calibration", questId],
    queryFn: () => getCalibration(questId),
  });
  const code = useMutation({ mutationFn: () => getCode(occurrenceId) });

  if (calibration.isError) return <p role="alert">{calibration.error.message}</p>;
  if (!calibration.data) return <p role="status">Loading…</p>;
  if (!calibration.data.calibrated_at) return <Calibrate questId={questId} />;
  if (code.data) {
    return (
      <WithCode
        key={code.data.id}
        challenge={code.data}
        onAgain={() => code.mutate()}
      />
    );
  }
  return (
    <div className="grid gap-3">
      <p>
        Be at your place, with paper and a pen. You get a code to write down, and two
        minutes for the photo.
      </p>
      {code.isError && <p role="alert">{code.error.message}</p>}
      <button onClick={() => code.mutate()} disabled={code.isPending}>
        Get my code
      </button>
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
        First, once: go to your place and take a photo of something that never moves,
        like the entrance. We save the photo and the position, and compare later photos
        with them.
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

function WithCode({ challenge, onAgain }: { challenge: Challenge; onAgain: () => void }) {
  // Both run once, when the code appears. GPS can take ten seconds, so it starts
  // now. And we count from our own start: a phone's clock may be wrong.
  const [place] = useState(() => {
    const promise = currentPlace();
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

  if (send.data?.status === "rejected" || send.isError) {
    return (
      <div className="grid gap-3">
        <p role="alert">{send.error?.message ?? send.data?.reasons.join(". ")}</p>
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
