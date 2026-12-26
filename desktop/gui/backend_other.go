//go:build !linux && !windows

package main

func platformController() Controller { return unavailableController{} }
