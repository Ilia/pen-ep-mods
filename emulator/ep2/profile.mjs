// #174: the block identity the ported E-P1 lab asks for (its blockProfile). An E070 image is '1.3' when its decoded blocks
// 0 and 1 are stock or were registered by the caller as the exact candidate it checks; anything else is refused.
import { createHash } from 'node:crypto';

export const STOCK = {
  code: 'f5f0512c3e50ca6b16fd49ffadeadf14eed4971a97c7a56ceca3d2e722b738f5',
  text: '5780dca61a76cdfff19b1e84af288c70d08e10a2c0c7dd7ea5d43d9e014bd638',
};
const sha256 = (b) => createHash('sha256').update(b).digest('hex');
const candidates = new WeakMap();

export function register(blocks) { candidates.set(blocks, { code: sha256(blocks[0]), text: sha256(blocks[1]) }); }

export function blockProfile(blocks) {
  if (!(blocks?.[0] instanceof Uint8Array && blocks[1] instanceof Uint8Array)) return;
  const code = sha256(blocks[0]), text = sha256(blocks[1]);
  const known = candidates.get(blocks) ?? STOCK;
  return known.code === code && known.text === text ? '1.3' : undefined;
}
