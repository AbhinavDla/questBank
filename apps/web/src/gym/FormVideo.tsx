import { useState } from "react";

/** Written cues, and a video when we have one. YouTube loads only after a tap. */
export function FormVideo(props: {
  name: string;
  youtubeId: string | null;
  cues: string[];
}) {
  const [playing, setPlaying] = useState(false);
  const { name, youtubeId, cues } = props;
  return (
    <details>
      <summary className="text-muted min-h-11 content-center text-sm">
        How to do it
      </summary>
      {cues.length > 0 && (
        <ul className="list-disc pl-5">
          {cues.map((cue) => (
            <li key={cue}>{cue}</li>
          ))}
        </ul>
      )}
      {youtubeId && !playing && (
        <button className="quiet mt-2 w-full p-2" onClick={() => setPlaying(true)}>
          <img
            src={`https://i.ytimg.com/vi/${youtubeId}/hqdefault.jpg`}
            alt=""
            width={480}
            height={360}
            loading="lazy"
            className="aspect-video h-auto w-full object-cover"
          />
          Play the {name} video
        </button>
      )}
      {youtubeId && playing && (
        <iframe
          className="mt-2 aspect-video w-full"
          title={`${name} video`}
          src={`https://www.youtube-nocookie.com/embed/${youtubeId}?autoplay=1&playsinline=1`}
          allow="autoplay; encrypted-media; picture-in-picture"
          referrerPolicy="strict-origin-when-cross-origin"
          allowFullScreen
        />
      )}
      {cues.length === 0 && !youtubeId && (
        <p className="text-muted text-sm">This is your own exercise, without notes.</p>
      )}
    </details>
  );
}
