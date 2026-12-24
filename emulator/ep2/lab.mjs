// #176: the E-P2 (E070 1.3) in om-emu's boot lab: the image's own code from its reset vector on both cores, through the kernels,
// the user start and the application to live polling. The body is emulator/ep2/e070.mjs (generated from om-emu's E-PM2 body by
// gen_e070.py) with the E-P1 SoC's device blocks (e070dev.mjs); om-emu itself is not changed, the model E070 is registered here.
export const BASE = 0x6F181420, ROM_LEN = 0x51FFC0;
export const STOCK_SHA = 'f5f0512c3e50ca6b16fd49ffadeadf14eed4971a97c7a56ceca3d2e722b738f5';
// the clock every check starts with (S-RTC): 2026-01-01 00:00 UTC; without one the camera asks for the date
export const RTC = 1767225600;
const OM = new URL('../../third_party/om-emu/emu/', import.meta.url);

// The E070 board on om-emu's E101 entry (E118 family), each fact read on the E070 bytes:
//   intc   banks 0x9A400000 / 0x9A600000 picked by the CPU number (irq_register 0x6F190C75, cmp 108); presented +0x200 + 4 level
//          (0x6F190960..); the kick +0x310 (0x6F1A1989), its acknowledge +0x314 (0x6F1906C9 / 0x6F190765), raised as IRQ 107 of the
//          other core (level register +0x1ac, 0x6F1906B1 / 0x6F19074D)
//          the word +0x400 a core clears before it halts (0x6F190799, then 8 -> 0x8040)
//   timer  om-emu's unit (0x98900000) is parked: E070's is 0x99200000 (e070dev.mjs), on IRQs 65..69
export function registerModel(MODELS, FACTS, PORTS) {
  const board = structuredClone(MODELS.E101.board);
  Object.assign(board.intc, { banks: [0x9A400000, 0x9A600000], irqs: 108, irq_ipi: 106, presented: 0x200, kick: 0x310, off: 0x400 });
  board.timer = { ...board.timer, irq_base: 72 };
  board.dram_size = 256 << 20;
  MODELS.E070 = { ...MODELS.E101, name: 'E-P2', bin: 'OLY_E_070_1302_0000_0000.BIN', image_base: BASE, rom_len: ROM_LEN, rom_sha256: STOCK_SHA, board };
  FACTS.E070 = structuredClone(FACTS.E101);
  FACTS.E070.board.vector_page = 0x6F190000;
  PORTS.E070 = {};
}

export async function openBody(binFile, options = {}, patch = null) {
  const { MODELS } = await import(new URL('src/fw/models.mjs', OM).href);
  const { FACTS, PORTS } = await import(new URL('src/fw/ports.mjs', OM).href);
  registerModel(MODELS, FACTS, PORTS);
  process.env.OM_EMU_MODEL = 'E070';
  const host = await import(new URL('host/boot.mjs', OM).href);
  const { createE070, tasks } = await import('./e070.mjs');
  const cpu = await import(new URL('src/core/cpu.mjs', OM).href);
  const fw = host.readBin(binFile, 'E070');
  if (patch) patch(fw.rom);
  const e = createE070({ rom: fw.rom, blocks: fw.blocks, takeFake: [], apiFake: [], cam: true, ...options });
  return { e, fw, cpu, tasks };
}

// a FAT16 card image (om-emu's card model, S-CARD) for createE070's card option: src is a host folder or om-emu's tree
// {entries: [{name, data} | {name, dir: tree}]}
export async function cardImage(src) {
  const { buildFat16 } = await import(new URL('src/boot/e101card.mjs', OM).href);
  const { folderTree } = await import(new URL('host/boot.mjs', OM).href);
  return buildFat16(typeof src === 'string' ? folderTree(src) : src).img;
}
