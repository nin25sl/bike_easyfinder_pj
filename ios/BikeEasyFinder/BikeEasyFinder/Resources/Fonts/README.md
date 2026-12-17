# UI font integration

The source project does not contain licensed Tinder font binaries. The app currently renders with the iOS system font (including Japanese fallback), not the exact Tinder font.

On 2026-10-01, the public HTML/CSS from https://tinder.com/ included `ProximaNova` as a base family and `Regola` under `.rebrand-fonts`. The requested Mobbin screen could not be retrieved, so its exact font and version remain unverified. Proxima Nova is the provisional integration target; this is not a claim that every Tinder screen uses it.

To enable the provisional font:

1. Place app-embedding-licensed regular, semibold and bold TTF/OTF files in this directory.
2. Verify their PostScript names and update `AppTypography.font` in `Features/Shared/DesignComponents.swift` if needed. It currently checks `ProximaNova-Regular`, `ProximaNova-Semibold`, `ProximaNova-Bold` and the `ProximaNovaA-*` variants.
3. Run `xcodegen generate` from `ios/BikeEasyFinder` and rebuild. Startup registers bundled TTF/OTF fonts through CoreText.
4. Verify Latin text, Japanese fallback, all weights and Dynamic Type on a device. Native navigation/system controls retain their system typography.

Do not copy font binaries from Tinder's CDN as a substitute for app embedding permission. Font source: https://www.marksimonson.com/fonts/view/proxima-nova/
