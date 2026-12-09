package main

import (
	"context"
	"github.com/RegSirius06/mbox/common/dgram"
	flowctl "github.com/RegSirius06/mbox/common/flowctl"
	"net"
	"net/http"
	"sync"
	"sync/atomic"
	"time"
)

const (
	frameOpen     = 1
	frameData     = 2
	frameClose    = 3
	frameError    = 4
	framePing     = 5
	frameWindow   = 6
	frameUDPOpen  = 7
	frameUDPReady = 8
	frameUDPData  = 9
)

var (
	listen string
	base   string
)

type localStream struct {
	conn          net.Conn
	writeQ        *flowctl.ByteQueue
	closed        atomic.Bool
	creditMu      sync.Mutex
	sendCredit    int
	recvAllowance int
	creditWake    chan struct{}
	writerDone    chan struct{} // prevents old TCP writer racing the HEV UDP reply
}

type tunnel struct {
	mbd3UDPCarrier     atomic.Pointer[tunnel]
	mbd3UDPLogical     atomic.Pointer[tunnel]
	mbd3Path           string
	mbd3Generation     uint64
	mbd3Endpoint       string
	mbd3Logical        bool
	mbd3Close          func()
	udpMode            string // auto, streams, datagrams; set once at tunnel creation
	sid                string
	crypto             *cryptoState
	datagramMu         sync.Mutex
	datagramRunning    bool
	datagramEpoch      uint32
	datagramRetryAfter time.Time
	datagramLane       atomic.Pointer[dgram.Lane]

	streamsMu sync.Mutex
	streams   map[uint32]*localStream
	udpFlows  map[uint32]*localUDPFlow
	nextID    atomic.Uint32
	streamWG  sync.WaitGroup
	stats     coreStats

	upMu        sync.Mutex
	upQueues    map[uint32][][]byte
	upOrder     []uint32
	upBytes     int
	upPerStream map[uint32]int
	upSpace     chan struct{}

	wake        chan struct{}
	downWake    chan struct{}
	downDeliver chan []byte
	done        chan struct{}

	nextDown         uint64
	downPending      map[uint64][]byte
	downPendingBytes int
	downAck          atomic.Uint64
	downReqSeq       atomic.Uint64

	http       *http.Client
	httpCtx    context.Context
	httpCancel context.CancelFunc

	// A terminal transport/protocol failure must terminate the process. Leaving
	// the local SOCKS listener alive would make Android keep a dead VPN route.
	failOnce sync.Once
	fatalErr chan error

	healthMu       sync.Mutex
	healthNonce    [16]byte
	healthReply    chan struct{}
	healthWake     chan struct{}
	forceReconnect atomic.Bool
	recoveryWake   atomic.Bool // explicit wake; not ordinary application traffic
	probePaths     atomic.Bool

	// Only the logical supervisor registers a cancellable operation.
	reconnectMu     sync.Mutex
	reconnectCancel context.CancelFunc

	passiveMaintenance   atomic.Bool
	passiveDemandPending atomic.Bool
	lastHealthOK         atomic.Int64 // wall-clock nanoseconds, including device suspend
}
