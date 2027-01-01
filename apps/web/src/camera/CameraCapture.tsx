import { useEffect, useRef, useState } from "react";

const MAX_SIDE = 1280;

type Props = { onPhoto: (photo: Blob) => void; busy?: boolean };

/** The live camera, and no way to pick an old picture. */
export function CameraCapture({ onPhoto, busy = false }: Props) {
  const video = useRef<HTMLVideoElement>(null);
  const [problem, setProblem] = useState<string | null>(null);

  useEffect(() => {
    let stream: MediaStream | null = null;
    let left = false;

    navigator.mediaDevices
      .getUserMedia({ video: { facingMode: { ideal: "environment" } } })
      .then((s) => {
        if (left) return stop(s); // the user navigated away while we waited
        stream = s;
        if (video.current) video.current.srcObject = s;
      })
      .catch((error: DOMException) => setProblem(explain(error.name)));

    return () => {
      left = true;
      if (stream) stop(stream); // or the camera light stays on
    };
  }, []);

  function capture() {
    const source = video.current;
    if (!source || source.videoWidth === 0) return;
    const scale = Math.min(
      1,
      MAX_SIDE / Math.max(source.videoWidth, source.videoHeight),
    );
    const canvas = document.createElement("canvas");
    canvas.width = source.videoWidth * scale;
    canvas.height = source.videoHeight * scale;
    canvas.getContext("2d")!.drawImage(source, 0, 0, canvas.width, canvas.height);
    canvas.toBlob((blob) => blob && onPhoto(blob), "image/jpeg", 0.85);
  }

  if (problem) return <p role="alert">{problem}</p>;
  return (
    <div className="grid gap-3">
      {/* playsInline: without it iPhones open the video full screen */}
      <video
        ref={video}
        autoPlay
        muted
        playsInline
        aria-label="Live camera"
        className="bg-line aspect-[3/4] max-h-[45dvh] w-full rounded-xl object-cover"
      />
      <button onClick={capture} disabled={busy}>
        {busy ? "Sending…" : "Take photo"}
      </button>
    </div>
  );
}

const stop = (stream: MediaStream) => stream.getTracks().forEach((t) => t.stop());

function explain(name: string): string {
  if (name === "NotAllowedError") {
    return "Camera access is off. Allow it in your browser settings, then reload.";
  }
  if (name === "NotFoundError") return "This device has no camera.";
  return "The camera didn't start. Close other apps using it and try again.";
}
