package wire

import (
	"crypto/rand"
	"encoding/binary"
	"encoding/hex"
	"errors"
	"fmt"
	"os"
	"regexp"
	"strings"

	"github.com/RegSirius06/mbox/common/noise"
)

// Noise record v2 layout is shared by the client and Origin. The caller owns
// direction, nonce/counter lifecycle and camouflage policy.
const (
	NoiseRecordVersion = 2
	DirectionUp        = 1
	DirectionDown      = 2
	NoiseRecordHeader  = 20
	MaxNoiseChunks     = 64
)

var egressIDPattern = regexp.MustCompile(`^[a-z][a-z0-9_-]{0,15}$`)

func ValidEgressID(id string) bool { return egressIDPattern.MatchString(id) }

func ReadHex32(path string) ([]byte, error) {
	b, err := os.ReadFile(path)
	if err != nil {
		return nil, err
	}
	raw, err := hex.DecodeString(strings.TrimSpace(string(b)))
	if err != nil {
		return nil, err
	}
	if len(raw) != 32 {
		return nil, fmt.Errorf("%s: expected 32 bytes, got %d", path, len(raw))
	}
	return raw, nil
}

func ValidClientID(id string) bool {
	if len(id) < 1 || len(id) > 63 {
		return false
	}
	for i := 0; i < len(id); i++ {
		c := id[i]
		if !((c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') || (c >= '0' && c <= '9') || c == '.' || c == '_' || c == '-') {
			return false
		}
	}
	return true
}

func NoisePrologue(id string) []byte {
	// Reject old peers during authenticated OPEN rather than at control MAC use.
	p := []byte("MBOX3-NOISE-CTRL2-RESUME2\x00")
	p = append(p, []byte(id)...)
	return p
}

func cryptoAAD(sid string, header []byte, chunkIndex uint16, chunkLen uint16) []byte {
	a := append([]byte(nil), header...)
	var meta [4]byte
	binary.BigEndian.PutUint16(meta[0:2], chunkIndex)
	binary.BigEndian.PutUint16(meta[2:4], chunkLen)
	a = append(a, meta[:]...)
	a = append(a, 0)
	a = append(a, []byte(sid)...)
	return a
}

func RandomIntInclusive(min, max int) (int, error) {
	if max <= min {
		return min, nil
	}
	var b [8]byte
	if _, err := rand.Read(b[:]); err != nil {
		return 0, err
	}
	return min + int(binary.BigEndian.Uint64(b[:])%uint64(max-min+1)), nil
}

func SplitNoisePlaintext(plain []byte, minChunk, maxChunk int, deterministicTransport bool) ([][]byte, error) {
	if minChunk < 1024 {
		minChunk = 1024
	}
	if maxChunk <= 0 || maxChunk > noise.MaxMsgLen-16 {
		maxChunk = noise.MaxMsgLen - 16
	}
	if minChunk > maxChunk {
		minChunk = maxChunk
	}
	var chunks [][]byte
	for off := 0; off < len(plain); {
		remain := len(plain) - off
		size := remain
		if remain > maxChunk {
			n := (minChunk + maxChunk) / 2
			if !deterministicTransport {
				var err error
				n, err = RandomIntInclusive(minChunk, maxChunk)
				if err != nil {
					return nil, err
				}
			}
			size = n
			if remain-size > 0 && remain-size < minChunk {
				size = remain - minChunk
			}
			if size <= 0 || size > maxChunk {
				size = maxChunk
			}
		}
		chunks = append(chunks, plain[off:off+size])
		off += size
		if len(chunks) > MaxNoiseChunks {
			return nil, fmt.Errorf("too many Noise chunks")
		}
	}
	if len(chunks) == 0 {
		chunks = append(chunks, []byte{})
	}
	return chunks, nil
}

func SealNoiseRecord(c *noise.CipherState, sid string, direction byte, bundleCounter, firstNonce uint64, plain []byte, minChunk, maxChunk int, deterministic bool) ([]byte, uint64, error) {
	chunks, err := SplitNoisePlaintext(plain, minChunk, maxChunk, deterministic)
	if err != nil {
		return nil, 0, err
	}
	if uint64(len(chunks)) > noise.MaxTransportInvocations || firstNonce > noise.MaxTransportInvocations-uint64(len(chunks)) {
		return nil, 0, errors.New("Noise transport key exhausted")
	}
	header := make([]byte, NoiseRecordHeader)
	header[0] = NoiseRecordVersion
	header[1] = direction
	binary.BigEndian.PutUint64(header[2:10], bundleCounter)
	binary.BigEndian.PutUint64(header[10:18], firstNonce)
	binary.BigEndian.PutUint16(header[18:20], uint16(len(chunks)))
	out := append([]byte(nil), header...)
	for i, p := range chunks {
		clen := len(p) + c.Overhead()
		if clen > noise.MaxMsgLen {
			return nil, 0, errors.New("Noise chunk too large")
		}
		aad := cryptoAAD(sid, header, uint16(i), uint16(clen))
		ct, err := c.Seal(firstNonce+uint64(i), aad, p)
		if err != nil {
			return nil, 0, err
		}
		var lb [2]byte
		binary.BigEndian.PutUint16(lb[:], uint16(len(ct)))
		out = append(out, lb[:]...)
		out = append(out, ct...)
	}
	return out, firstNonce + uint64(len(chunks)), nil
}

func OpenNoiseRecord(c *noise.CipherState, sid string, direction byte, record []byte) (uint64, []byte, error) {
	if len(record) < NoiseRecordHeader {
		return 0, nil, errors.New("short Noise record")
	}
	header := record[:NoiseRecordHeader]
	if header[0] != NoiseRecordVersion || header[1] != direction {
		return 0, nil, errors.New("wrong Noise record type")
	}
	counter := binary.BigEndian.Uint64(header[2:10])
	if counter == 0 {
		return 0, nil, errors.New("zero record counter")
	}
	firstNonce := binary.BigEndian.Uint64(header[10:18])
	count := int(binary.BigEndian.Uint16(header[18:20]))
	if count < 1 || count > MaxNoiseChunks {
		return 0, nil, errors.New("invalid Noise chunk count")
	}
	if uint64(count) > noise.MaxTransportInvocations || firstNonce > noise.MaxTransportInvocations-uint64(count) {
		return 0, nil, errors.New("Noise nonce range exceeds key budget")
	}
	off := NoiseRecordHeader
	var plain []byte
	for i := 0; i < count; i++ {
		if off+2 > len(record) {
			return 0, nil, errors.New("truncated Noise chunk length")
		}
		clen := int(binary.BigEndian.Uint16(record[off : off+2]))
		off += 2
		if clen < 16 || clen > noise.MaxMsgLen || off+clen > len(record) {
			return 0, nil, errors.New("invalid Noise chunk length")
		}
		aad := cryptoAAD(sid, header, uint16(i), uint16(clen))
		p, err := c.Open(firstNonce+uint64(i), aad, record[off:off+clen])
		if err != nil {
			return 0, nil, errors.New("Noise transport authentication failed")
		}
		plain = append(plain, p...)
		off += clen
	}
	if off != len(record) {
		return 0, nil, errors.New("trailing bytes after Noise record")
	}
	return counter, plain, nil
}

func NoiseRecordCounter(record []byte, direction byte) (uint64, error) {
	if len(record) < NoiseRecordHeader || record[0] != NoiseRecordVersion || record[1] != direction {
		return 0, errors.New("wrong Noise record")
	}
	n := binary.BigEndian.Uint64(record[2:10])
	if n == 0 {
		return 0, errors.New("zero record counter")
	}
	return n, nil
}
