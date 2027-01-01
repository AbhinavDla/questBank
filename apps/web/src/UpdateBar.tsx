import { useRegisterSW } from "virtual:pwa-register/react";

/** A new version waits until the user says so, never in the middle of a form. */
export function UpdateBar() {
  const { needRefresh, updateServiceWorker } = useRegisterSW();
  if (!needRefresh[0]) return null;
  return (
    <p role="status" className="card m-4 flex items-center justify-between">
      Update ready
      <button onClick={() => updateServiceWorker(true)}>Reload</button>
    </p>
  );
}
