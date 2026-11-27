/**
 * Isomorphic CBOR decoder matching Auctionator's LibCBOR-1.0 (RFC 7049).
 * Works identically in Node.js and the browser on raw Uint8Array bytes.
 */

const textDecoder = new TextDecoder("utf-8", { fatal: false });

export function decodeCBOR(bytes: Uint8Array): unknown {
  let pos = 0;

  function readByte(): number {
    if (pos >= bytes.length) {
      throw new Error(`CBOR unexpected EOF at byte ${pos}`);
    }
    return bytes[pos++];
  }

  function readLength(mintyp: number): number {
    if (mintyp < 24) return mintyp;
    if (mintyp === 24) return readByte();
    if (mintyp === 25) {
      const b1 = readByte();
      const b2 = readByte();
      return (b1 << 8) | b2;
    }
    if (mintyp === 26) {
      const b1 = readByte();
      const b2 = readByte();
      const b3 = readByte();
      const b4 = readByte();
      return b1 * 16777216 + ((b2 << 16) | (b3 << 8) | b4);
    }
    if (mintyp === 27) {
      let val = 0;
      for (let i = 0; i < 8; i++) {
        val = val * 256 + readByte();
      }
      return val;
    }
    throw new Error(`CBOR invalid length mintyp=${mintyp} at pos=${pos}`);
  }

  function readHalfFloat(): number {
    const b1 = readByte();
    const b2 = readByte();
    const sign = b1 < 128 ? 1 : -1;
    const exp = (b1 >> 2) & 0x1f;
    const frac = ((b1 & 0x03) << 8) | b2;
    if (exp === 0) return sign * Math.pow(2, -24) * frac;
    if (exp !== 31) return sign * Math.pow(2, exp - 25) * (frac + 1024);
    return frac === 0 ? sign * Infinity : NaN;
  }

  function readFloat32(): number {
    const view = new DataView(bytes.buffer, bytes.byteOffset + pos, 4);
    pos += 4;
    return view.getFloat32(0, false);
  }

  function readFloat64(): number {
    const view = new DataView(bytes.buffer, bytes.byteOffset + pos, 8);
    pos += 8;
    return view.getFloat64(0, false);
  }

  function readString(mintyp: number): string {
    if (mintyp === 31) {
      const chunks: string[] = [];
      while (pos < bytes.length && bytes[pos] !== 0xff) {
        chunks.push(String(readObject()));
      }
      if (pos < bytes.length && bytes[pos] === 0xff) pos++;
      return chunks.join("");
    }
    const len = readLength(mintyp);
    const slice = bytes.subarray(pos, pos + len);
    pos += len;
    return textDecoder.decode(slice);
  }

  function readArray(mintyp: number): unknown[] {
    const arr: unknown[] = [];
    if (mintyp === 31) {
      while (pos < bytes.length && bytes[pos] !== 0xff) {
        arr.push(readObject());
      }
      if (pos < bytes.length && bytes[pos] === 0xff) pos++;
      return arr;
    }
    const len = readLength(mintyp);
    for (let i = 0; i < len; i++) {
      arr.push(readObject());
    }
    return arr;
  }

  function readMap(mintyp: number): Record<string, unknown> {
    const map: Record<string, unknown> = {};
    if (mintyp === 31) {
      while (pos < bytes.length && bytes[pos] !== 0xff) {
        const k = String(readObject());
        map[k] = readObject();
      }
      if (pos < bytes.length && bytes[pos] === 0xff) pos++;
      return map;
    }
    const len = readLength(mintyp);
    for (let i = 0; i < len; i++) {
      const k = String(readObject());
      map[k] = readObject();
    }
    return map;
  }

  function readSimple(mintyp: number): unknown {
    if (mintyp === 20) return false;
    if (mintyp === 21) return true;
    if (mintyp === 22 || mintyp === 23) return null;
    if (mintyp === 24) {
      readByte();
      return null;
    }
    if (mintyp === 25) return readHalfFloat();
    if (mintyp === 26) return readFloat32();
    if (mintyp === 27) return readFloat64();
    return null;
  }

  function readObject(): unknown {
    const byte = readByte();
    const typ = byte >> 5;
    const mintyp = byte & 0x1f;
    switch (typ) {
      case 0:
        return readLength(mintyp);
      case 1:
        return -1 - readLength(mintyp);
      case 2:
      case 3:
        return readString(mintyp);
      case 4:
        return readArray(mintyp);
      case 5:
        return readMap(mintyp);
      case 6: {
        readLength(mintyp); // semantic tag
        return readObject();
      }
      case 7:
        return readSimple(mintyp);
      default:
        throw new Error(`CBOR unknown major type ${typ}`);
    }
  }

  return readObject();
}
