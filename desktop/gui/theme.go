package main

import (
	"image/color"

	"fyne.io/fyne/v2"
	"fyne.io/fyne/v2/theme"
)

// mboxTheme keeps the MBox turquoise accent while following the operating
// system's light/dark preference. The normal desktop build uses Fyne's native
// renderer; the optional Fyne web driver is not used.
type mboxTheme struct{}

func (mboxTheme) Color(name fyne.ThemeColorName, variant fyne.ThemeVariant) color.Color {
	if name == theme.ColorNamePrimary || name == theme.ColorNameHyperlink {
		if variant == theme.VariantLight {
			return color.NRGBA{R: 0x00, G: 0x72, B: 0x66, A: 0xff}
		}
		return color.NRGBA{R: 0x68, G: 0xd8, B: 0xc0, A: 0xff}
	}
	if name == theme.ColorNameForegroundOnPrimary && variant == theme.VariantLight {
		return color.White
	}
	if variant == theme.VariantDark {
		switch name {
		case theme.ColorNameBackground:
			return color.NRGBA{R: 0x0b, G: 0x10, B: 0x20, A: 0xff}
		case theme.ColorNameButton, theme.ColorNameHeaderBackground:
			return color.NRGBA{R: 0x16, G: 0x1f, B: 0x32, A: 0xff}
		case theme.ColorNameInputBackground:
			return color.NRGBA{R: 0x12, G: 0x1b, B: 0x2d, A: 0xff}
		case theme.ColorNameInputBorder, theme.ColorNameSeparator:
			return color.NRGBA{R: 0x31, G: 0x3e, B: 0x55, A: 0xff}
		case theme.ColorNameForeground:
			return color.NRGBA{R: 0xf0, G: 0xf3, B: 0xf8, A: 0xff}
		case theme.ColorNameForegroundOnPrimary:
			return color.NRGBA{R: 0x08, G: 0x18, B: 0x1a, A: 0xff}
		case theme.ColorNameHover:
			return color.NRGBA{R: 0x2a, G: 0x3a, B: 0x50, A: 0xff}
		}
	}
	return theme.DefaultTheme().Color(name, variant)
}

func (mboxTheme) Font(style fyne.TextStyle) fyne.Resource {
	return theme.DefaultTheme().Font(style)
}
func (mboxTheme) Icon(name fyne.ThemeIconName) fyne.Resource {
	return theme.DefaultTheme().Icon(name)
}
func (mboxTheme) Size(name fyne.ThemeSizeName) float32 {
	switch name {
	case theme.SizeNamePadding:
		return 10
	case theme.SizeNameInnerPadding:
		return 12
	}
	return theme.DefaultTheme().Size(name)
}
