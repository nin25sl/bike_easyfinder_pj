import SwiftUI

@main
struct BikeEasyFinderApp: App {
    init() {
        AppTypography.registerBundledFonts()
    }

    var body: some Scene {
        WindowGroup {
            SearchView()
                .font(AppTypography.font(.body))
        }
    }
}

