// Шифрование «входящих» от Claude (inbox.json) на чистом JS — старый Safari на iPad 2 не умеет WebCrypto.
// Схема (та же в scripts/inbox.py):
//   k      = PBKDF2-HMAC-SHA256(пароль, salt, iter, 32 байта)
//   encKey = HMAC(k, "enc"), macKey = HMAC(k, "mac")
//   поток  = HMAC(encKey, nonce || номер блока, 4 байта), шифротекст = текст XOR поток
//   mac    = HMAC(macKey, nonce || шифротекст) — защищает от подделки и показывает неверный пароль
// Всё в ES5, без typed arrays — работает в iOS 9.
(function (root) {
  'use strict';
  var K = [0x428a2f98,0x71374491,0xb5c0fbcf,0xe9b5dba5,0x3956c25b,0x59f111f1,0x923f82a4,0xab1c5ed5,0xd807aa98,0x12835b01,0x243185be,0x550c7dc3,0x72be5d74,0x80deb1fe,0x9bdc06a7,0xc19bf174,0xe49b69c1,0xefbe4786,0x0fc19dc6,0x240ca1cc,0x2de92c6f,0x4a7484aa,0x5cb0a9dc,0x76f988da,0x983e5152,0xa831c66d,0xb00327c8,0xbf597fc7,0xc6e00bf3,0xd5a79147,0x06ca6351,0x14292967,0x27b70a85,0x2e1b2138,0x4d2c6dfc,0x53380d13,0x650a7354,0x766a0abb,0x81c2c92e,0x92722c85,0xa2bfe8a1,0xa81a664b,0xc24b8b70,0xc76c51a3,0xd192e819,0xd6990624,0xf40e3585,0x106aa070,0x19a4c116,0x1e376c08,0x2748774c,0x34b0bcb5,0x391c0cb3,0x4ed8aa4a,0x5b9cca4f,0x682e6ff3,0x748f82ee,0x78a5636f,0x84c87814,0x8cc70208,0x90befffa,0xa4506ceb,0xbef9a3f7,0xc67178f2];
  var IV = [0x6a09e667,0xbb67ae85,0x3c6ef372,0xa54ff53a,0x510e527f,0x9b05688c,0x1f83d9ab,0x5be0cd19];
  var W = new Array(64);

  function compress(H, bytes, off) {
    var i, t1, t2, a, b, c, d, e, f, g, h, x, y;
    for (i = 0; i < 16; i++) {
      W[i] = (bytes[off + 4 * i] << 24) | (bytes[off + 4 * i + 1] << 16) | (bytes[off + 4 * i + 2] << 8) | bytes[off + 4 * i + 3];
    }
    for (i = 16; i < 64; i++) {
      x = W[i - 15]; y = W[i - 2];
      W[i] = (((x >>> 7) | (x << 25)) ^ ((x >>> 18) | (x << 14)) ^ (x >>> 3)) +
             (((y >>> 17) | (y << 15)) ^ ((y >>> 19) | (y << 13)) ^ (y >>> 10)) + W[i - 7] + W[i - 16] | 0;
    }
    a = H[0]; b = H[1]; c = H[2]; d = H[3]; e = H[4]; f = H[5]; g = H[6]; h = H[7];
    for (i = 0; i < 64; i++) {
      t1 = h + (((e >>> 6) | (e << 26)) ^ ((e >>> 11) | (e << 21)) ^ ((e >>> 25) | (e << 7))) + ((e & f) ^ (~e & g)) + K[i] + W[i] | 0;
      t2 = (((a >>> 2) | (a << 30)) ^ ((a >>> 13) | (a << 19)) ^ ((a >>> 22) | (a << 10))) + ((a & b) ^ (a & c) ^ (b & c)) | 0;
      h = g; g = f; f = e; e = d + t1 | 0; d = c; c = b; b = a; a = t1 + t2 | 0;
    }
    H[0] = H[0] + a | 0; H[1] = H[1] + b | 0; H[2] = H[2] + c | 0; H[3] = H[3] + d | 0;
    H[4] = H[4] + e | 0; H[5] = H[5] + f | 0; H[6] = H[6] + g | 0; H[7] = H[7] + h | 0;
  }

  // SHA-256, продолженный с состояния H0, после которого уже обработано prefixLen байт (кратно 64)
  function sha256From(H0, prefixLen, msg) {
    var H = H0.slice(), n = msg.length, total = prefixLen + n, i, full = n - n % 64, out = [];
    for (i = 0; i < full; i += 64) { compress(H, msg, i); }
    var tail = msg.slice(full);
    tail.push(0x80);
    while (tail.length % 64 !== 56) { tail.push(0); }
    var bits = total * 8, hi = Math.floor(bits / 4294967296);
    tail.push((hi >>> 24) & 255, (hi >>> 16) & 255, (hi >>> 8) & 255, hi & 255,
              (bits >>> 24) & 255, (bits >>> 16) & 255, (bits >>> 8) & 255, bits & 255);
    for (i = 0; i < tail.length; i += 64) { compress(H, tail, i); }
    for (i = 0; i < 8; i++) { out.push((H[i] >>> 24) & 255, (H[i] >>> 16) & 255, (H[i] >>> 8) & 255, H[i] & 255); }
    return out;
  }
  function sha256(msg) { return sha256From(IV, 0, msg); }

  // Ключ HMAC → два заранее посчитанных состояния (так PBKDF2 тратит 2 блока на шаг, а не 4)
  function hmacKey(key) {
    var k = key.length > 64 ? sha256(key) : key.slice(), ip = [], op = [], i, is = IV.slice(), os = IV.slice();
    while (k.length < 64) { k.push(0); }
    for (i = 0; i < 64; i++) { ip.push(k[i] ^ 0x36); op.push(k[i] ^ 0x5c); }
    compress(is, ip, 0); compress(os, op, 0);
    return { i: is, o: os };
  }
  function hmac(st, msg) { return sha256From(st.o, 64, sha256From(st.i, 64, msg)); }

  function pbkdf2(pass, salt, iter) {
    var st = hmacKey(pass), u = hmac(st, salt.concat([0, 0, 0, 1])), t = u.slice(), i, j;
    for (i = 1; i < iter; i++) {
      u = hmac(st, u);
      for (j = 0; j < 32; j++) { t[j] ^= u[j]; }
    }
    return t;
  }

  function utf8(s) {
    var bin = unescape(encodeURIComponent(s)), out = [], i;
    for (i = 0; i < bin.length; i++) { out.push(bin.charCodeAt(i)); }
    return out;
  }
  function fromUtf8(b) {
    var s = '', i;
    for (i = 0; i < b.length; i++) { s += String.fromCharCode(b[i]); }
    return decodeURIComponent(escape(s));
  }
  function b64dec(s) {
    var bin = atob(s), out = [], i;
    for (i = 0; i < bin.length; i++) { out.push(bin.charCodeAt(i)); }
    return out;
  }
  function hex(b) { var s = '', i; for (i = 0; i < b.length; i++) { s += (b[i] < 16 ? '0' : '') + b[i].toString(16); } return s; }
  function unhex(s) { var out = [], i; for (i = 0; i < s.length; i += 2) { out.push(parseInt(s.substr(i, 2), 16)); } return out; }

  // Пароль + соль → ключи (в hex, чтобы хранить в localStorage вместо самого пароля)
  function deriveKeys(password, saltB64, iter) {
    var k = hmacKey(pbkdf2(utf8(password), b64dec(saltB64), iter));
    return { salt: saltB64, enc: hex(hmac(k, utf8('enc'))), mac: hex(hmac(k, utf8('mac'))) };
  }

  // Расшифровать inbox.json. Возвращает объект или null, если ключ не подходит.
  function decrypt(box, keys) {
    var nonce = b64dec(box.nonce), ct = b64dec(box.ct), i, j;
    var mac = hex(hmac(hmacKey(unhex(keys.mac)), nonce.concat(ct)));
    if (mac !== hex(b64dec(box.mac))) { return null; }
    var ek = hmacKey(unhex(keys.enc)), pt = [], ks;
    for (i = 0; i < ct.length; i += 32) {
      var n = i / 32;
      ks = hmac(ek, nonce.concat([(n >>> 24) & 255, (n >>> 16) & 255, (n >>> 8) & 255, n & 255]));
      for (j = 0; j < 32 && i + j < ct.length; j++) { pt.push(ct[i + j] ^ ks[j]); }
    }
    return JSON.parse(fromUtf8(pt));
  }

  root.KCrypto = { sha256: sha256, hex: hex, deriveKeys: deriveKeys, decrypt: decrypt };
})(this);
