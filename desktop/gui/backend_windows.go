//go:build windows

package main

// Windows Service, Wintun, firewall, and authenticated control are not
// implemented yet. Never send Linux commands or simulate a live VPN here.
func platformController() Controller { return unavailableController{} }
