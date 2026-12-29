// The updater can print WRITE_OK before the lab stops. A later fault
// invalidates the run even when every block already matches the file.
export function checkBootRun(e, result) {
  if (result.why !== 'labtime') throw new Error(`E085 stopped early: ${JSON.stringify(result)}`);
  const cpu1 = checkMachine(e);
  if (!cpu1.started || !(cpu1.insns > 0)) throw new Error('E085 CPU 1 did not run');
}

// A fault on the secondary core parks it. The primary can still reach
// its time limit, an idle point or the return of a firmware service.
export function checkMachine(e) {
  const cores = e.m.cores;
  const cpu1 = cores.state();
  const failure = cores.problem();
  if (failure) throw failure;
  if (cpu1.parked) throw new Error(`E085 CPU 1 parked: ${cpu1.parked}`);
  if (e.denied.length) throw new Error(`E085 refused MMIO: ${JSON.stringify(e.denied[0])}`);
  return cpu1;
}
