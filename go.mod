module github.com/RegSirius06/mbox

go 1.23.0

require (
	github.com/Doctorgth/ptcp_go v1.1.0
	github.com/RegSirius06/mbox/common/dgram v0.0.0
	github.com/RegSirius06/mbox/common/originauth v0.0.0
	github.com/RegSirius06/mbox/common/procdiag v0.0.0
)

replace github.com/RegSirius06/mbox/common/dgram => ./common/dgram
replace github.com/RegSirius06/mbox/common/originauth => ./common/originauth

replace github.com/RegSirius06/mbox/common/procdiag => ./common/procdiag
