#!/usr/bin/env python3
"""Independent reproduction of RC.1's Noise transcript and control-key derivation.
Only public test vector/synthetic values, no network, no live credentials.
Dependency: cryptography. This is not a test of the compiled Go source.
"""
from hashlib import sha256
import hmac
from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PrivateKey
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

H = lambda b: sha256(b).digest()
M = lambda k, b: hmac.digest(k, b, 'sha256')
P = b'Noise_NKpsk0_25519_AESGCM_SHA256'.ljust(32, b'\0')
D = b'MBOX-HTTP-CONTROL-V1\0KEY\0'
ZERO = bytes(12)


def hkdf(ck, ikm, count=2):
    temp = M(ck, ikm)
    out = []
    prev = b''
    for i in range(1, count+1):
        prev = M(temp, prev+bytes([i]))
        out.append(prev)
    return out


def key(raw):
    return X25519PrivateKey.from_private_bytes(raw)


def pub(k):
    return k.public_key().public_bytes_raw()


def start(psk, prologue, rs):
    h = H(H(P+prologue)+rs)
    ck, temp_h, _ = hkdf(P, psk, 3)
    return ck, H(h+temp_h)


def handshake(psk, prologue, s, x, y, payload1, payload2):
    rs, ep1, ep2 = pub(s), pub(x), pub(y)
    ck, h = start(psk, prologue, rs)
    h = H(h+ep1)
    ck, _ = hkdf(ck, ep1)
    es = x.exchange(s.public_key())
    assert es == s.exchange(x.public_key())
    ck, k = hkdf(ck, es)
    ct1 = AESGCM(k).encrypt(ZERO, payload1, h)
    h = H(h+ct1)
    h = H(h+ep2)
    ck, _ = hkdf(ck, ep2)
    ee = x.exchange(y.public_key())
    assert ee == y.exchange(x.public_key())
    ck, k = hkdf(ck, ee)
    ct2 = AESGCM(k).encrypt(ZERO, payload2, h)
    h = H(h+ct2)
    up, down = hkdf(ck, b'')
    return ep1+ct1, ep2+ct2, h, up, down, ck


def transcript_from_psk(psk, prologue, rs, m1, m2):
    # MixHash observes only public ephemerals and wire ciphertexts after psk0.
    # No static private key, ephemeral private key or DH result is used here.
    _, h = start(psk, prologue, rs)
    for field in (m1[:32], m1[32:], m2[:32], m2[32:]):
        h = H(h+field)
    return h


def early_open_from_longterm(psk, prologue, s, m1):
    ck, h = start(psk, prologue, pub(s))
    ep1, ct1 = m1[:32], m1[32:]
    h = H(h+ep1)
    ck, _ = hkdf(ck, ep1)
    from cryptography.hazmat.primitives.asymmetric.x25519 import X25519PublicKey
    ck, k = hkdf(ck, s.exchange(X25519PublicKey.from_public_bytes(ep1)))
    return AESGCM(k).decrypt(ZERO, ct1, h)


def main():
    # Public independent vector used in common/noise/noise_test.go, pinned RC.1.
    hx = bytes.fromhex
    p = hx('54686973206973206d7920417573747269616e20706572737065637469766521')
    s = key(hx('4a3acbfdb163dec651dfa3194dece676d437029c62a408b4c5ea9114246e4893'))
    x = key(hx('893e28b9dc6ca8d611ab664754b8ceb7bac5117349a4439a6b0569da977c464a'))
    y = key(hx('bbdb4cdbd309f1a1f2e1456967fe288cadd6f712d65dc7b7793d5e63da6b375b'))
    m1,m2,h,up,down,ck = handshake(p,b'John Galt',s,x,y,b'Ludwig von Mises',b'Murray Rothbard')
    assert m1.hex() == 'ca35def5ae56cec33dc2036731ab14896bc4c75dbb07a61f879f8e3afa4c7944052cffc8d5cdfaed3f9ca0a86c406cf58d24cfc3cec1af5060fd25c4e8a5ac04'
    assert m2.hex() == '95ebc60d2b1fa672c1f46a8aa265ef51bfe38e7ccb39ec5be34069f144808843afd57077a1747b71254c19bd798c87ac61a2d4808a30a1372f81b2cb4d85f6'
    assert h.hex() == 'c9855b6c52aeba6b7d07097d260e058ea90e85fa810c0c3e2ec3869f3f4319c9'
    assert AESGCM(up).encrypt(ZERO,b'F. A. Hayek',None).hex() == '0ed5fabce6ef0ded315c4f213c51ea1e89be89f86c5dc98e50d15d'
    assert AESGCM(down).encrypt(ZERO,b'Carl Menger',None).hex() == 'ba3cbc8800e6eb1b585269dca0f00fdc21f830eb1a497589215f7f'
    print('PASS independent Noise vector: both messages, transcript, both directions')
    prologue = b'MBOX3-NOISE\0demo-client'
    sid = b'0123456789abcdef0123456789abcdef'
    payload = b'MBD3'+bytes(16)+b'\x02dk'
    m1,m2,h,up,down,ck = handshake(p,prologue,s,x,y,payload,b'MBD3'+sid)
    original = M(p,D+h+sid)
    recovered = M(p,D+transcript_from_psk(p,prologue,pub(s),m1,m2)+sid)
    assert hmac.compare_digest(original,recovered)
    print('COUNTEREXAMPLE control-key forward secrecy: recovered with PSK and transcript, without DH secrets')
    assert early_open_from_longterm(p,prologue,s,m1) == payload
    print('COUNTEREXAMPLE first OPEN forward secrecy: recovered with PSK and server static private key')
    assert up != down
    print('NOTE no transport-key recovery attempted or demonstrated')
    p,s,x,y = H(b'proof/demo-psk'),key(H(b'proof/demo-static')),key(H(b'proof/demo-x')),key(H(b'proof/demo-y'))
    prologue = b'MBOX3-NOISE-CTRL2-RESUME2\0demo-client'
    m1,m2,h,up,down,ck = handshake(p,prologue,s,x,y,payload,b'MBD3'+sid)
    exporter = M(ck,b'MBOX-NOISE-CONTROL-EXPORT-V1\0')
    new = M(exporter,b'MBOX-HTTP-CONTROL-V2\0KEY\0'+h+sid)
    assert new != M(p,D+transcript_from_psk(p,prologue,pub(s),m1,m2)+sid)
    assert early_open_from_longterm(p,prologue,s,m1)==payload
    print('V2 control key:',new.hex())
    root = sid
    resume = M(new,b'MBOX/MBD3/LOCAL-BINDING/v1\0carrier-resume-v2\0'+root+pub(x))
    assert resume != M(new,b'MBOX/MBD3/LOCAL-BINDING/v1\0carrier-resume-v2\0'+root+pub(y))
    print('V2 resume proof:',resume.hex())
    print('NOTE vectors test derivation, not computational secrecy')


if __name__ == '__main__':
    main()
