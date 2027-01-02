# KryoSuite. Copyright (C) 2026-2027 KryoWare
# SPDX-License-Identifier: GPL-3.0-or-later
# lockbox.py (0.2.19) - a file locked with a password, for "Save everything". Nothing home-made: every piece is a standard password envelope
# (CMS, RFC 5652 + RFC 3211: AES-256-GCM, key by PBKDF2) written and opened by the OpenSSL that is part of the Python KryoSuite runs on.
# The openssl program can open a piece, too: openssl cms -decrypt -inform DER -in piece-000001.p7m -pwri_password <password>
import ctypes, glob, io, os, struct, sys, unicodedata, zipfile

PIECE, ROUNDS = 32 * 1024 * 1024, 1_300_000
HEAD = struct.Struct(">16sIB")          # which file, which piece, is it the last: pieces can't be swapped, left out or mixed
P, I, L = ctypes.c_void_p, ctypes.c_int, ctypes.c_long
_lib = None


class Wrong(Exception):
    """The password doesn't fit, or the piece was changed."""


def _open():
    global _lib
    if _lib is not None:
        return _lib or None
    _lib = False
    try:
        import ssl
        if ssl.OPENSSL_VERSION_INFO[0] < 3:         # AES-GCM envelopes came with version 3
            return None
        for d in (sys.base_prefix, os.path.join(sys.base_prefix, "DLLs"), os.path.dirname(sys.executable)):
            for f in glob.glob(os.path.join(glob.escape(d), "libcrypto-3*.dll")):
                c = ctypes.CDLL(f)
                for n, r, a in (("BIO_new_mem_buf", P, [ctypes.c_char_p, I]), ("BIO_new", P, [P]), ("BIO_s_mem", P, []), ("BIO_free", I, [P]), ("BIO_ctrl", L, [P, I, L, P]),
                                ("CMS_encrypt", P, [P, P, P, ctypes.c_uint]), ("CMS_add0_recipient_password", P, [P, I, I, I, P, ctypes.c_ssize_t, P]), ("CMS_final", I, [P, P, P, ctypes.c_uint]),
                                ("i2d_CMS_bio", I, [P, P]), ("d2i_CMS_bio", P, [P, P]), ("CMS_decrypt", I, [P, P, P, P, P, ctypes.c_uint]), ("CMS_decrypt_set1_password", I, [P, ctypes.c_char_p, ctypes.c_ssize_t]),
                                ("CMS_ContentInfo_free", None, [P]), ("EVP_aes_256_gcm", P, []), ("EVP_aes_256_cbc", P, []), ("CRYPTO_malloc", P, [ctypes.c_size_t, ctypes.c_char_p, I]),
                                ("ERR_clear_error", None, [])):
                    x = getattr(c, n); x.restype, x.argtypes = r, a
                _lib = c
                return c
    except Exception:
        pass
    return None


def there():
    return bool(_open())


def _pw(word):
    return unicodedata.normalize("NFC", word).encode("utf-8")


def _out(c, bio):
    p = P(); n = c.BIO_ctrl(bio, 3, 0, ctypes.byref(p))         # BIO_get_mem_data
    return ctypes.string_at(p, n) if n > 0 else b""


BINARY, PARTIAL, STREAM = 0x80, 0x4000, 0x1000


def shut(data, word):
    c, pw = _open(), _pw(word)
    src = out = cms = None
    try:
        cms = c.CMS_encrypt(None, None, c.EVP_aes_256_gcm(), BINARY | PARTIAL)
        own = c.CRYPTO_malloc(len(pw), b"", 0)
        ctypes.memmove(own, pw, len(pw))
        if not cms or not c.CMS_add0_recipient_password(cms, ROUNDS, -1, -1, own, len(pw), c.EVP_aes_256_cbc()):       # the password's copy belongs to the envelope now
            raise RuntimeError("the lock can't be made")
        src, out = c.BIO_new_mem_buf(data, len(data)), c.BIO_new(c.BIO_s_mem())
        if c.CMS_final(cms, src, None, BINARY) != 1 or c.i2d_CMS_bio(out, cms) != 1:
            raise RuntimeError("the lock can't be made")
        return _out(c, out)
    finally:
        c.CMS_ContentInfo_free(cms)
        for b in (src, out):
            c.BIO_free(b)
        c.ERR_clear_error()


def undo(blob, word):
    if b"\x02\x03" + ROUNDS.to_bytes(3, "big") not in blob[:200]:        # another number of rounds is not ours, and a huge one would never end
        raise Wrong()
    c, pw = _open(), _pw(word)
    src, out, cms = c.BIO_new_mem_buf(blob, len(blob)), c.BIO_new(c.BIO_s_mem()), None
    try:
        cms = c.d2i_CMS_bio(src, None)
        if not cms or c.CMS_decrypt_set1_password(cms, pw, len(pw)) != 1 or c.CMS_decrypt(cms, None, None, None, out, BINARY) != 1:       # the check at the end of AES-GCM is part of this
            raise Wrong()
        return _out(c, out)
    finally:
        c.CMS_ContentInfo_free(cms)
        c.BIO_free(src); c.BIO_free(out)
        c.ERR_clear_error()


class Writer(io.RawIOBase):
    """What is written here goes in locked pieces into the zip z."""
    def __init__(self, z, word):
        self.z, self.word, self.id, self.n, self.buf, self.at = z, word, os.urandom(16), 0, bytearray(), 0

    def writable(self):
        return True

    def seekable(self):
        return False

    def tell(self):
        return self.at

    def write(self, b):
        self.buf += b; self.at += len(b)
        while len(self.buf) > PIECE:
            self._piece(bytes(self.buf[:PIECE]), 0); del self.buf[:PIECE]
        return len(b)

    def _piece(self, data, last):
        self.n += 1
        self.z.writestr("piece-%06d.p7m" % self.n, shut(HEAD.pack(self.id, self.n, last) + data, self.word))

    def finish(self):
        self._piece(bytes(self.buf), 1); self.buf.clear()


class Reader(io.RawIOBase):
    """The locked pieces of the zip z as one file that can be read anywhere. Nothing unlocked is ever written to the disk."""
    def __init__(self, z, word):
        self.z, self.word, self.pos, self.kept, self.id = z, word, 0, {}, None
        names = [n for n in z.namelist() if n.startswith("piece-")]
        self.n = len(names)
        if not self.n or names != ["piece-%06d.p7m" % (i + 1) for i in range(self.n)]:
            raise zipfile.BadZipFile("pieces are missing")
        self.size = (self.n - 1) * PIECE + len(self._piece(self.n))
        self._piece(1)

    def _piece(self, i):
        if i not in self.kept:
            info = self.z.getinfo("piece-%06d.p7m" % i)
            if info.file_size > PIECE + 1024 * 1024:
                raise zipfile.BadZipFile("a piece is too long")
            d = undo(self.z.read(info), self.word)
            who, n, last = HEAD.unpack_from(d)
            if n != i or last != (i == self.n) or self.id not in (None, who) or not last and len(d) != HEAD.size + PIECE:
                raise zipfile.BadZipFile("the pieces don't belong together")
            self.id = who
            while len(self.kept) > 1:
                self.kept.pop(next(iter(self.kept)))
            self.kept[i] = d[HEAD.size:]
        return self.kept[i]

    def readable(self):
        return True

    def seekable(self):
        return True

    def tell(self):
        return self.pos

    def seek(self, off, how=0):
        self.pos = max(0, off + (0, self.pos, self.size)[how])
        return self.pos

    def read(self, n=-1):
        n = self.size - self.pos if n is None or n < 0 else min(n, self.size - self.pos)
        out = []
        while n > 0:
            at = self.pos % PIECE; b = self._piece(self.pos // PIECE + 1)[at:at + n]
            if not b:
                break
            out.append(b); self.pos += len(b); n -= len(b)
        return b"".join(out)

    def readinto(self, b):
        d = self.read(len(b)); b[:len(d)] = d
        return len(d)
