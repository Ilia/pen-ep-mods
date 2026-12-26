// Give only the trial's child emulator workers the 12-entry fixture.
// The pinned lab and its sources stay unchanged; restore the parent's env.
export async function withFnFixture(enabled, run) {
  const previous = process.env.NODE_OPTIONS;
  try {
    if (enabled) {
      const fixture = new URL('./fnar-fixture.mjs', import.meta.url);
      process.env.NODE_OPTIONS = `${previous ?? ''} --import=${fixture.href}`;
    }
    return await run();
  } finally {
    if (previous === undefined) delete process.env.NODE_OPTIONS;
    else process.env.NODE_OPTIONS = previous;
  }
}
