import SwiftUI
import UIKit
import CoreText

enum AppTheme {
    static let brand = Color(red: 0.90, green: 0.16, blue: 0.34)
    static let coral = Color(red: 1, green: 0.38, blue: 0.34)
    static let brandSoft = Color(uiColor: UIColor { traits in
        traits.userInterfaceStyle == .dark
            ? UIColor(red: 0.24, green: 0.09, blue: 0.14, alpha: 1)
            : UIColor(red: 1, green: 0.94, blue: 0.95, alpha: 1)
    })
    static let cardBackground = Color(uiColor: .secondarySystemBackground)
    static let gradient = LinearGradient(colors: [brand, coral], startPoint: .leading, endPoint: .trailing)
}

/// Licensed font files can be bundled in Resources/Fonts. Until supplied, use Dynamic Type system fonts.
enum AppTypography {
    static func registerBundledFonts() {
        for ext in ["otf", "ttf"] {
            for url in Bundle.main.urls(forResourcesWithExtension: ext, subdirectory: nil) ?? [] {
                CTFontManagerRegisterFontsForURL(url as CFURL, .process, nil)
            }
        }
    }

    static func font(_ style: Font.TextStyle, weight: Font.Weight = .regular) -> Font {
        let uiStyle: UIFont.TextStyle
        switch style {
        case .largeTitle: uiStyle = .largeTitle
        case .title: uiStyle = .title1
        case .title2: uiStyle = .title2
        case .title3: uiStyle = .title3
        case .headline: uiStyle = .headline
        case .subheadline: uiStyle = .subheadline
        case .footnote: uiStyle = .footnote
        case .caption: uiStyle = .caption1
        case .caption2: uiStyle = .caption2
        default: uiStyle = .body
        }
        let names: [String]
        switch weight {
        case .bold, .heavy, .black: names = ["ProximaNova-Bold", "ProximaNovaA-Bold"]
        case .semibold, .medium: names = ["ProximaNova-Semibold", "ProximaNovaA-Semibold"]
        default: names = ["ProximaNova-Regular", "ProximaNovaA-Regular"]
        }
        if let name = names.first(where: { UIFont(name: $0, size: 17) != nil }) {
            let size = UIFont.preferredFont(forTextStyle: uiStyle,
                compatibleWith: UITraitCollection(preferredContentSizeCategory: .large)).pointSize
            return .custom(name, size: size, relativeTo: style)
        }
        return .system(style, design: .default, weight: weight)
    }
}

struct BrandHeading: View {
    var body: some View {
        HStack(spacing: 7) {
            Image(systemName: "location.north.circle.fill")
                .foregroundStyle(AppTheme.gradient)
            Text("easyfinder")
                .foregroundStyle(AppTheme.brand)
                .tracking(-0.8)
        }
        .font(AppTypography.font(.title2, weight: .bold))
        .accessibilityLabel("Bike EasyFinder")
    }
}

struct ChoiceChip: View {
    let title: String
    let isSelected: Bool
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 6) {
                if isSelected {
                    Image(systemName: "checkmark")
                        .font(AppTypography.font(.caption, weight: .bold))
                }
                Text(title)
                    .fixedSize(horizontal: false, vertical: true)
            }
            .font(AppTypography.font(.subheadline, weight: .semibold))
            .foregroundStyle(isSelected ? AppTheme.brand : Color.primary)
            .frame(maxWidth: .infinity, minHeight: 44)
            .padding(.horizontal, 10)
            .background(isSelected ? AppTheme.brandSoft : AppTheme.cardBackground)
            .clipShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
            .overlay {
                RoundedRectangle(cornerRadius: 24, style: .continuous)
                    .stroke(isSelected ? AppTheme.brand : Color.secondary.opacity(0.2), lineWidth: isSelected ? 1.5 : 1)
            }
        }
        .buttonStyle(.plain)
        .accessibilityAddTraits(isSelected ? .isSelected : [])
        .accessibilityValue(isSelected ? "選択中" : "未選択")
    }
}

struct PrimaryBottomAction: View {
    let title: String
    var systemImage: String? = nil
    var isLoading = false
    var isDisabled = false
    let action: () -> Void

    var body: some View {
        Button(action: action) {
            HStack(spacing: 8) {
                if isLoading {
                    ProgressView()
                        .tint(.white)
                } else if let systemImage {
                    Image(systemName: systemImage)
                }
                Text(title)
                    .fontWeight(.bold)
            }
            .frame(maxWidth: .infinity, minHeight: 54)
            .foregroundStyle(.white)
            .background(AppTheme.gradient, in: Capsule())
            .opacity(isDisabled || isLoading ? 0.55 : 1)
            .contentShape(Capsule())
        }
        .buttonStyle(.plain)
        .disabled(isDisabled || isLoading)
        .padding(.horizontal)
        .padding(.top, 8)
        .padding(.bottom, 4)
        .background(.bar)
    }
}

enum SpotImages {
    static let coast = load("TouringCoast", extension: "png")
    static let road = load("TouringRoad", extension: "jpg")

    private static func load(_ name: String, extension ext: String) -> UIImage? {
        guard let url = Bundle.main.url(forResource: name, withExtension: ext) else { return nil }
        return UIImage(contentsOfFile: url.path)
    }
}

/// Stitch photographs are mood images for this mock, not verified photos of each destination.
struct SpotArtwork: View {
    let spot: TouringSpot

    var body: some View {
        GeometryReader { geometry in
            if let photo = spot.tags.contains(.sea) ? SpotImages.coast : SpotImages.road {
                Image(uiImage: photo)
                    .resizable()
                    .renderingMode(.original)
                    .scaledToFill()
                    .frame(width: geometry.size.width, height: geometry.size.height)
                    .clipped()
            } else {
                AppTheme.brandSoft
                    .overlay(Image(systemName: "mountain.2.fill").foregroundStyle(AppTheme.brand))
            }
        }
        .accessibilityHidden(true)
    }
}

struct SpotHero: View {
    let spot: TouringSpot
    var height: CGFloat = 380

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Spacer(minLength: 110)
            Label("九州を走ろう", systemImage: "location.fill")
                .font(AppTypography.font(.caption, weight: .semibold))
            Text(spot.name)
                .font(AppTypography.font(.title, weight: .bold))
                .fixedSize(horizontal: false, vertical: true)
            Text(spot.summary)
                .font(AppTypography.font(.subheadline))
                .fixedSize(horizontal: false, vertical: true)
            ViewThatFits(in: .horizontal) {
                HStack { tagPills }
                VStack(alignment: .leading) { tagPills }
            }
            Label("概算距離 \(spot.distanceKilometers, specifier: "%.0f") km", systemImage: "point.topleft.down.to.point.bottomright.curvepath")
                .font(AppTypography.font(.caption, weight: .semibold))
        }
        .foregroundStyle(.white)
        .padding(22)
        .frame(maxWidth: .infinity, minHeight: height, alignment: .bottomLeading)
        .background {
            SpotArtwork(spot: spot)
                .overlay {
                    LinearGradient(stops: [.init(color: .black.opacity(0.05), location: 0),
                        .init(color: .black.opacity(0.2), location: 0.3),
                        .init(color: .black.opacity(0.9), location: 1)],
                        startPoint: .top, endPoint: .bottom)
                }
        }
        .overlay(alignment: .topTrailing) {
            Text("イメージ写真")
                .font(AppTypography.font(.caption2))
                .foregroundStyle(.white)
                .padding(8)
                .background(.black.opacity(0.5), in: Capsule())
                .padding(14)
        }
        .clipShape(RoundedRectangle(cornerRadius: 24, style: .continuous))
        .accessibilityElement(children: .combine)
    }

    private var tagPills: some View {
        ForEach(spot.tags.sorted(by: { $0.displayName < $1.displayName })) { tag in
            Text(tag.displayName)
                .font(AppTypography.font(.caption, weight: .semibold))
                .padding(.horizontal, 12)
                .padding(.vertical, 7)
                .background(.white.opacity(0.18), in: Capsule())
                .overlay(Capsule().stroke(.white.opacity(0.3)))
        }
    }
}

struct TimeSummary: View {
    let spot: TouringSpot
    var now = Date()

    private var returnTime: Date {
        Calendar.current.date(byAdding: .minute, value: spot.estimatedTotalMinutes, to: now) ?? now
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            HStack(alignment: .firstTextBaseline) {
                VStack(alignment: .leading, spacing: 2) {
                    Text("往復・滞在・15分の余裕込み")
                        .font(AppTypography.font(.caption))
                        .foregroundStyle(.secondary)
                    Text(spot.formattedEstimatedDuration)
                        .font(AppTypography.font(.title2, weight: .bold))
                }
                Spacer()
                VStack(alignment: .trailing, spacing: 2) {
                    Text("帰着予想")
                        .font(AppTypography.font(.caption))
                        .foregroundStyle(.secondary)
                    Text(returnTime, style: .time)
                        .font(AppTypography.font(.headline))
                }
            }

            ViewThatFits {
                HStack { breakdown }
                VStack(alignment: .leading) { breakdown }
            }
            .font(AppTypography.font(.subheadline))
            .foregroundStyle(.secondary)
        }
        .padding()
        .background(AppTheme.cardBackground, in: RoundedRectangle(cornerRadius: 14))
        .accessibilityElement(children: .combine)
    }

    @ViewBuilder
    private var breakdown: some View {
        Label("往路 \(spot.outboundMinutes)分", systemImage: "arrow.right")
        Spacer(minLength: 8)
        Label("滞在 \(spot.stayMinutes)分", systemImage: "cup.and.saucer")
        Spacer(minLength: 8)
        Label("復路 \(spot.returnMinutes)分", systemImage: "arrow.left")
    }
}

struct ReasonBlock: View {
    let reason: String

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: "sparkles")
                .foregroundStyle(AppTheme.brand)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 4) {
                Text("この場所を選んだ理由")
                    .font(AppTypography.font(.headline))
                Text(reason)
                    .foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .background(AppTheme.brandSoft.opacity(0.65), in: RoundedRectangle(cornerRadius: 14))
        .accessibilityElement(children: .combine)
    }
}

struct StatusNotice: View {
    enum Kind {
        case info, warning, error

        var icon: String {
            switch self {
            case .info: "info.circle.fill"
            case .warning: "exclamationmark.triangle.fill"
            case .error: "xmark.octagon.fill"
            }
        }

        var color: Color {
            switch self {
            case .info: .blue
            case .warning: .orange
            case .error: .red
            }
        }
    }

    let kind: Kind
    let title: String
    let message: String

    var body: some View {
        HStack(alignment: .top, spacing: 12) {
            Image(systemName: kind.icon)
                .foregroundStyle(kind.color)
                .accessibilityHidden(true)
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(AppTypography.font(.headline))
                Text(message).font(AppTypography.font(.subheadline)).foregroundStyle(.secondary)
            }
        }
        .frame(maxWidth: .infinity, alignment: .leading)
        .padding()
        .background(kind.color.opacity(0.09), in: RoundedRectangle(cornerRadius: 12))
        .accessibilityElement(children: .combine)
    }
}

struct UndoBanner: View {
    let message: String
    let undo: () -> Void

    var body: some View {
        HStack(spacing: 12) {
            Text(message)
                .font(AppTypography.font(.subheadline))
            Spacer()
            Button("取り消す", action: undo)
                .fontWeight(.bold)
        }
        .padding()
        .background(.regularMaterial, in: RoundedRectangle(cornerRadius: 14))
        .shadow(radius: 8, y: 3)
        .padding(.horizontal)
        .accessibilityElement(children: .contain)
    }
}
