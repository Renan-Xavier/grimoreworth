/**
 * Low-level byte-safe extractor for WoW Lua SavedVariables files.
 * Preserves raw non-UTF8 binary bytes (such as LibCBOR blobs in Auctionator.lua)
 * while accurately decoding Lua string escape sequences (\000, \n, \r, \", \\, etc.).
 */

const asciiEncoder = new TextEncoder();
const utf8Decoder = new TextDecoder("utf-8", { fatal: false });

function findBytes(haystack: Uint8Array, needle: Uint8Array, fromIndex = 0): number {
  const limit = haystack.length - needle.length;
  outer: for (let i = fromIndex; i <= limit; i++) {
    if (haystack[i] !== needle[0]) continue;
    for (let j = 1; j < needle.length; j++) {
      if (haystack[i + j] !== needle[j]) continue outer;
    }
    return i;
  }
  return -1;
}

/**
 * Unescapes a Lua double-quoted string starting right AFTER the opening `"` (at `startPos`).
 * Returns `{ bytes, endPos }` where `endPos` is the index right after the closing `"`.
 */
export function readLuaQuotedBytes(
  buf: Uint8Array,
  startPos: number
): { bytes: Uint8Array; endPos: number } {
  const out: number[] = [];
  let i = startPos;
  while (i < buf.length) {
    const b = buf[i];
    if (b === 34) {
      // Closing '"'
      return { bytes: new Uint8Array(out), endPos: i + 1 };
    }
    if (b === 92) {
      // Backslash escape '\'
      i++;
      if (i >= buf.length) break;
      const esc = buf[i];
      if (esc >= 48 && esc <= 57) {
        // Decimal escape \d, \dd, or \ddd (up to 3 ASCII digits)
        let val = esc - 48;
        i++;
        if (i < buf.length && buf[i] >= 48 && buf[i] <= 57) {
          val = val * 10 + (buf[i] - 48);
          i++;
          if (i < buf.length && buf[i] >= 48 && buf[i] <= 57) {
            val = val * 10 + (buf[i] - 48);
            i++;
          }
        }
        out.push(val & 0xff);
        continue;
      }
      switch (esc) {
        case 97: // \a
          out.push(7);
          break;
        case 98: // \b
          out.push(8);
          break;
        case 102: // \f
          out.push(12);
          break;
        case 110: // \n
          out.push(10);
          break;
        case 114: // \r
          out.push(13);
          break;
        case 116: // \t
          out.push(9);
          break;
        case 118: // \v
          out.push(11);
          break;
        case 92: // \\
          out.push(92);
          break;
        case 34: // \"
          out.push(34);
          break;
        case 39: // \'
          out.push(39);
          break;
        case 10: // \<LF>
          out.push(10);
          break;
        case 13: // \<CR> or \<CRLF>
          if (i + 1 < buf.length && buf[i + 1] === 10) i++;
          out.push(10);
          break;
        default:
          out.push(esc);
          break;
      }
      i++;
      continue;
    }
    out.push(b);
    i++;
  }
  return { bytes: new Uint8Array(out), endPos: i };
}

export interface RawRealmCBOREntry {
  realmKey: string;
  cborBytes: Uint8Array;
}

/**
 * Extracts all realm CBOR blobs from `AUCTIONATOR_PRICE_DATABASE = { ... }` inside Auctionator.lua.
 */
export function extractAuctionatorRealmBlobs(fileBytes: Uint8Array): {
  dbVersion: number;
  realms: RawRealmCBOREntry[];
  vendorCache: Record<number, number>;
} {
  const dbHeader = asciiEncoder.encode("AUCTIONATOR_PRICE_DATABASE");
  const start = findBytes(fileBytes, dbHeader, 0);
  const realms: RawRealmCBOREntry[] = [];
  let dbVersion = 8;

  if (start !== -1) {
    // Scan top-level entries inside AUCTIONATOR_PRICE_DATABASE = { ... }
    let pos = findBytes(fileBytes, asciiEncoder.encode("{"), start);
    if (pos !== -1) {
      pos++;
      while (pos < fileBytes.length) {
        // Skip whitespace and commas
        while (
          pos < fileBytes.length &&
          (fileBytes[pos] <= 32 || fileBytes[pos] === 44)
        ) {
          pos++;
        }
        if (pos >= fileBytes.length || fileBytes[pos] === 125) {
          // '}' closes AUCTIONATOR_PRICE_DATABASE
          break;
        }
        // Expect ["key"] = ...
        if (fileBytes[pos] === 91 && fileBytes[pos + 1] === 34) {
          const keyRes = readLuaQuotedBytes(fileBytes, pos + 2);
          const keyName = utf8Decoder.decode(keyRes.bytes);
          pos = keyRes.endPos;
          // Skip `]` and `=` and spaces
          while (
            pos < fileBytes.length &&
            (fileBytes[pos] === 93 || fileBytes[pos] === 61 || fileBytes[pos] <= 32)
          ) {
            pos++;
          }
          if (keyName === "__dbversion") {
            let numStr = "";
            while (pos < fileBytes.length && fileBytes[pos] >= 48 && fileBytes[pos] <= 57) {
              numStr += String.fromCharCode(fileBytes[pos++]);
            }
            if (numStr) dbVersion = Number(numStr);
          } else if (fileBytes[pos] === 34) {
            const valRes = readLuaQuotedBytes(fileBytes, pos + 1);
            pos = valRes.endPos;
            if (valRes.bytes.length > 0) {
              realms.push({ realmKey: keyName, cborBytes: valRes.bytes });
            }
          } else if (fileBytes[pos] === 123) {
            // Uncompressed legacy Lua table fallback: skip balanced braces
            let depth = 1;
            pos++;
            while (pos < fileBytes.length && depth > 0) {
              if (fileBytes[pos] === 34) {
                pos = readLuaQuotedBytes(fileBytes, pos + 1).endPos;
                continue;
              }
              if (fileBytes[pos] === 123) depth++;
              else if (fileBytes[pos] === 125) depth--;
              pos++;
            }
          }
        } else {
          pos++;
        }
      }
    }
  }

  // Also parse AUCTIONATOR_VENDOR_PRICE_CACHE = { ... }
  const vendorCache: Record<number, number> = {};
  const vHeader = asciiEncoder.encode("AUCTIONATOR_VENDOR_PRICE_CACHE");
  const vStart = findBytes(fileBytes, vHeader, 0);
  if (vStart !== -1) {
    const vEnd = findBytes(fileBytes, asciiEncoder.encode("\n}"), vStart);
    const sliceEnd = vEnd !== -1 ? vEnd + 2 : Math.min(fileBytes.length, vStart + 200_000);
    const text = utf8Decoder.decode(fileBytes.subarray(vStart, sliceEnd));
    const re = /\["(\d+)"\]\s*=\s*([\d.]+)/g;
    let m: RegExpExecArray | null;
    while ((m = re.exec(text)) !== null) {
      const id = Number(m[1]);
      const val = Math.round(Number(m[2]));
      if (id > 0 && val > 0) vendorCache[id] = val;
    }
  }

  return { dbVersion, realms, vendorCache };
}
