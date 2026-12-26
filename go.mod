module github.com/RegSirius06/mbox

go 1.23.0

toolchain go1.27.5

require (
	github.com/Doctorgth/ptcp_go v1.1.0
	github.com/RegSirius06/mbox/common/dgram v0.0.0
	github.com/RegSirius06/mbox/common/originauth v0.0.0
)

replace github.com/RegSirius06/mbox/common/dgram => ./common/dgram

replace github.com/RegSirius06/mbox/common/originauth => ./common/originauth

// Pinned v1.1.0 plus the narrow custom transport API; remove on upstream adoption.
replace github.com/Doctorgth/ptcp_go => ./third_party/ptcp_go
