const ZONES = Intl.supportedValuesOf("timeZone");

export function TimeZoneSelect(props: {
  value: string;
  onChange: (zone: string) => void;
}) {
  return (
    <label>
      Time zone
      <select value={props.value} onChange={(e) => props.onChange(e.target.value)}>
        {/* A browser may not list the one that is saved, so add it */}
        {[...new Set([props.value, ...ZONES])].map((zone) => (
          <option key={zone}>{zone}</option>
        ))}
      </select>
    </label>
  );
}
