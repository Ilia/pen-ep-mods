// The updater can print WRITE_OK before the lab stops. A later fault
// invalidates the run even when every block already matches the file.
export function checkBootRun(e, result) {
  if (result.why !== 'labtime') throw new Error(`E085 stopped early: ${JSON.stringify(result)}`);
  const cores = e.m.cores;
  const cpu1 = cores.state();
  const failure = cores.problem();
  if (failure) throw failure;
  if (cpu1.parked) throw new Error(`E085 CPU 1 parked: ${cpu1.parked}`);
  if (e.denied.length) throw new Error(`E085 refused MMIO: ${JSON.stringify(e.denied[0])}`);
}
