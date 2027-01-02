export type Place = { latitude: number; longitude: number; accuracy: number };

/** Where the phone is now. Fails with a sentence that says what to do. */
export async function currentPlace(): Promise<Place> {
  try {
    const { coords } = await currentPosition();
    const { latitude, longitude, accuracy } = coords;
    return { latitude, longitude, accuracy };
  } catch (error) {
    throw new Error(explain(error as GeolocationPositionError), { cause: error });
  }
}

function currentPosition(): Promise<GeolocationPosition> {
  return new Promise((resolve, reject) =>
    navigator.geolocation.getCurrentPosition(resolve, reject, {
      enableHighAccuracy: true,
      timeout: 20_000,
      maximumAge: 0, // never reuse an old position
    }),
  );
}

function explain(error: GeolocationPositionError): string {
  if (error.code === error.PERMISSION_DENIED) {
    return "Location is off. Allow it for this site in your browser settings, then try again.";
  }
  return "Your phone didn't find its position. Move closer to a window and try again.";
}
