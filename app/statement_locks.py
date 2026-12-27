"""Tells a PDF that asks for a password from one that only forbids printing or copying. Never takes a password.

Both carry /Encrypt. The second kind opens with an empty password, which the standard says how to check."""
import re
from hashlib import md5, sha256, sha384, sha512

_PAD = bytes.fromhex("28BF4E5E4E758A4164004E56FFFA01082E2E00B6D0683E802F0CA9FE6453697A")
_ESCAPES = {b"n": b"\n", b"r": b"\r", b"t": b"\t", b"b": b"\b", b"f": b"\f"}


def _sbox():
    box, p, q = [0x63] * 256, 1, 1
    while True:
        p = (p ^ (p << 1) ^ (0x1B if p & 0x80 else 0)) & 0xFF
        for shift in (1, 2, 4):
            q = (q ^ (q << shift)) & 0xFF
        q ^= 0x09 if q & 0x80 else 0
        box[p] = q ^ 0x63 ^ _turned(q)
        if p == 1:
            return box


def _turned(q):
    value = 0
    for n in (1, 2, 3, 4):
        value ^= (q << n | q >> (8 - n)) & 0xFF
    return value


_BOX = _sbox()
_TABLE = []
for _s in _BOX:
    _d = (_s << 1 ^ (0x1B if _s & 0x80 else 0)) & 0xFF
    _TABLE.append(_d << 24 | _s << 16 | _s << 8 | (_d ^ _s))


def _schedule(key):
    words = [int.from_bytes(key[i:i+4], "big") for i in range(0, 16, 4)]
    factor = 1
    for i in range(4, 44):
        word = words[-1]
        if i % 4 == 0:
            word = (word << 8 | word >> 24) & 0xFFFFFFFF
            word = int.from_bytes(bytes(_BOX[b] for b in word.to_bytes(4, "big")), "big") ^ factor << 24
            factor = (factor << 1 ^ (0x11B if factor & 0x80 else 0))
        words.append(words[-4] ^ word)
    return words


def _aes_cbc(key, vector, data):
    """AES-128 encryption without padding. Only for the hash of AES-256 files; no secret is protected with it."""
    keys, table, box, result = _schedule(key), _TABLE, _BOX, []
    state = [int.from_bytes(vector[i:i+4], "big") for i in range(0, 16, 4)]

    def turned(word, n):
        return (word >> n | word << (32 - n)) & 0xFFFFFFFF
    second, third, fourth = ([turned(w, n) for w in table] for n in (8, 16, 24))
    for start in range(0, len(data), 16):
        a, b, c, d = (state[i] ^ int.from_bytes(data[start+4*i:start+4*i+4], "big") ^ keys[i] for i in range(4))
        for n in range(4, 40, 4):
            a, b, c, d = (
                table[a >> 24] ^ second[b >> 16 & 255] ^ third[c >> 8 & 255] ^ fourth[d & 255] ^ keys[n],
                table[b >> 24] ^ second[c >> 16 & 255] ^ third[d >> 8 & 255] ^ fourth[a & 255] ^ keys[n+1],
                table[c >> 24] ^ second[d >> 16 & 255] ^ third[a >> 8 & 255] ^ fourth[b & 255] ^ keys[n+2],
                table[d >> 24] ^ second[a >> 16 & 255] ^ third[b >> 8 & 255] ^ fourth[c & 255] ^ keys[n+3])
        old = (a, b, c, d)
        state = [(box[old[i] >> 24] << 24 | box[old[(i+1) % 4] >> 16 & 255] << 16 | box[old[(i+2) % 4] >> 8 & 255] << 8
                  | box[old[(i+3) % 4] & 255]) ^ keys[40+i] for i in range(4)]
        result += [w.to_bytes(4, "big") for w in state]
    return b"".join(result)


def _rc4(key, data):
    box, j, out = list(range(256)), 0, bytearray()
    for i in range(256):
        j = (j + box[i] + key[i % len(key)]) % 256
        box[i], box[j] = box[j], box[i]
    i = j = 0
    for byte in data:
        i = (i + 1) % 256
        j = (j + box[i]) % 256
        box[i], box[j] = box[j], box[i]
        out.append(byte ^ box[(box[i] + box[j]) % 256])
    return bytes(out)


def _literal(data):
    """The string that starts after an opening bracket."""
    out, depth, i = bytearray(), 1, 0
    while i < min(len(data), 1024):
        char = data[i:i+1]
        if char == b"\\":
            octal = re.match(rb"[0-7]{1,3}", data[i+1:i+4])
            if octal:
                out.append(int(octal[0], 8) & 255)
                i += 1 + len(octal[0])
                continue
            following = data[i+1:i+2]
            out += b"" if following in b"\r\n" else _ESCAPES.get(following, following)
            i += 2
            continue
        depth += (char == b"(") - (char == b")")
        if not depth:
            break
        out += char
        i += 1
    return bytes(out)


def _string(data, name):
    match = re.search(name + rb"\s*(?:<([0-9A-Fa-f\s]*)>|\()", data)
    if not match:
        return b""
    return bytes.fromhex(match[1].decode()) if match[1] is not None else _literal(data[match.end():match.end()+1024])


def _number(data, name, default):
    match = re.search(name + rb"(?:\s+|(?=-))(-?\d{1,12})\b", data)
    return int(match[1]) if match else default


def _hash(salt, revision):
    key = sha256(salt).digest()
    if revision < 6:
        return key
    for count in range(1, 300):
        block = _aes_cbc(key[:16], key[16:32], key * 64)
        key = (sha256, sha384, sha512)[sum(block[:16]) % 3](block).digest()
        if count >= 64 and block[-1] <= count - 32:
            return key[:32]
    return b""


def _old_kind(info, first_id, revision):
    size = 5 if revision == 2 else 16 if revision == 4 else _number(info, rb"/Length", 40) // 8
    if not 5 <= size <= 16:
        return False
    start = _PAD + _string(info, rb"/O")[:32] + (_number(info, rb"/P", 0) & 0xFFFFFFFF).to_bytes(4, "little") + first_id
    if revision == 4 and re.search(rb"/EncryptMetadata\s+false", info):
        start += b"\xff" * 4
    key = md5(start).digest()
    if revision == 2:
        return _rc4(key[:5], _PAD) == _string(info, rb"/U")[:32]
    for _ in range(50):
        key = md5(key[:size]).digest()
    check = md5(_PAD + first_id).digest()
    for n in range(20):
        check = _rc4(bytes(b ^ n for b in key[:size]), check)
    return check == _string(info, rb"/U")[:16]


def needs_password(data):
    """Whatever cannot be told is taken as locked, because nothing locked may be sent on."""
    places = list(re.finditer(rb"/Encrypt\b\s*(?:(\d{1,8})\s+(\d{1,5})\s+R\b|(<<))?", data))
    if not places:
        return False
    place = places[-1]
    if place[1]:
        objects = list(re.finditer(rb"(?<!\d)0*%s\s+%s\s+obj\b" % (place[1], place[2]), data))
        start = objects[-1].end() if objects else len(data)
    else:
        start = place.end() if place[3] else len(data)
    info = data[start:start+4096]
    revision = _number(info, rb"/R", 0)
    if not re.search(rb"/Filter\s*/Standard\b", info):
        return True
    if revision in (5, 6):
        user = _string(info, rb"/U")
        return len(user) < 48 or _hash(user[32:40], revision) != user[:32]
    ids = _string(data, rb"/ID\s*\[")
    return revision not in (2, 3, 4) or not _old_kind(info, ids, revision)
