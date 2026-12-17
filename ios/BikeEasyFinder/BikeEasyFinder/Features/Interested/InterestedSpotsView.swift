import SwiftUI

struct InterestedSpotsView: View {
    @ObservedObject var appState: AppState
    let onSelect: (TouringSpot) -> Void
    let onFindSpots: () -> Void
    @Environment(\.dynamicTypeSize) private var dynamicTypeSize

    var body: some View {
        Group {
            if appState.savedSpots.isEmpty {
                ContentUnavailableView {
                    Label("まだ保存した場所はありません", systemImage: "heart")
                } description: {
                    Text("提案カードで「興味あり」を選ぶと、ここから後で見直せます。")
                } actions: {
                    Button("条件を決めて提案を受ける", action: onFindSpots)
                        .buttonStyle(.borderedProminent)
                        .tint(AppTheme.brand)
                }
            } else {
                ScrollView {
                    VStack(alignment: .leading, spacing: 20) {
                        VStack(alignment: .leading, spacing: 6) {
                            Text("次に走りたい場所、\(appState.savedSpots.count)件。")
                                .font(AppTypography.font(.title2, weight: .bold))
                            Text("気になった景色を、次のお出かけに。")
                                .font(AppTypography.font(.subheadline))
                                .foregroundStyle(.secondary)
                        }
                        LazyVGrid(columns: Array(repeating: GridItem(.flexible(), spacing: 12),
                                                 count: dynamicTypeSize.isAccessibilitySize ? 1 : 2), spacing: 18) {
                            ForEach(appState.savedSpots) { spot in
                                VStack(alignment: .leading, spacing: 8) {
                                    Button { onSelect(spot) } label: {
                                        VStack(alignment: .leading, spacing: 10) {
                                            SpotArtwork(spot: spot)
                                                .frame(height: 180)
                                                .overlay(alignment: .bottomLeading) {
                                                    Text("イメージ写真")
                                                        .font(AppTypography.font(.caption2))
                                                        .foregroundStyle(.white)
                                                        .padding(6)
                                                        .background(.black.opacity(0.6), in: Capsule())
                                                        .padding(8)
                                                }
                                                .clipShape(RoundedRectangle(cornerRadius: 18))
                                            Text(spot.name)
                                                .font(AppTypography.font(.headline, weight: .bold))
                                                .foregroundStyle(.primary)
                                                .fixedSize(horizontal: false, vertical: true)
                                            Text(spot.tags.map(\.displayName).sorted().joined(separator: " · "))
                                                .font(AppTypography.font(.caption))
                                                .foregroundStyle(.secondary)
                                        }
                                    }
                                    .buttonStyle(.plain)
                                    .accessibilityHint("場所の詳細を表示します")
                                    Menu {
                                        Button("興味ありから解除", role: .destructive) { appState.removeSavedSpot(spot) }
                                    } label: {
                                        Label("保存済み", systemImage: "heart.fill")
                                            .font(AppTypography.font(.caption, weight: .semibold))
                                            .foregroundStyle(AppTheme.brand)
                                            .frame(minHeight: 44)
                                    }
                                    .accessibilityLabel("\(spot.name)の保存を管理")
                                }
                            }
                        }
                        Text("所要時間は現在地と出発時刻で変わるため、ここでは表示しません。")
                            .font(AppTypography.font(.footnote))
                            .foregroundStyle(.secondary)
                    }
                    .padding()
                }
            }
        }
        .navigationTitle("興味あり")
        .navigationBarTitleDisplayMode(.inline)
    }
}
